import gc
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

import bench
import setup_probe
from adapters import oak
from queue_run import replay
from vcs import backend


@unittest.skipUnless(oak.executable(), "the tested Oak release is not installed")
class Oak(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v = backend("oak", Path(tmp.name), "pooled")
        self.addCleanup(self.v.close)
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

    def test_new_files_publish_directly(self):
        ws = self.v.create_workspace(0)
        (ws / "added").write_text("abc\n")
        (ws / "tool").write_text("#!/bin/sh\n")
        (ws / "tool").chmod(0o755)
        revision = self.v.commit(ws, "add files")
        tree = self.v.tree(ws)
        self.assertTrue(self.v.publish(ws, revision, self.base, tree))
        self.v.audit(revision, tree)
        self.assertTrue((self.v.main / "tool").stat().st_mode & 0o100)

    def test_competing_new_files_give_one_success_and_one_stale_rejection(self):
        rivals = [self.edit(i, f"new{i}") for i in range(2)]
        rivals = [(ws, revision, self.v.tree(ws)) for ws, revision in rivals]
        start = threading.Barrier(len(rivals), timeout=60)

        def publish(rival):
            start.wait()
            return self.v.publish(rival[0], rival[1], self.base, rival[2])

        with ThreadPoolExecutor(len(rivals)) as pool:
            self.assertEqual(sorted(pool.map(publish, rivals)), [False, True])

    def test_a_failed_check_after_the_merge_stops_further_publication(self):
        left, a = self.edit(0, "new-left")
        right, b = self.edit(1, "new-right")
        trees = self.v.tree(left), self.v.tree(right)
        with mock.patch.object(self.v, "_save", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(RuntimeError, "may have advanced"):
                self.v.publish(left, a, self.base, trees[0])
        self.assertNotEqual(self.v._head(), self.base)
        # Not False: a stale rejection would let a queue carry on over an unverified main.
        with self.assertRaisesRegex(RuntimeError, "may have advanced"):
            self.v.publish(right, b, self.base, trees[1])

    def test_an_ignored_file_in_a_nested_oak_folder_changes_the_tree(self):
        """Status says nothing about an ignored file, so only the fingerprint can show it."""
        ws = self.v.create_workspace(0)
        # The ignore rule has to be committed, or the rule itself makes the checkout dirty.
        (ws / ".oakignore").write_text("data\n")
        self.v.commit(ws, "ignore data")
        clean = self.v.tree(ws)
        (ws / "project" / ".oak").mkdir(parents=True)
        (ws / "project" / ".oak" / "data").write_text("unseen\n")
        self.assertEqual(self.v.oak(ws, "status", "--porcelain").stdout, "")
        self.assertNotEqual(self.v.tree(ws), clean)

    def test_a_publication_adds_to_each_transport_cost(self):
        before = self.v.transport_costs()
        ws, revision = self.edit(0, "file")
        self.assertTrue(self.v.publish(ws, revision, self.base, self.v.tree(ws)))
        after = self.v.transport_costs()
        self.assertEqual(sorted(after), ["push", "ref_advance", "ref_read"])
        for cost in after:
            self.assertGreater(after[cost], before[cost])

    def test_groups_are_reported_as_unsupported(self):
        left, a = self.edit(0, "file")
        right, b = self.edit(1, "other")
        with self.assertRaises(NotImplementedError):
            self.v.assemble(self.base, [(left, a), (right, b)])
        with self.assertRaises(NotImplementedError):
            replay("pooled", 1, 1, 0, engine="oak", policy="batched_queue")


class OakExecutable(unittest.TestCase):
    def resolved(self, override):
        said = subprocess.CompletedProcess([], 0, stdout=oak.VERSION + "\n")
        with mock.patch.dict("os.environ", {"OAK_BIN": override}), \
                mock.patch.object(oak.shutil, "which", return_value=override), \
                mock.patch.object(oak.subprocess, "run", return_value=said):
            return oak.executable()

    def test_a_relative_override_becomes_an_absolute_path(self):
        self.assertEqual(self.resolved("tools/oak"), str(Path.cwd() / "tools" / "oak"))

    def test_dot_dot_is_left_for_the_system_to_resolve(self):
        # After a symlink, `..` means the parent of its target, so it must not be collapsed.
        self.assertEqual(self.resolved("/opt/link/../oak"), "/opt/link/../oak")
        self.assertEqual(self.resolved("link/../oak"), f"{Path.cwd()}/link/../oak")


class OakFingerprint(unittest.TestCase):
    """Needs no Oak: the fingerprint only reads files."""

    def test_only_the_root_metadata_folder_is_left_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            for folder in (ws / ".oak", ws / "project" / ".oak"):
                folder.mkdir(parents=True)
                (folder / "data").write_text("one\n")
            before = oak.OakBackend._content(ws)
            (ws / ".oak" / "data").write_text("two\n")
            self.assertEqual(oak.OakBackend._content(ws), before)
            (ws / "project" / ".oak" / "data").write_text("two\n")
            self.assertNotEqual(oak.OakBackend._content(ws), before)


@unittest.skipUnless(oak.executable(), "the tested Oak release is not installed")
class OakServerLifetime(unittest.TestCase):
    """The server stops when a run ends, without waiting for garbage collection."""

    def setUp(self):
        self.servers = []
        start = subprocess.Popen

        def record(args, **options):
            process = start(args, **options)
            if "serve" in args:
                self.servers.append(process)
            return process

        patched = mock.patch("subprocess.Popen", side_effect=record)
        patched.start()
        self.addCleanup(patched.stop)
        gc.disable()
        self.addCleanup(gc.enable)

    def assert_stopped(self, count):
        self.assertEqual(len(self.servers), count)
        self.assertEqual([p.poll() is None for p in self.servers], [False] * count)

    def test_every_runner_stops_its_server(self):
        for _ in range(2):
            replay("pooled", 1, 1, 0, engine="oak")
        bench.run("worktree", "independent", 1, engine="oak")
        setup_probe.probe(1, True, 0, engine="oak")
        self.assert_stopped(4)

    def test_a_failed_run_stops_its_server(self):
        with mock.patch.object(oak.OakBackend, "snapshot", side_effect=RuntimeError("boom")):
            with self.assertRaisesRegex(RuntimeError, "boom"):
                replay("pooled", 1, 1, 0, engine="oak")
        self.assert_stopped(1)

    def test_a_server_that_does_not_answer_is_stopped(self):
        with mock.patch("socket.create_connection", side_effect=OSError), \
                mock.patch("time.sleep"), tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError, "did not start"):
                backend("oak", Path(tmp), "pooled")
        self.assert_stopped(1)


if __name__ == "__main__":
    unittest.main()
