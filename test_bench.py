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
