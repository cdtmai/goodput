import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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
            # No repository needed: a source archive can run the tests.
            with contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch("matched.provenance", return_value={"source": "test"}):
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

    def test_a_failed_partner_removes_the_pair_from_both_engines(self):
        def row(engine, seed, rate, valid=True):
            return dict(workers=10, mode="pooled", policy="serial_queue", engine=engine, seed=seed,
                        valid=valid, verified=20, active_tasks_s=rate, inclusive_tasks_s=rate,
                        setup_s=1)

        text = matched.summary([row("git", 1, 2), row("jj", 1, 1), row("git", 2, 100),
                                row("jj", 2, 0, valid=False), row("git", 3, 100)])
        self.assertIn("10 pooled serial_queue git 1/3 20.000 2.000", text)
        self.assertIn("10 pooled serial_queue jj 1/3 20.000 1.000", text)
        self.assertIn("seed=2: jj invalid", text)
        self.assertIn("seed=3: jj missing", text)

    def test_uncommitted_code_is_refused(self):
        with mock.patch("matched.output", return_value="?? stray.py"):
            with self.assertRaises(SystemExit):
                matched.provenance()


if __name__ == "__main__":
    unittest.main()
