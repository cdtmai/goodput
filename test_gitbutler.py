import tempfile
import unittest
from pathlib import Path

from adapters import gitbutler
from vcs import backend


@unittest.skipUnless(gitbutler.executable(), "GitButler is not installed")
class GitButler(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v = backend("gitbutler", Path(tmp.name), "pooled")
        self.v.init_repo()
        for name in ("file", "other"):
            (self.v.main / name).write_text("base\n")
        (self.v.main / ".gitignore").write_text("cache/\n")
        self.base = self.v.snapshot()

    def edit(self, wid, name):
        ws = self.v.create_workspace(wid)
        (ws / name).write_text(f"task {wid}\n")
        return ws, self.v.commit(ws, f"task-{wid}")

    def test_metrics_are_off(self):
        self.assertEqual(self.v.but(self.v.repo, "config", "metrics"), {"app_metrics_enabled": False})

    def test_refresh_discards_commits_and_every_kind_of_scratch(self):
        ws, _ = self.edit(0, "file")
        (ws / "other").write_text("scratch\n")
        (ws / "extra").write_text("scratch\n")
        (ws / "cache").mkdir()
        (ws / "cache" / "stale").write_text("scratch\n")
        with self.assertRaisesRegex(RuntimeError, "dirty"):
            self.v.tree(ws)
        self.v.refresh(ws, self.base)
        self.assertEqual(self.v.node(ws), self.base)
        self.assertEqual((ws / "file").read_text(), "base\n")
        self.assertEqual((ws / "other").read_text(), "base\n")
        for name in ("extra", "cache/stale"):
            self.assertFalse((ws / name).exists(), name)

    def test_a_slot_can_start_again_after_main_has_moved(self):
        ws, first = self.edit(0, "file")
        self.assertTrue(self.v.publish(ws, first, self.base, self.v.tree(ws)))
        for revision in (first, self.base, first):
            self.v.refresh(ws, revision)
            self.assertEqual(self.v.node(ws), revision)

    def test_only_a_direct_child_of_expected_is_published(self):
        ws, _ = self.edit(0, "file")
        (ws / "other").write_text("second\n")
        second = self.v.commit(ws, "second")
        with self.assertRaisesRegex(RuntimeError, "wrong parent"):
            self.v.publish(ws, second, self.base, self.v.tree(ws))
        self.assertEqual(self.v._head(), self.base)

    def test_publication_leaves_the_gitbutler_target_at_base(self):
        ws, first = self.edit(0, "file")
        self.assertTrue(self.v.publish(ws, first, self.base, self.v.tree(ws)))
        self.assertEqual(self.v._head(), first)
        self.assertEqual(self.v.git("rev-parse", "refs/heads/main").stdout.strip(), self.base)

    def test_a_conflicted_commit_cannot_be_verified_or_published(self):
        left, a = self.edit(0, "file")
        right, b = self.edit(1, "file")
        conflicted = self.v.but(left, "pick", b)["commits"][0]["newCommitId"]
        with self.assertRaisesRegex(RuntimeError, "unresolved"):
            self.v.publish(left, conflicted, a, "0" * 40)
        with self.assertRaises(RuntimeError):
            self.v.tree(left)

    def test_a_conflict_leaves_the_integration_checkout_at_the_parent(self):
        left, a = self.edit(0, "file")
        right, b = self.edit(1, "file")
        self.assertFalse(self.v.assemble(self.base, [(left, a), (right, b)]))
        self.assertEqual(self.v.node(self.v.main), self.base)
        self.v.tree(self.v.main)

    def test_two_changes_assemble_into_one_commit_on_the_parent(self):
        left, a = self.edit(0, "file")
        right, b = self.edit(1, "other")
        self.assertTrue(self.v.assemble(self.base, [(left, a), (right, b)]))
        revision = self.v.commit(self.v.main, "both")
        tree = self.v.tree(self.v.main)
        self.assertTrue(self.v.publish(self.v.main, revision, self.base, tree))
        self.v.audit(revision, tree)
        self.assertEqual((self.v.main / "file").read_text(), "task 0\n")
        self.assertEqual((self.v.main / "other").read_text(), "task 1\n")


if __name__ == "__main__":
    unittest.main()
