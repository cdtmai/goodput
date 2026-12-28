import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import matched
from adapters import jj


class Matched(unittest.TestCase):
    def test_runs_are_paired_and_the_order_is_counterbalanced(self):
        runs = list(matched.cells())
        pairs = [runs[i:i + 2] for i in range(0, len(runs), 2)]
        first = {}
        for a, b in pairs:
            self.assertEqual({a["engine"], b["engine"]}, {"git", "jj"})
            self.assertEqual({**a, "engine": None}, {**b, "engine": None})
            key = a["seed"], a["engine"]
            first[key] = first.get(key, 0) + 1
        self.assertEqual(sorted(first), [(1, "git"), (2, "jj"), (3, "git"), (4, "jj")])

    def test_records_keep_operations_and_failures(self):
        small = dict(next(matched.cells()), workers=2, delay=0)
        engines = ["git", "jj"] if jj.executable() else ["git"]
        trials = [dict(small, engine=e) for e in engines] + [dict(small, mode="nonsense")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.jsonl"
            with contextlib.redirect_stdout(io.StringIO()):
                matched.run(path, trials)
            rows = [json.loads(line) for line in path.read_text().splitlines()]
        for row in rows[:-1]:
            self.assertTrue(row["valid"], row.get("error"))
            self.assertEqual(row["operations"]["create_workspace"]["calls"], 2)
            self.assertEqual(row["operations"]["audit"]["calls"], 1)
            # audit refreshes internally; only the runner's own refreshes count.
            self.assertEqual(row["operations"]["refresh"]["calls"], len(row["events"]))
        self.assertFalse(rows[-1]["valid"])
        self.assertIn("error", rows[-1])
        self.assertIn(" 0/1 -", matched.summary(rows))


if __name__ == "__main__":
    unittest.main()
