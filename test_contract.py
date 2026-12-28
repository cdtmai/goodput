import tempfile
import unittest
from pathlib import Path

from adapters import CHALLENGERS, jj
from queue_run import replay, POLICIES
from vcs import BACKENDS, backend

# jj is tested only where it is installed; CI installs it.
INSTALLED = [name for name in BACKENDS if name != "jj" or jj.executable()]


class BackendContract(unittest.TestCase):
    def test_unimplemented_challengers_cannot_be_measured(self):
        self.assertEqual(sorted(CHALLENGERS), ["gitbutler","oak","pijul","sapling"])
        for name in CHALLENGERS:
            with self.subTest(engine=name), tempfile.TemporaryDirectory() as tmp:
                self.assertNotIn(name, BACKENDS)
                self.assertFalse(CHALLENGERS[name].CAPABILITIES["implemented"])
                with self.assertRaises(NotImplementedError):
                    backend(name,Path(tmp),"pooled")

    def test_publication_and_recovery(self):
        for engine in INSTALLED:
            with self.subTest(engine=engine), tempfile.TemporaryDirectory() as tmp:
                v = backend(engine,Path(tmp),"pooled")
                v.init_repo()
                (v.main/"file").write_text("base\n")
                base = v.snapshot()
                left,right = [v.create_workspace(i) for i in range(2)]
                (left/"file").write_text("left\n")
                self.assertEqual((right/"file").read_text(),"base\n")
                a = v.commit(left,"left")
                (right/"file").write_text("right\n")
                b = v.commit(right,"right")
                self.assertFalse(v.assemble(base,[(left,a),(right,b)]))
                self.assertTrue(v.assemble(base,[(left,a)]))
                self.assertEqual((v.main/"file").read_text(),"left\n")
                tree = v.tree(left)
                with self.assertRaises(RuntimeError):
                    v.publish(left,a,base,v.tree(right))
                self.assertTrue(v.publish(left,a,base,tree))
                self.assertFalse(v.publish(right,b,base,v.tree(right)))
                v.audit(a,tree)
                self.assertEqual((v.main/"file").read_text(),"left\n")

    def test_shared_oracle(self):
        for engine in INSTALLED:
            for policy in POLICIES:
                for mode, expected in (("semantic",7),("textual",10)):
                    with self.subTest(engine=engine,policy=policy,mode=mode):
                        r = replay("pooled",2,5,0,engine=engine,policy=policy,
                                   conflict_mode=mode,conflict_rate=.3,retries=20,backoff_ms=1)
                        self.assertEqual(r["verified"],expected)
                        self.assertEqual(sum(e["status"]=="semantic" for e in r["events"]),10-expected)
                        if mode=="semantic":
                            self.assertEqual(r["text_rejects"],0)
                        if policy!="optimistic_rebase":
                            self.assertEqual(len(r["checks"]),sum(a["clean"] for a in r["assemblies"]))
