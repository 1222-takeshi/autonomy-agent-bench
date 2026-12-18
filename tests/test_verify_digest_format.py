"""Pin the value format of bench.verify.sha256_tree against an independent build.

The tree digest is stored in saved evidence, so its value is part of the grading
contract. The format is not spelled out in docs; this characterises the current
one: a leaf is sha256(rel path bytes + file bytes) as hex, and the digest is a
sha256 updated, in sorted path order, with rel + NUL + leaf hex + NUL. The
expected values are built here without bench.verify. Inputs are synthetic files
in a temp dir.
"""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bench.verify as verify

FILES = {"a.txt": b"A", "src/b.txt": b"BB"}
# Computed outside bench.verify from FILES with the format above.
GOLDEN = "c8ea94c0674a496eba63347ce38d9582a7425f04e312e3f9224ab1de57f3e67b"
# Names chosen so that sorting by path string differs from sorting by name, by
# path parts and from creation order: "a-b.txt" < "a.txt" < "a/z.txt" < "big.bin"
# < "src/b.txt" < "é.txt" by string. The 130 KiB file is larger than the read chunk.
ORDER_FILES = {
    "src/b.txt": b"BB", "é.txt": b"E", "a/z.txt": b"D", "a.txt": b"A",
    "big.bin": bytes(range(256)) * 520, "a-b.txt": b"C",
}


def independent_digest(files, order=None):
    """Build the digest in the format above without touching bench.verify."""
    outer = hashlib.sha256()
    for rel in (sorted(files) if order is None else order):
        rel_bytes = rel.encode("utf-8")
        leaf = hashlib.sha256(rel_bytes + files[rel]).hexdigest()
        outer.update(rel_bytes + b"\x00" + leaf.encode("utf-8") + b"\x00")
    return outer.hexdigest()


class Sha256TreeFormatTests(unittest.TestCase):
    def tree(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for rel, data in files.items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        return root

    def test_digest_matches_independent_computation(self):
        self.assertEqual(verify.sha256_tree(self.tree(FILES)), independent_digest(FILES))

    def test_digest_is_the_pinned_literal(self):
        self.assertEqual(verify.sha256_tree(self.tree(FILES)), GOLDEN)

    def test_sort_order_non_ascii_path_and_large_file(self):
        self.assertEqual(verify.sha256_tree(self.tree(ORDER_FILES)),
                         independent_digest(ORDER_FILES))

    def test_digest_does_not_depend_on_directory_listing_order(self):
        # rglob order is up to the filesystem; hand sha256_tree the entries in
        # reverse so only an explicit sort can restore the order.
        real_rglob = Path.rglob

        def reversed_rglob(path, *args, **kwargs):
            return iter(list(real_rglob(path, *args, **kwargs))[::-1])

        root = self.tree(ORDER_FILES)
        with mock.patch.object(Path, "rglob", reversed_rglob):
            self.assertEqual(verify.sha256_tree(root), independent_digest(ORDER_FILES))

    def test_digest_depends_on_order_content_and_relative_path(self):
        base = verify.sha256_tree(self.tree(FILES))
        variants = {
            "reversed hash order": independent_digest(FILES, ["src/b.txt", "a.txt"]),
            "content": verify.sha256_tree(self.tree({**FILES, "a.txt": b"A2"})),
            "contents swapped": verify.sha256_tree(
                self.tree({"a.txt": FILES["src/b.txt"], "src/b.txt": FILES["a.txt"]})),
            "relative path": verify.sha256_tree(
                self.tree({"c.txt": FILES["a.txt"], "src/b.txt": FILES["src/b.txt"]})),
            "nested path": verify.sha256_tree(
                self.tree({"a.txt": FILES["a.txt"], "src/sub/b.txt": FILES["src/b.txt"]})),
        }
        for name, digest in variants.items():
            with self.subTest(name):
                self.assertNotEqual(digest, base)
        self.assertEqual(len(set(variants.values())), len(variants))


if __name__ == "__main__":
    unittest.main()
