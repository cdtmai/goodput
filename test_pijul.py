import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from adapters import pijul
from vcs import backend


@unittest.skipUnless(pijul.executable(), "pijul is not installed")
class Pijul(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v = backend("pijul", Path(tmp.name), "pooled")
        self.v.init_repo()
        for name in ("file", "other"):
            (self.v.main / name).write_text("base\n")
        self.base = self.v.snapshot()

    def edit(self, wid, name):
        ws = self.v.create_workspace(wid)
        with (ws / name).open("a") as handle:
            handle.write(f"task {wid}\n")
        return ws, self.v.commit(ws, f"task-{wid}")

    def raw_apply(self, revision):
        """A writer using pijul directly: it applies to main without the adapter's lock."""
        have = set(self.v.hashes("main"))
        missing = [h for h in self.v.hashes(revision) if h not in have]
        self.v.pijul(self.v.store, "apply", "--channel", "main", *missing)

    def test_refresh_discards_scratch_files_and_recorded_changes(self):
        ws, _ = self.edit(0, "file")
        (ws / "extra").write_text("scratch\n")
        self.v.refresh(ws, self.base)
        self.assertEqual((ws / "file").read_text(), "base\n")
        self.assertFalse((ws / "extra").exists())

    def test_independent_instances_publish_once(self):
        rivals = [self.edit(i, name) for i, name in enumerate(("file", "other"))]
        instances = [self.v, backend("pijul", self.v.root, "pooled")]
        start = threading.Barrier(2, timeout=60)

        def publish(i):
            start.wait()
            ws, revision = rivals[i]
            return instances[i].publish(ws, revision, self.base, revision)

        with ThreadPoolExecutor(2) as pool:
            won = list(pool.map(publish, range(2)))
        self.assertEqual(sorted(won), [False, True])
        self.assertEqual(self.v._head(), rivals[won.index(True)][1])

    def test_a_raw_writer_before_the_comparison_wins(self):
        left, a = self.edit(0, "file")
        _, b = self.edit(1, "other")
        self.raw_apply(b)
        self.assertFalse(self.v.publish(left, a, self.base, a))
        self.assertEqual(self.v._head(), b)

    def test_the_gap_a_raw_writer_after_the_comparison_is_merged_in(self):
        """Not atomic: the call raises, but main already holds a state nobody verified."""
        left, a = self.edit(0, "file")
        _, b = self.edit(1, "other")
        run = self.v.pijul

        def rival_first(cwd, *args):
            if args[0] == "apply":
                self.v.pijul = run
                self.raw_apply(b)
            return run(cwd, *args)

        self.v.pijul = rival_first
        with self.assertRaisesRegex(RuntimeError, "unverified state"):
            self.v.publish(left, a, self.base, a)
        self.assertNotIn(self.v._head(), (self.base, a, b))

    def test_only_a_direct_child_of_expected_is_published(self):
        ws, first = self.edit(0, "file")
        with (ws / "other").open("a") as handle:
            handle.write("second\n")
        second = self.v.commit(ws, "second")
        for instance in (self.v, backend("pijul", self.v.root, "pooled")):
            with self.assertRaisesRegex(RuntimeError, "wrong parent"):
                instance.publish(ws, second, self.base, second)
        self.assertEqual(self.v._head(), self.base)
        self.assertTrue(self.v.publish(ws, first, self.base, first))
        self.assertTrue(self.v.publish(ws, second, first, second))

    def test_a_change_recorded_outside_the_adapter_is_refused(self):
        ws = self.v.create_workspace(0)
        with (ws / "file").open("a") as handle:
            handle.write("recorded by hand\n")
        self.v.pijul(ws, "record", "-a", "-m", "by hand")
        with (ws / "other").open("a") as handle:
            handle.write("then through the adapter\n")
        with self.assertRaisesRegex(RuntimeError, "outside the adapter"):
            self.v.commit(ws, "second")

    def test_the_gap_a_change_recorded_during_commit_is_not_detected(self):
        """Only cooperating writers: the check and the record are separate steps."""
        ws = self.v.create_workspace(0)
        run = self.v.pijul

        def rival_first(cwd, *args):
            if args[0] == "record":
                self.v.pijul = run
                (ws / "other").write_text("base\nby hand\n")
                run(ws, "record", "-a", "-m", "by hand")
                (ws / "file").write_text("base\nthrough the adapter\n")
            return run(cwd, *args)

        self.v.pijul = rival_first
        revision = self.v.commit(ws, "candidate")
        self.assertTrue(self.v.publish(ws, revision, self.base, revision))
        self.v.audit(revision, revision)
        self.assertEqual((self.v.main / "other").read_text(), "base\nby hand\n")

    def test_untracked_links_are_refused_whatever_they_point_to(self):
        ws = self.v.create_workspace(0)
        (self.v.root / "empty").mkdir()
        for target in (self.v.root / "empty", self.v.root / "absent", ws / "file"):
            link = ws / "link"
            link.symlink_to(target)
            with self.subTest(target=target.name), self.assertRaisesRegex(RuntimeError, "unrecorded"):
                self.v.tree(ws)
            link.unlink()
        self.assertEqual(self.v.tree(ws), self.base)

    def test_copy_modes_are_unsupported(self):
        for mode in ("clone", "reflink"):
            with self.subTest(mode=mode), self.assertRaises(NotImplementedError):
                backend("pijul", self.v.root, mode)


if __name__ == "__main__":
    unittest.main()
