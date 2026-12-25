"""独立した Linux ホスト向けのキャッシュ移送・イメージ構築。"""
import argparse
import contextlib
import copy
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

from bench import catalog
from bench.workspace import sha256_file

ROOT = Path(__file__).resolve().parents[1]
ENVIRONMENTS = {"ALG-001": "ros-humble-cpp", "ALG-002": "alg-002",
                "INT-001": "int-001", "FEAT-001": "feat-001"}
PLATFORMS = ("linux/amd64", "linux/arm64")
DIGEST = r"sha256:[0-9a-f]{64}"


def load_catalog(path):
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except RecursionError:
        raise ValueError("catalog is nested too deeply") from None
    errors = catalog.validate(doc)
    if errors:
        raise ValueError("; ".join(errors))
    return doc


def select_cases(doc, identifiers=None):
    cases = {case["id"]: case for case in doc["cases"]}
    selected = list(dict.fromkeys(identifiers)) if identifiers else [
        key for key, case in cases.items() if case["status"] == "ready"]
    if not selected:
        raise ValueError("no ready cases")
    if any(key not in cases or cases[key]["status"] != "ready" for key in selected):
        raise ValueError("case must exist and be ready")
    return [cases[key] for key in selected]


def no_links(path):
    path = Path(path).absolute()
    checked = Path(os.sep)  # '//' 始まりも '/' にそろえる
    for part in path.parts[1:]:
        # checked に symlink は無いので '..' は字句解決してよい。先にまとめて解決すると link が消える。
        checked = checked.parent if part == ".." else checked / part
        if checked.is_symlink():
            raise ValueError("symlinked path is forbidden")
    return checked


def tree_entries(path):
    """path 配下を (entry, mode) で返す。読取りエラーは黙って飛ばさず送出する。"""
    path = no_links(path)
    if not path.is_dir():
        raise ValueError("directory is missing")
    entries = []

    def onerror(error):
        raise error

    for root, dirs, names in os.walk(path, followlinks=False, onerror=onerror):
        for name in dirs + names:
            entry = Path(root) / name
            mode = entry.lstat().st_mode
            if stat.S_ISLNK(mode) or not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                raise ValueError("directory contains a symlink or special file")
            entries.append((entry, mode))
    return sorted(entries)


def tree_files(path):
    return [entry for entry, mode in tree_entries(path) if stat.S_ISREG(mode)]


def read_fully(path):
    with open(path, "rb") as stream:
        while stream.read(65536):
            pass


def check_cache(doc, cache_dir, identifiers=None):
    results = []
    for case in select_cases(doc, identifiers):
        identifier = case["id"]
        errors = []
        try:
            bundle = no_links(Path(cache_dir) / "bundles" / f"{identifier}-v1.tar")
            if not bundle.is_file() or sha256_file(bundle) != case["artifacts"]["bundle_sha256"]:
                errors.append("bundle missing or checksum mismatch")
        except (OSError, ValueError):
            errors.append("bundle unavailable or symlinked")
        try:
            files = tree_files(Path(cache_dir) / "private" / identifier / "hidden_tests")
            if not files:
                errors.append("hidden_tests has no regular files")
            for path in files:
                read_fully(path)  # 読み切れないファイルは export にも採点にも使えない
        except (OSError, ValueError):
            errors.append("hidden_tests unavailable or unsafe")
        results.append({"case": identifier, "ok": not errors, "errors": errors})
    return results


def write_tar(source, entries, output):
    with output.open("xb") as stream:
        os.chmod(output, 0o600)
        with tarfile.open(fileobj=stream, mode="w") as archive:
            for entry in entries:
                info = archive.gettarinfo(str(source / entry), arcname=entry.as_posix())
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                info.mode = 0o700 if info.isdir() else 0o600
                if info.isfile():
                    with (source / entry).open("rb") as content:
                        archive.addfile(info, content)
                else:
                    archive.addfile(info)


def write_tree(source, entries, root):
    for entry in entries:
        output = root / entry
        if (source / entry).is_dir():
            output.mkdir(mode=0o700, parents=True, exist_ok=True)
        else:
            output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with output.open("xb") as stream, (source / entry).open("rb") as content:
                os.chmod(output, 0o600)
                shutil.copyfileobj(content, stream)


def export_tar(source, entries, target):
    # 同じ filesystem の一時出力に書き終えてから公開する。失敗時は一時出力だけが消える。
    with tempfile.TemporaryDirectory(prefix=".export-", dir=target.parent) as staging:
        partial = Path(staging) / "cache.tar"
        write_tar(source, entries, partial)
        target.open("xb").close()  # 名前を排他的に確保し、他者の tar は上書きしない
        try:
            os.replace(partial, target)
        except BaseException:
            target.unlink()
            raise


def export_directory(source, entries, target):
    try:
        target.mkdir(mode=0o700, parents=True)
        created = True
    except FileExistsError:
        if not target.is_dir():
            raise  # 検査後に作られたファイルは権限も変えない
        created = False
    try:
        target.chmod(0o700)
        # 一時出力は dest の中に置く。dest が mount point でも同じ filesystem になる。
        with tempfile.TemporaryDirectory(prefix=".export-", dir=target) as name:
            staging = Path(name)
            write_tree(source, entries, staging)
            if [path.name for path in target.iterdir()] != [staging.name]:
                raise ValueError("destination must be empty")
            tops = ("bundles", "private")
            try:
                # check-cache は両方を要求するので、片方だけの状態は合格しない。
                for top in tops:
                    os.rename(staging / top, target / top)
            except BaseException:
                # staging から無くなったものが移動済み。rename 直後の割り込みも戻せる。
                for top in tops:
                    if not (staging / top).exists():
                        os.rename(target / top, staging / top)
                raise
    except BaseException:
        if created:
            with contextlib.suppress(OSError):
                target.rmdir()
        raise


def export_cache(doc, cache_dir, identifiers=None, *, dest=None, tar=None):
    cases = select_cases(doc, identifiers)
    if any(not result["ok"] for result in check_cache(doc, cache_dir, identifiers)):
        raise ValueError("cache validation failed")
    if (dest is None) == (tar is None):
        raise ValueError("choose dest or tar")
    target = no_links(dest if dest is not None else tar)
    if tar is not None and target.exists():
        raise ValueError("archive already exists")
    if dest is not None and target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ValueError("destination must be empty")
    source = Path(cache_dir).resolve()
    if target == source or source in target.parents or target in source.parents:
        raise ValueError("source and destination must not overlap")
    entries = []
    for case in cases:
        identifier = case["id"]
        entries.append(Path("bundles") / f"{identifier}-v1.tar")
        hidden = Path("private") / identifier / "hidden_tests"
        entries.extend([Path("private"), hidden.parent, hidden])
        entries.extend(path.relative_to(source) for path, _ in tree_entries(source / hidden))
    entries = list(dict.fromkeys(entries))
    if tar is not None:
        export_tar(source, entries, target)
    else:
        export_directory(source, entries, target)


def image_repository(ref):
    repository = ref.split('@sha256:', 1)[0]
    if repository.rfind(':') > repository.rfind('/'):
        repository = repository.rsplit(':', 1)[0]
    return repository


def render_catalog(catalog_path, output, images, platform=None, runner=None):
    runner = runner or subprocess.run
    if Path(catalog_path).resolve() == Path(output).resolve():
        raise ValueError("cannot overwrite source catalog")
    if platform is not None and platform not in PLATFORMS:
        raise ValueError("unsupported platform")
    doc = copy.deepcopy(load_catalog(catalog_path))
    mappings = {}
    for value in images:
        identifier, separator, ref = value.partition("=")
        if not separator or not ref or ref.startswith("-") or identifier in mappings:
            raise ValueError("expected unique CASE=REF")
        mappings[identifier] = ref
    if not mappings:
        raise ValueError("at least one image mapping required")
    for case in select_cases(doc, list(mappings)):
        result = runner(["docker", "image", "inspect", "--format", "{{.Id}} {{.Os}}/{{.Architecture}}",
                         mappings[case["id"]]], check=True, capture_output=True, text=True)
        fields = result.stdout.split()
        if len(fields) != 2 or not re.fullmatch(DIGEST, fields[0]) or fields[1] not in PLATFORMS:
            raise ValueError("invalid docker image identity or platform")
        if platform and fields[1] != platform:
            raise ValueError("image platform mismatch")
        case["runtime"]["image"] = image_repository(case["runtime"]["image"]) + "@" + fields[0]
        case["runtime"]["platform"] = fields[1]
    errors = catalog.validate(doc)
    if errors:
        raise ValueError("; ".join(errors))
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=Path(output).parent,
                                     prefix=".catalog-", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(doc, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, output)
        finally:
            temporary.unlink(missing_ok=True)
    return doc


def build_images(catalog_path, base_image, tag, identifiers=None, agents=None,
                 autoware_specs_dir=None, write_catalog=None, dry_run=False, runner=None):
    runner = runner or subprocess.run
    if not re.fullmatch(r"[\w./:-]+@" + DIGEST, base_image):
        raise ValueError("base image must be digest-pinned")
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}", tag):
        raise ValueError("invalid tag")
    cases = select_cases(load_catalog(catalog_path), identifiers)
    agents = list(dict.fromkeys(agents or []))
    if any(agent not in ("claude", "codex", "opencode") for agent in agents):
        raise ValueError("unsupported agent")
    if any(case["id"] not in ENVIRONMENTS for case in cases):
        raise ValueError("no build environment for case")
    if write_catalog and Path(write_catalog).resolve() == Path(catalog_path).resolve():
        raise ValueError("cannot overwrite source catalog")
    if any(case["id"] == "INT-001" for case in cases):
        if autoware_specs_dir is None:
            raise ValueError("INT-001 requires autoware specs directory")
        autoware_specs_dir = no_links(autoware_specs_dir)  # 検査とコピーで同じパスを使う
        tree_files(autoware_specs_dir)

    def build(context, image, base):
        command = ["docker", "build", "--build-arg", f"BASE_IMAGE={base}", "-t", image, str(context)]
        if dry_run:
            print(shlex.join(command))
        else:
            runner(command, check=True)

    mappings = []
    for case in cases:
        identifier = case["id"]
        image = image_repository(case["runtime"]["image"]) + ":" + tag
        context = ROOT / "cases" / "env" / ENVIRONMENTS[identifier]
        if identifier == "INT-001" and not dry_run:
            with tempfile.TemporaryDirectory(prefix="aab-int-") as staging:
                shutil.copyfile(context / "Dockerfile", Path(staging) / "Dockerfile")
                shutil.copytree(autoware_specs_dir, Path(staging) / "autoware_component_interface_specs")
                build(staging, image, base_image)
        else:
            if identifier == "INT-001":
                print("# INT-001: stage Dockerfile + autoware_component_interface_specs in temporary context")
                context = "<temporary-int-001-context>"
            build(context, image, base_image)
        mappings.append(f"{identifier}={image}")
        for agent in agents:
            build(ROOT / "cases" / "env" / f"agent-{agent}",
                  f"aab/agent-{agent}:{identifier.lower()}-{tag}", image)
    if write_catalog and not dry_run:
        render_catalog(catalog_path, write_catalog, mappings, runner=runner)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check-cache", "export-cache", "render-catalog", "build-images"):
        command = commands.add_parser(name)
        command.add_argument("--catalog", type=Path, required=True)
        if name != "render-catalog":
            command.add_argument("--case", action="append", dest="identifiers")
        if name in ("check-cache", "export-cache"):
            command.add_argument("--cache-dir", type=Path, required=True)
        if name == "check-cache":
            command.add_argument("--json", action="store_true")
        elif name == "export-cache":
            destination = command.add_mutually_exclusive_group(required=True)
            destination.add_argument("--dest", type=Path)
            destination.add_argument("--tar", type=Path)
        elif name == "render-catalog":
            command.add_argument("--output", type=Path, required=True)
            command.add_argument("--image", action="append", required=True, dest="images")
            command.add_argument("--platform", choices=PLATFORMS)
        else:
            command.add_argument("--base-image", required=True)
            command.add_argument("--tag", required=True)
            command.add_argument("--agent", action="append", choices=("claude", "codex", "opencode"), dest="agents")
            command.add_argument("--autoware-specs-dir", type=Path)
            command.add_argument("--write-catalog", type=Path)
            command.add_argument("--dry-run", action="store_true")
    args = vars(parser.parse_args(argv))
    name = args.pop("command")
    try:
        if name in ("check-cache", "export-cache"):
            args["doc"] = load_catalog(args.pop("catalog"))
            if name == "check-cache":
                as_json = args.pop("json")
                results = check_cache(**args)
                print(json.dumps(results) if as_json else "\n".join(
                    f"{r['case']}: {'ok' if r['ok'] else ', '.join(r['errors'])}" for r in results))
                return 0 if all(r["ok"] for r in results) else 1
            export_cache(**args)
        else:
            args["catalog_path"] = args.pop("catalog")
            if name == "render-catalog":
                render_catalog(**args)
            else:
                build_images(**args)
    except (OSError, ValueError, subprocess.SubprocessError, tarfile.TarError) as error:
        print(f"host-env: {type(error).__name__}: operation failed ({name})", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
