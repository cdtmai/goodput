import tempfile
import time
import unittest
from bench import run
from report import frontier, flatten


class Smoke(unittest.TestCase):
    def test_independent(self):
        for mode in ("worktree", "clone", "serial-setup"):
            r = run(mode,"independent",2)
            self.assertTrue(r["valid"])
            self.assertEqual(r["verified"],2)

    def test_linked(self):
        for seed in (1, 5):
            r = run("serial-setup","linked",2,seed)
            self.assertEqual([e["status"] for e in r["events"]], ["ok","semantic"])
            self.assertTrue(r["valid"])

    def test_hot(self):
        r = run("clone","hot",2,4)
        self.assertEqual([e["status"] for e in r["events"]], ["ok","text_conflict"])

    def test_frontier(self):
        self.assertEqual(frontier({"a":(4,2,1),"b":(3,3,1),"c":(5,4,3)}),{"a","c"})

    def test_pairing(self):
        row=dict(workload="hot",workers=10,valid=False)
        with self.assertRaises(ValueError):
            list(flatten([dict(row,mode="a",seed=1),dict(row,mode="b",seed=2)]))

    def test_limits(self):
        with self.assertRaises(ValueError):
            run("clone","linked",3)


class QueueChecks(unittest.TestCase):
    def test_reuse(self):
        from queue_run import replay
        r = replay("pooled", 2, 3, .01)
        self.assertTrue(r["valid"])
        self.assertEqual(r["verified"], 6)
        self.assertEqual(len({e["main"] for e in r["events"]}),6)
        self.assertTrue(all(e["end_s"]>=e["begin_s"]>=e["submit_s"] for e in r["events"]))
        self.assertGreaterEqual(r["setup_amplification"],0)

    def test_clone_sync(self):
        from queue_run import replay
        self.assertEqual(replay("clone",2,2,0)["verified"],4)

    def test_wrong_tree(self):
        from vcs import GitBackend
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as repo:
            v = GitBackend(Path(repo),"pooled")
            v.init_repo()
            (v.main / "file").write_text("one")
            rev = v.snapshot()
            ws = v.create_workspace(0)
            (ws / "file").write_text("two")
            new = v.commit(ws,"edit")
            with self.assertRaises(RuntimeError):
                v.publish(ws,new,rev,"unverified-tree")
            self.assertTrue(v.publish(ws,new,rev,v.tree(ws)))
            self.assertFalse(v.publish(ws,new,rev,v.tree(ws)))

    def test_semantic(self):
        from queue_run import replay
        r = replay("pooled", 2, 2, 0, "linked")
        self.assertEqual(r["verified"],2)
        self.assertEqual(sum(e["status"]=="semantic" for e in r["events"]),2)

    def test_open_loop(self):
        from queue_run import replay
        r = replay("pooled",1,4,.02,rate=500)
        self.assertGreaterEqual(r["peak_outstanding"],2)
        self.assertEqual(r["verified"],4)

    def test_all_policies_reject_invalid_combinations(self):
        from queue_run import replay, POLICIES
        for p in POLICIES:
            r = replay("pooled",4,2,0,"linked",policy=p,retries=10)
            self.assertEqual(r["verified"],4)
            self.assertEqual(sum(e["status"]=="semantic" for e in r["events"]),4)

    def test_batch_split(self):
        from queue_run import replay
        r = replay("pooled",8,2,.03,"linked",policy="batched_queue")
        self.assertEqual(r["verified"],8)
        for c in r["checks"]:
            if len(c["ids"])>1 and c["status"]!="ok":
                self.assertTrue(all(any(e["task"]==i for e in r["events"]) for i in c["ids"]))

    def test_shared_backend(self):
        from setup_probe import probe
        self.assertFalse(probe(2,True,0,edits=True)["errors"])

class ArchiveChecks(unittest.TestCase):
    def test_matched_results(self):
        import json
        from pathlib import Path
        from queue_run import POLICIES
        for name,delay in (("zero",0),("policies",.05)):
            path = Path(__file__).parent / "results" / f"{name}-7430.jsonl"
            rows = list(map(json.loads,path.read_text().splitlines()))
            self.assertEqual(len(rows),18)
            self.assertEqual({(r["kind"],r["seed"],r["policy"]) for r in rows},
                             {(k,i,p) for k in ("hot","independent") for i in (1,2,3) for p in POLICIES})
            for r in rows:
                self.assertTrue(r["valid"])
                self.assertEqual(r["delay"],delay)
                landed = [e for e in r["events"] if e["status"]=="ok"]
                self.assertEqual(len(landed),r["verified"])
                self.assertEqual(len({e["task"] for e in landed}),len(landed))
                self.assertEqual({e["task"] for e in r["events"]},set(range(24)))
                self.assertTrue(all(e["main"] and e["tree"] for e in landed))

class SweepTests(unittest.TestCase):
    def test_archive(self):
        from audit import audit
        from pathlib import Path
        for suite in ("load","conflicts"):
            records = audit(Path(__file__).parent/"results"/f"{suite}-1812.jsonl",suite)
            self.assertEqual(len(records),12)

    def test_controls(self):
        from queue_run import replay
        for opts in (dict(conflict_rate=.1),dict(conflict_mode="semantic",conflict_rate=.51),
                     dict(kind="hot",conflict_mode="textual"),dict(backoff_ms=-1)):
            with self.assertRaises(ValueError):
                replay("pooled",2,1,0,**opts)

class AdmissionAndPacking(unittest.TestCase):
    def test_evidence(self):
        from review import rows
        for name, n in (("fanout",2),("strategies",33),("pools",12)):
            self.assertEqual(len(rows(name)),n)

    def test_unsupported_packing(self):
        from queue_run import replay
        with self.assertRaises(ValueError):
            replay("clone",2,1,0,policy="batched_queue",greedy=True)
        with self.assertRaises(ValueError):
            replay("pooled",2,1,0,disjoint=True)

    def test_smoke_against_published_parent(self):
        from queue_run import replay
        for seed in (1,5):
            r = replay("pooled",1,2,0,kind="linked",seed=seed,
                       policy="batched_queue",greedy=True,disjoint=True,smoke_ms=2)
            self.assertEqual([e["status"] for e in r["events"]],["ok","smoke_reject"])
            self.assertEqual(len(r["checks"]),1)

    def test_prefix_probe_sees_the_batch(self):
        from queue_run import replay
        # With no declared dependency both halves of a pair can reach one batch.
        args = dict(kind="linked",policy="batched_queue",greedy=True,smoke_ms=1)
        with self.assertRaises(ValueError):
            replay("pooled",2,1,0,probe="prefix",policy="batched_queue",greedy=True)
        seen = set()
        for seed in range(1,9):
            r = replay("pooled",2,1,.01,seed=seed,probe="prefix",**args)
            self.assertEqual(r["verified"],1)
            self.assertEqual(sorted(e["status"] for e in r["events"]),["ok","smoke_reject"])
            # The mismatch never reaches the full check, batched or not.
            self.assertEqual([c["status"] for c in r["checks"]],["ok"])
            seen.update(p["status"] for p in r["probes"])
        self.assertLessEqual(seen,{"admit","smoke_defer","smoke_reject"})

    def test_prefix_probe_defers_then_classifies_on_a_fresh_parent(self):
        import queue
        from unittest import mock
        from queue_run import replay

        class BothReady(queue.Queue):
            """Holds the first item until the second is queued, so both share a batch."""
            def get(self,*args,**kwargs):
                item = super().get(*args,**kwargs)
                if not getattr(self,"waited",False):
                    self.waited = True
                    end = time.monotonic()+30
                    while not self.qsize() and time.monotonic()<end:
                        time.sleep(.005)
                return item

        with mock.patch("queue_run.queue.Queue",BothReady):
            r = replay("pooled",2,1,0,kind="linked",policy="batched_queue",
                       greedy=True,smoke_ms=1,probe="prefix")
        first,deferred,again = r["probes"]
        self.assertEqual([p["status"] for p in r["probes"]],["admit","smoke_defer","smoke_reject"])
        self.assertEqual([deferred["task"],again["task"]],[deferred["task"]]*2)
        self.assertEqual([first["batch"],deferred["batch"],again["batch"]],[[],[first["task"]],[]])
        self.assertEqual(deferred["parent"],first["parent"])
        self.assertNotEqual(again["parent"],first["parent"])
        # The accepted prefix is what gets the full check and lands, without the deferred edit.
        self.assertEqual([(c["ids"],c["status"],c["tree"]) for c in r["checks"]],
                         [((first["task"],),"ok",first["tree"])])
        self.assertNotEqual(deferred["tree"],first["tree"])
        self.assertEqual(r["verified"],1)

    def test_kept_trees_can_be_opened_after_the_replay(self):
        from pathlib import Path
        from queue_run import replay
        from vcs import git
        args = dict(kind="linked",policy="batched_queue",greedy=True,smoke_ms=1)
        with tempfile.TemporaryDirectory() as tmp:
            bundle, clone = Path(tmp)/"trees.bundle", Path(tmp)/"clone"
            with self.assertRaises(ValueError):
                replay("pooled",2,1,0,keep_trees=bundle,**args)
            r = replay("pooled",2,1,0,probe="prefix",keep_trees=bundle,**args)
            git(Path(tmp),"init","-q",str(clone))
            git(clone,"fetch","-q",str(bundle),"refs/probes/*:refs/probes/*")
            for i,p in enumerate(r["probes"]):
                self.assertEqual(git(clone,"rev-parse",f"refs/probes/{i}^{{tree}}").stdout.strip(),p["tree"])
                git(clone,"ls-tree","-r",p["tree"])
            with self.assertRaises(ValueError):
                replay("pooled",2,1,0,probe="prefix",keep_trees=bundle,**args)

    def test_kept_trees_do_not_replace_a_file_created_during_the_replay(self):
        from pathlib import Path
        from unittest import mock
        import queue_run
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp).resolve()/"trees.bundle"
            real = queue_run.git
            def intrude(root,*args,**kwargs):
                if args[:2]==("bundle","create"):
                    bundle.write_text("someone else's")
                return real(root,*args,**kwargs)
            with mock.patch.object(queue_run,"git",intrude), self.assertRaises(FileExistsError):
                queue_run.replay("pooled",2,1,0,kind="linked",policy="batched_queue",greedy=True,
                                 smoke_ms=1,probe="prefix",keep_trees=bundle)
            self.assertEqual(bundle.read_text(),"someone else's")
            self.assertEqual([p.name for p in Path(tmp).iterdir()],["trees.bundle"])

    def test_kept_trees_path_may_not_be_a_dangling_symlink(self):
        from pathlib import Path
        from queue_run import replay
        with tempfile.TemporaryDirectory() as tmp:
            link, target = Path(tmp)/"trees.bundle", Path(tmp)/"elsewhere"
            link.symlink_to(target)
            with self.assertRaises(ValueError):
                replay("pooled",2,1,0,kind="linked",policy="batched_queue",greedy=True,
                       smoke_ms=1,probe="prefix",keep_trees=link)
            self.assertFalse(target.exists())

    def test_repack(self):
        from queue_run import replay
        r = replay("pooled",4,3,.01,policy="batched_queue",greedy=True,
                   conflict_mode="textual",conflict_rate=.5,retries=6)
        self.assertEqual(r["verified"],12)
        self.assertEqual(r["text_splits"],0)
        self.assertEqual(len(r["probes"]),len(r["events"]))
