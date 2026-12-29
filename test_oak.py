import tempfile
import unittest
from pathlib import Path

from adapters import oak
from queue_run import replay
from vcs import backend


@unittest.skipUnless(oak.executable(), "the tested Oak release is not installed")
class Oak(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v = backend("oak", Path(tmp.name), "pooled")
        self.v.init_repo()
        for name in ("file", "other"):
            (self.v.main / name).write_text("base\n")
        self.base = self.v.snapshot()

    def edit(self, wid, name, text=None):
        ws = self.v.create_workspace(wid)
        (ws / name).write_text(text or f"task {wid}\n")
        return ws, self.v.commit(ws, f"task-{wid}")

    def land(self, ws, revision, parent):
        self.assertTrue(self.v.assemble(parent, [(ws, revision)]))
        landed = self.v.commit(self.v.main, "land")
        self.assertTrue(self.v.publish(self.v.main, landed, parent, self.v.tree(self.v.main)))
        return landed

    def test_stale_proposals_are_brought_up_to_date_one_after_another(self):
        # Several publications: a later pull needs the history of earlier squash merges.
        proposals = [self.edit(i, f"new{i}") for i in range(4)]
        head = self.base
        for ws, revision in proposals:
            head = self.land(ws, revision, head)
        self.v.audit(head, self.v.tree(self.v.main))
        for i in range(4):
            self.assertEqual((self.v.main / f"new{i}").read_text(), f"task {i}\n")

    def test_oak_merge_alone_accepts_a_stale_parent(self):
        """Why publish needs its own lock and check: this is the behaviour it guards against."""
        left, _ = self.edit(0, "file")
        right, _ = self.edit(1, "other")
        self.v.oak(left, "merge")
        self.v.oak(right, "merge")
        check = self.v.root / "after"
        self.v.oak(self.v.root, "clone", oak.REPOSITORY, str(check), "-r", self.v.url)
        self.assertEqual((check / "file").read_text(), "task 0\n")
        self.assertEqual((check / "other").read_text(), "task 1\n")

    def test_publish_rejects_a_stale_parent_and_a_proposal_built_elsewhere(self):
        left, a = self.edit(0, "file")
        right, b = self.edit(1, "other")
        self.assertTrue(self.v.publish(left, a, self.base, self.v.tree(left)))
        self.assertFalse(self.v.publish(right, b, self.base, self.v.tree(right)))
        with self.assertRaisesRegex(RuntimeError, "wrong parent"):
            self.v.publish(right, b, a, self.v.tree(right))

    def test_a_conflict_leaves_the_integration_checkout_at_the_parent(self):
        left, a = self.edit(0, "file")
        right, b = self.edit(1, "file")
        self.assertTrue(self.v.publish(left, a, self.base, self.v.tree(left)))
        self.assertFalse(self.v.assemble(a, [(right, b)]))
        self.assertEqual((self.v.main / "file").read_text(), "task 0\n")
        self.v.tree(self.v.main)

    def test_refresh_discards_commits_and_scratch(self):
        ws, _ = self.edit(0, "file")
        (ws / "extra").write_text("scratch\n")
        (ws / ".oakignore").write_text("cache/\n")
        (ws / "cache").mkdir()
        (ws / "cache" / "stale").write_text("scratch\n")
        self.v.refresh(ws, self.base)
        self.assertEqual((ws / "file").read_text(), "base\n")
        for name in ("extra", "cache/stale", ".oakignore"):
            self.assertFalse((ws / name).exists(), name)

    def test_groups_are_reported_as_unsupported(self):
        left, a = self.edit(0, "file")
        right, b = self.edit(1, "other")
        with self.assertRaises(NotImplementedError):
            self.v.assemble(self.base, [(left, a), (right, b)])
        with self.assertRaises(NotImplementedError):
            replay("pooled", 4, 2, 0, engine="oak", policy="batched_queue")


if __name__ == "__main__":
    unittest.main()
