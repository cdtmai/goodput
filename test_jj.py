import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor, TimeoutError as StillWaiting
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

    def test_jj_alone_does_not_compare_and_swap_main(self):
        _, a = self.edit(0, "left\n")
        _, b = self.edit(1, "right\n")
        operation = self.v.jj(self.v.main, "op", "log", "--no-graph", "--limit", "1",
                              "-T", "self.id()").stdout
        for revision in (a, b):
            self.v.jj(self.v.main, "--at-op", operation, "bookmark", "set", "main", "-r", revision)
        with self.assertRaisesRegex(RuntimeError, "conflicted"):
            self.v._head()

    def test_a_second_instance_waits_and_then_loses(self):
        left, a = self.edit(0, "left\n")
        right, b = self.edit(1, "right\n")
        trees = self.v.tree(left), self.v.tree(right)
        other = backend("jj", self.v.root, "pooled")
        inside, release = threading.Event(), threading.Event()
        read = self.v._head

        def pause_after_reading():
            head = read()
            if not inside.is_set():
                inside.set()
                release.wait(60)
            return head

        self.v._head = pause_after_reading
        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(self.v.publish, left, a, self.base, trees[0])
            self.assertTrue(inside.wait(60))
            second = pool.submit(other.publish, right, b, self.base, trees[1])
            try:
                with self.assertRaises(StillWaiting):
                    second.result(timeout=3)
            finally:
                release.set()
            self.assertEqual((first.result(), second.result()), (True, False))
        self.assertEqual(other._head(), a)

    def test_publication_waits_for_another_process(self):
        ws, a = self.edit(0, "left\n")
        tree = self.v.tree(ws)
        holder = subprocess.Popen(
            [sys.executable, "-c",
             "import fcntl,sys; f=open(sys.argv[1],'a'); fcntl.flock(f,fcntl.LOCK_EX); "
             "print('held',flush=True); sys.stdin.read()",
             str(self.v.main / ".jj" / "goodput-publish.lock")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        with ThreadPoolExecutor(1) as pool:
            try:
                self.assertEqual(holder.stdout.readline(), "held\n")
                job = pool.submit(self.v.publish, ws, a, self.base, tree)
                with self.assertRaises(StillWaiting):
                    job.result(timeout=3)
            finally:
                holder.communicate(timeout=60)
            self.assertTrue(job.result(timeout=60))

    def test_copy_modes_are_unsupported(self):
        for mode in ("clone", "reflink"):
            with self.subTest(mode=mode), self.assertRaises(NotImplementedError):
                backend("jj", self.v.root, mode)


if __name__ == "__main__":
    unittest.main()
