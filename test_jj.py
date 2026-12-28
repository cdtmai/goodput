import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from adapters import jj
from vcs import backend


@unittest.skipUnless(jj.executable(), "jj is not installed")
class Jujutsu(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v = backend("jj", Path(tmp.name), "pooled")
        self.v.init_repo()
        (self.v.main / "file").write_text("base\n")
        self.base = self.v.snapshot()

    def edit(self, wid, text):
        ws = self.v.create_workspace(wid)
        (ws / "file").write_text(text)
        return ws, self.v.commit(ws, text)

    def test_refresh_discards_scratch_files(self):
        ws, _ = self.edit(0, "left\n")
        (ws / "file").write_text("scratch\n")
        (ws / "extra").write_text("scratch\n")
        self.v.refresh(ws, self.base)
        self.assertEqual((ws / "file").read_text(), "base\n")
        self.assertFalse((ws / "extra").exists())

    def test_an_unresolved_commit_is_never_published(self):
        left, a = self.edit(0, "left\n")
        right, b = self.edit(1, "right\n")
        self.v.jj(right, "rebase", "-s", b, "--onto", a)
        rebased = self.v.log(right, "@-", "commit_id")
        with self.assertRaises(RuntimeError):
            self.v.tree(right)
        with self.assertRaises(RuntimeError):
            self.v.publish(right, rebased, a, self.v._tree(rebased))
        self.assertEqual(self.v._head(), self.base)

    def move_bookmark(self, revision):
        """A writer using jj directly: move its main bookmark and export to Git."""
        self.v.jj(self.v.main, "bookmark", "set", "main", "--allow-backwards", "-r", revision)
        self.v.jj(self.v.main, "git", "export")

    def test_an_unsynchronised_jj_bookmark_cannot_move_main(self):
        left, a = self.edit(0, "left\n")
        _, b = self.edit(1, "right\n")
        tree = self.v.tree(left)
        self.move_bookmark(b)
        self.assertEqual(self.v._head(), self.base)
        self.assertTrue(self.v.publish(left, a, self.base, tree))
        self.move_bookmark(b)
        self.assertEqual(self.v._head(), a)

    def test_a_jj_writer_who_imported_main_can_move_it_and_is_not_overwritten(self):
        left, a = self.edit(0, "left\n")
        _, b = self.edit(1, "right\n")
        tree = self.v.tree(left)
        self.v.jj(self.v.main, "git", "import")
        self.move_bookmark(b)
        self.assertEqual(self.v._head(), b)
        self.assertFalse(self.v.publish(left, a, self.base, tree))
        self.assertEqual(self.v._head(), b)

    def test_an_export_based_on_an_older_main_is_refused(self):
        left, a = self.edit(0, "left\n")
        _, b = self.edit(1, "right\n")
        tree = self.v.tree(left)
        self.v.jj(self.v.main, "git", "import")
        self.v.jj(self.v.main, "bookmark", "set", "main", "-r", b)
        self.assertTrue(self.v.publish(left, a, self.base, tree))
        self.v.jj(self.v.main, "git", "export")  # warns and leaves the ref alone
        self.assertEqual(self.v._head(), a)

    def test_main_moving_just_before_the_update_is_not_overwritten(self):
        left, a = self.edit(0, "left\n")
        _, b = self.edit(1, "right\n")
        tree = self.v.tree(left)
        run = self.v.git

        def rival_first(*args, **kwargs):
            if args[0] == "update-ref":
                run("update-ref", "refs/heads/main", b, self.base)
            return run(*args, **kwargs)

        self.v.git = rival_first
        self.assertFalse(self.v.publish(left, a, self.base, tree))
        self.assertEqual(run("rev-parse", "refs/heads/main").stdout.strip(), b)

    def test_independent_instances_publish_once(self):
        rivals = [self.edit(i, f"rival {i}\n") for i in range(2)]
        trees = [self.v.tree(ws) for ws, _ in rivals]
        instances = [self.v, backend("jj", self.v.root, "pooled")]
        both = threading.Barrier(2, timeout=60)

        def publish(i):
            v, run = instances[i], instances[i].git

            def together(*args, **kwargs):
                if args[0] == "update-ref":
                    both.wait()  # both have passed every check before either writes
                return run(*args, **kwargs)

            v.git = together
            return v.publish(rivals[i][0], rivals[i][1], self.base, trees[i])

        with ThreadPoolExecutor(2) as pool:
            won = list(pool.map(publish, range(2)))
        self.assertEqual(sorted(won), [False, True])
        self.assertEqual(instances[1]._head(), rivals[won.index(True)][1])

    def test_copy_modes_are_unsupported(self):
        for mode in ("clone", "reflink"):
            with self.subTest(mode=mode), self.assertRaises(NotImplementedError):
                backend("jj", self.v.root, mode)


if __name__ == "__main__":
    unittest.main()
