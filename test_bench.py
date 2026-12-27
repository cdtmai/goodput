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
        from bench import git, confirm_main
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as repo:
            git(repo,"init","-q","-b","main")
            git(repo,"commit","-qm","base","--allow-empty")
            with self.assertRaises(RuntimeError):
                confirm_main(repo,"mismatched",[])

    def test_semantic(self):
        from queue_run import replay
        r = replay("pooled", 2, 2, 0, "linked")
        self.assertEqual(r["verified"],2)
        self.assertEqual(sum(e["status"]=="semantic" for e in r["events"]),2)
