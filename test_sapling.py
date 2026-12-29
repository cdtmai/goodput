import tempfile
import unittest
from pathlib import Path

from adapters import sapling
from vcs import backend


@unittest.skipUnless(sapling.executable(), "Sapling is not installed")
class Sapling(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v = backend("sapling", Path(tmp.name), "pooled")
        self.v.init_repo()
        for name in ("file", "other"):
            (self.v.main / name).write_text("base\n")
        self.base = self.v.snapshot()

    def edit(self, wid, name):
        ws = self.v.create_workspace(wid)
        (ws / name).write_text(f"task {wid}\n")
        return ws, self.v.commit(ws, f"task-{wid}")

    def test_refresh_discards_scratch_files(self):
        ws, _ = self.edit(0, "file")
        (ws / "other").write_text("scratch\n")
        (ws / "extra").write_text("scratch\n")
        self.v.refresh(ws, self.base)
        self.assertEqual((ws / "file").read_text(), "base\n")
        self.assertEqual((ws / "other").read_text(), "base\n")
        self.assertFalse((ws / "extra").exists())

    def test_refresh_discards_ignored_files_and_keeps_versioned_ones(self):
        ws = self.v.create_workspace(0)
        (ws / ".gitignore").write_text("cache/\n*.log\n")
        (ws / "tracked.log").write_text("versioned\n")
        self.v.sl(ws, "add", ".gitignore")
        self.v.sl(ws, "add", "tracked.log")
        revision = self.v.commit(ws, "ignore rules")
        (ws / "cache").mkdir()
        (ws / "cache" / "stale").write_text("scratch\n")
        (ws / "stale.log").write_text("scratch\n")
        (ws / "plain").write_text("scratch\n")
        with self.assertRaisesRegex(RuntimeError, "dirty"):
            self.v.tree(ws)
        self.v.refresh(ws, revision)
        for name in ("cache/stale", "stale.log", "plain"):
            self.assertFalse((ws / name).exists(), name)
        self.assertEqual((ws / "tracked.log").read_text(), "versioned\n")
        self.v.tree(ws)

    def test_only_a_direct_child_of_expected_is_published(self):
        ws, first = self.edit(0, "file")
        (ws / "other").write_text("second\n")
        second = self.v.commit(ws, "second")
        with self.assertRaisesRegex(RuntimeError, "wrong parent"):
            self.v.publish(ws, second, self.base, self.v.tree(ws))
        self.assertEqual(self.v._head(), self.base)

    def test_a_conflict_leaves_the_integration_checkout_at_the_parent(self):
        left, a = self.edit(0, "file")
        right, b = self.edit(1, "file")
        self.assertFalse(self.v.assemble(self.base, [(left, a), (right, b)]))
        self.assertEqual(self.v.node(self.v.main), self.base)
        self.assertEqual(self.v.sl(self.v.main, "status").stdout, "")

    def test_two_changes_assemble_into_one_commit_on_the_parent(self):
        left, a = self.edit(0, "file")
        right, b = self.edit(1, "other")
        self.assertTrue(self.v.assemble(self.base, [(left, a), (right, b)]))
        revision = self.v.commit(self.v.main, "both")
        tree = self.v.tree(self.v.main)
        self.assertTrue(self.v.publish(self.v.main, revision, self.base, tree))
        self.v.audit(revision, tree)

    def test_copy_modes_are_unsupported(self):
        for mode in ("clone", "reflink"):
            with self.subTest(mode=mode), self.assertRaises(NotImplementedError):
                backend("sapling", self.v.root, mode)


if __name__ == "__main__":
    unittest.main()
