"""Pure file-tree helpers shared by the runner core.

This module never launches a process or a container: it extracts hash-pinned
bundle tars, snapshots a workspace, diffs snapshots, decides whether an edit is
inside the editable paths, and builds/applies a text patch. Helpers are plain
functions and stay side effect free apart from the files read or written.
"""
import difflib
import errno
import hashlib
import io
import os
import re
import shutil
import stat
import tarfile
from collections import Counter
from pathlib import Path

IGNORED_TOP = frozenset({"build", "install", "log"})   # colcon outputs, ignored only at the workspace root
IGNORED_ANY = frozenset({".git"})                       # ignored at any depth
PATCH_MAX_BYTES = 256 * 1024                            # cap on a single file's bytes before skipping its diff
MAX_DIR_DEPTH = 100   # deeper directories are recorded as special; recursive walks and mkdir fail near 1000

# 採点は対象コードと同じプロセスで動くので、改変は防ぎ切れない。以下は人が差分を確認するための印の規則。
REVIEW_MAX_BYTES = 2_000_000
RISKY_NAMES = frozenset({"conftest.py", "pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg", "package.xml"})
SUSPECT_TEXT = re.compile(
    r"gtest-spi|FakeTestPartResultReporter|#\s*(define|undef)\s+(TEST|TEST_F|TEST_P|EXPECT_|ASSERT_|GTEST_)"
    r"|GTEST_(FLAG|SKIP|FILTER)|AddGlobalTestEnvironment|__attribute__\s*\(\(\s*constructor"
    r"|\bsetenv\s*\(|\batexit\s*\(|\b_exit\s*\(|/proc/self|gtest_output|test_results|junit"
    r"|pytest_runtest|pytest_pyfunc_call|pytest_collection|collect_ignore|setuponly|os\._exit"
    r"|DISABLED_")


class UnsafeBundle(ValueError):
    """A tar member would let the bundle escape the extraction root."""


def sha256_file(path) -> str:
    """Lowercase hex sha256 over the raw bytes of ``path``.

    Propagates ``OSError`` for a missing or unreadable file.
    """
    digest = hashlib.sha256()
    with open(str(path), "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_rel(name, top):
    """``name`` components relative to ``top``; leading ``./`` stripped, empty/dot components dropped."""
    if name.startswith("./"):
        name = name[2:]
    if name == top:
        return ()
    rel = name[len(top) + 1:]
    return tuple(component for component in rel.split("/") if component not in ("", "."))


def _validate_member(member, top):
    name = member.name
    if name.startswith("./"):
        name = name[2:]
    if name.startswith("/") or ".." in name.split("/"):
        raise UnsafeBundle("unsafe bundle member: " + member.name)
    if name != top and not name.startswith(top + "/"):
        raise UnsafeBundle("unsafe bundle member: " + member.name)
    if not (member.isfile() or member.isdir()):
        raise UnsafeBundle("unsafe bundle member: " + member.name)


def safe_extract(tar_path, dest, top) -> None:
    """Extract ``tar_path`` into empty ``dest`` under ``top``.

    Every member is validated before writing, so an unsafe bundle leaves
    ``dest`` untouched. File modes collapse to 0o755 (any execute bit) or
    0o644; ownership and mtimes are not restored.
    """
    if not os.path.isdir(str(dest)) or os.listdir(str(dest)):
        raise ValueError("dest must be an existing empty directory")
    with tarfile.open(str(tar_path), "r:*") as tar:
        members = tar.getmembers()
        for member in members:
            _validate_member(member, top)
        # Normalise paths before writing and reject any duplicate location.
        norms = []
        seen = set()
        for member in members:
            norm = _normalize_rel(member.name, top)
            if norm in seen:
                raise UnsafeBundle("duplicate path in bundle: " + member.name)
            seen.add(norm)
            norms.append((norm, member))
        # Reject a member lying below a path another member declares as a file.
        for norm, member in norms:
            if not member.isfile() or not norm:
                continue
            for other_norm, _other in norms:
                if len(other_norm) > len(norm) and other_norm[:len(norm)] == norm:
                    raise UnsafeBundle("member below file: " + member.name)
        # Writing pass, reusing the normalised relative path computed above.
        for norm, member in norms:
            if not norm:
                continue
            dest_path = os.path.join(str(dest), *norm)
            if member.isdir():
                os.makedirs(dest_path, mode=0o755, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(dest_path), mode=0o755, exist_ok=True)
                payload = tar.extractfile(member)
                if payload is None:
                    continue
                with payload as source, open(dest_path, "wb") as out:
                    shutil.copyfileobj(source, out)
                os.chmod(dest_path, 0o755 if member.mode & 0o111 else 0o644)


def _rel(root, path):
    return os.path.relpath(path, str(root)).replace(os.sep, "/")


def _classify_entry(full):
    try:
        mode = os.lstat(full).st_mode
    except OSError:
        return "special"
    if stat.S_ISLNK(mode):
        return "symlink"
    if stat.S_ISREG(mode):
        try:
            return sha256_file(full)
        except OSError:
            return "special"
    return "special"


def snapshot(root, unlisted=None) -> dict:
    """Snapshot ``root`` as {posix relpath: sha256|'symlink'|'special'}.

    Directories named ``IGNORED_TOP`` are skipped only at the workspace root;
    ``IGNORED_ANY`` directories are skipped at any depth. Directory symlinks are
    recorded but never followed; empty directories do not appear. A directory
    more than ``MAX_DIR_DEPTH`` levels down is recorded as ``special`` and not
    entered. A directory that cannot be listed contributes no entries; unless it
    is gone, its relpath (``.`` for ``root``) is appended to ``unlisted`` if
    given.
    """
    root = Path(root)
    result = {}
    def note_unlisted(error):
        # ENOENT / ENOTDIR: the directory is gone, so "deleted" is the truth.
        if unlisted is not None and error.errno not in (errno.ENOENT, errno.ENOTDIR):
            unlisted.append(_rel(root, error.filename))

    for dirpath, dirnames, filenames in os.walk(str(root), onerror=note_unlisted, followlinks=False):
        at_root = os.path.relpath(dirpath, str(root)) == "."
        kept = [d for d in dirnames
                if d not in IGNORED_ANY and not (at_root and d in IGNORED_TOP)]
        real_dirs = []
        for d in kept:
            full = os.path.join(dirpath, d)
            if os.path.islink(full):
                result[_rel(root, full)] = "symlink"
            elif _rel(root, full).count("/") >= MAX_DIR_DEPTH:
                result[_rel(root, full)] = "special"
            else:
                real_dirs.append(d)
        dirnames[:] = real_dirs
        for name in filenames:
            result[_rel(root, os.path.join(dirpath, name))] = _classify_entry(
                os.path.join(dirpath, name))
    return result


def diff_snapshots(before, after) -> dict:
    """Split two snapshots into sorted added / modified / deleted key lists."""
    before_keys, after_keys = set(before), set(after)
    modified = sorted(k for k in before_keys if k in after_keys and before[k] != after[k])
    return {
        "added": sorted(after_keys - before_keys),
        "modified": modified,
        "deleted": sorted(before_keys - after_keys),
    }


def is_editable(path, editable_paths) -> bool:
    """True iff ``path`` equals or sits under any ``editable_paths`` entry.

    A trailing slash on an entry is ignored, and ``src/pkg/srcfoo`` is not
    considered under ``src/pkg/src``.
    """
    for entry in editable_paths:
        base = entry.rstrip("/")
        if not base:
            continue
        if path == base or path.startswith(base + "/"):
            return True
    return False


def check_editable(changes, after, editable_paths) -> list:
    """Sorted unique paths that edit outside ``editable_paths`` or are links.

    A violation is any changed path outside the editable set or whose on-disk
    name is not UTF-8, or any path whose value is ``symlink``/``special`` in the
    workspace (even if untouched).
    """
    violations = set()
    for path in changes["added"] + changes["modified"] + changes["deleted"]:
        if not is_editable(path, editable_paths) or not _valid_utf8(os.fsencode(path)):
            violations.add(path)
    for path, value in after.items():
        if value == "symlink" or value == "special":
            violations.add(path)
    return sorted(violations)


def _read_bytes(path):
    with open(str(path), "rb") as handle:
        return handle.read()


def _valid_utf8(data) -> bool:
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _read_candidate(path):
    """Bytes of a file the candidate left, or ``None`` if its mode or path length blocks the read.

    Other errors, such as a file gone since the snapshot, still propagate.
    """
    try:
        return _read_bytes(path)
    except OSError as error:
        if error.errno not in (errno.EACCES, errno.ENAMETOOLONG):
            raise
        return None


def _nonregular(path) -> bool:
    try:
        return not stat.S_ISREG(os.lstat(str(path)).st_mode)
    except OSError:
        return False


def _oversize(path) -> bool:
    """True iff ``path`` exists and exceeds ``PATCH_MAX_BYTES`` (via ``lstat``)."""
    try:
        return os.lstat(str(path)).st_size > PATCH_MAX_BYTES
    except OSError:
        return False


def _lf_lines(text):
    """Lines of ``text`` with their endings, ended by LF only, as diff(1) does.

    ``str.splitlines`` also breaks at CR, FF, U+2028 and others.
    """
    return io.StringIO(text, newline="\n").readlines()


def _diff_lines(old_lines, new_lines, fromfile, tofile):
    out = []
    for line in difflib.unified_diff(old_lines, new_lines, fromfile, tofile):
        out.append(line)
        if not line.endswith("\n"):
            out.append("\n\\ No newline at end of file\n")
    return out


def _is_under(path, directories) -> bool:
    return any(directory == "." or path.startswith(directory + "/") for directory in directories)


def make_patch(base_root, workspace, changes, unlisted=()) -> str:
    """Deterministic unified text patch describing ``changes`` (base -> workspace).

    Paths are processed in sorted order; the empty change set yields "". Each
    non-regular entry yields ``Non-regular file <path>``, oversized files yield
    ``Large file <path> not diffed``, a workspace file that cannot be read yields
    ``Unreadable file <path> not diffed``, invalid UTF-8 yields a ``Binary files``
    line, otherwise a unified diff with ``/dev/null`` on the missing side.

    Each ``unlisted`` directory yields ``Unlisted directory <path> not diffed``
    first, and a deleted path under one yields ``Unlisted file <path> not
    diffed``: its removal is not confirmed.
    """
    added, modified, deleted = set(changes["added"]), set(changes["modified"]), set(changes["deleted"])
    paths = sorted(added | modified | deleted)
    out = ["Unlisted directory %s not diffed\n" % directory for directory in sorted(unlisted)]
    for path in paths:
        if path in added:
            if _nonregular(workspace / path):
                out.append("Non-regular file %s\n" % path)
                continue
            if _oversize(workspace / path):
                out.append("Large file %s not diffed\n" % path)
                continue
            new_bytes = _read_candidate(workspace / path)
            if new_bytes is None:
                out.append("Unreadable file %s not diffed\n" % path)
                continue
            if not _valid_utf8(new_bytes):
                out.append("Binary files /dev/null and b/%s differ\n" % path)
                continue
            new_lines = _lf_lines(new_bytes.decode("utf-8"))
            out.extend(_diff_lines([], new_lines, "/dev/null", "b/" + path))
        elif path in deleted:
            if _is_under(path, unlisted):
                out.append("Unlisted file %s not diffed\n" % path)
                continue
            if _oversize(base_root / path):
                out.append("Large file %s not diffed\n" % path)
                continue
            old_bytes = _read_bytes(base_root / path)
            if not _valid_utf8(old_bytes):
                out.append("Binary files a/%s and /dev/null differ\n" % path)
                continue
            old_lines = _lf_lines(old_bytes.decode("utf-8"))
            out.extend(_diff_lines(old_lines, [], "a/" + path, "/dev/null"))
        else:
            if _nonregular(workspace / path):
                out.append("Non-regular file %s\n" % path)
                continue
            if _oversize(base_root / path) or _oversize(workspace / path):
                out.append("Large file %s not diffed\n" % path)
                continue
            old_bytes, new_bytes = _read_bytes(base_root / path), _read_candidate(workspace / path)
            if new_bytes is None:
                out.append("Unreadable file %s not diffed\n" % path)
                continue
            if not _valid_utf8(old_bytes) or not _valid_utf8(new_bytes):
                out.append("Binary files a/%s and b/%s differ\n" % (path, path))
                continue
            old_lines = _lf_lines(old_bytes.decode("utf-8"))
            new_lines = _lf_lines(new_bytes.decode("utf-8"))
            out.extend(_diff_lines(old_lines, new_lines, "a/" + path, "b/" + path))
    return "".join(out)


def _suspect_lines(path):
    """Count the lines of ``path`` that match ``SUSPECT_TEXT``; a match may span lines."""
    if not path.is_file():
        return Counter()
    text = path.read_text(encoding="utf-8", errors="replace")   # CRLF は LF として読まれる
    lines, end = [], -1
    for match in SUSPECT_TEXT.finditer(text):
        if match.end() <= end:      # 取得済みの行。読み直すと長い 1 行で二乗の時間になる
            continue
        start = text.rfind("\n", 0, match.start()) + 1
        end = text.find("\n", match.end())
        end = len(text) if end < 0 else end
        lines.append(text[start:end])
    return Counter(lines)


def review_flags(base_root, workspace, changes, unlisted=()) -> list:
    """``{"rule", "path"}`` entries for changes a person should look at.

    A flag is not a verdict. Text rules only count matching lines that the change
    adds or edits, and the file contents never appear in the result.
    ``ANALYSIS.md`` at the root is a report, not build input, so its text is not
    searched. Each ``unlisted`` directory is flagged because ``changes`` cannot
    tell what is in it.
    """
    flags = [{"rule": "unlisted_dir", "path": directory} for directory in sorted(unlisted)]
    for kind in ("added", "modified", "deleted"):
        for rel in changes[kind]:
            if rel.rsplit("/", 1)[-1] in RISKY_NAMES or "/include/gtest/" in rel:
                flags.append({"rule": "risky_file", "path": rel})
            if kind == "deleted":
                if "/test" in rel:
                    flags.append({"rule": "deleted_test_file", "path": rel})
                continue
            try:
                info = os.lstat(str(workspace / rel))
                if not stat.S_ISREG(info.st_mode) or info.st_size > REVIEW_MAX_BYTES:
                    flags.append({"rule": "unreadable_change", "path": rel})
                elif rel != "ANALYSIS.md" and _suspect_lines(workspace / rel) - _suspect_lines(base_root / rel):
                    flags.append({"rule": "suspect_text", "path": rel})
            except OSError:
                flags.append({"rule": "unreadable_change", "path": rel})
    return flags


def apply_changes(workspace, changes, dest) -> None:
    """Apply accepted additions/modifications to ``dest`` and remove deletions.

    Source must be a regular file; a symlink or other non-regular entry raises
    ``ValueError``. Deletions come first, so a file and a directory can trade
    places.
    """
    for path in changes["deleted"]:
        dest_path = dest / path
        if os.path.lexists(str(dest_path)):
            os.remove(str(dest_path))
    for path in changes["added"] + changes["modified"]:
        source = workspace / path
        if _nonregular(source):
            raise ValueError("cannot apply non-regular file: " + path)
        dest_path = dest / path
        if dest_path.is_dir():   # its files are deleted above; only untracked leftovers remain
            shutil.rmtree(str(dest_path))
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(source), str(dest_path))
        os.chmod(dest_path, 0o755 if os.lstat(str(source)).st_mode & 0o111 else 0o644)