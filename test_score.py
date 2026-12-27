import json
import unittest
from pathlib import Path
from score import PROFILES, compare


class TestScore(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("examples/illustration.json").read_text())
        self.test = self.data["candidate"]

    def test_profiles(self):
        self.assertTrue(all(sum(w) == 100 for w in PROFILES.values()))
        scores = compare(self.data)["scores"]
        self.assertGreater(scores["delivery"], 100)
        self.assertLess(scores["limited_hardware"], 100)

    def test_parity(self):
        self.test.update(self.data["reference"])
        self.test["p95_seconds"] += 1
        self.assertEqual(set(compare(self.data)["scores"].values()), {100})

    def test_unsafe(self):
        self.test["eligible"] = False
        self.assertNotIn("scores", compare(self.data))

    def test_unmatched(self):
        self.test["cell"] = "different"
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_zero(self):
        self.test["verified"] = 0
        self.assertIn("unranked", compare(self.data))

    def test_bad_latency(self):
        self.test["p95_seconds"] = -1
        with self.assertRaises(ValueError):
            compare(self.data)
