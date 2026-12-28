import contextlib
import io
import json
import runpy
import unittest
from pathlib import Path

import goodput

CASE = Path(__file__).parent / "cases" / "001-timeout-unit-mismatch" / "run.py"


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = goodput.main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CommandLine(unittest.TestCase):
    def test_bench_reports_every_dimension(self):
        code, out, _ = run("bench", "--agents", "2", "--rounds", "1")
        self.assertEqual(code, 0)
        for name in ("Goodput", "Throughput", "Latency to decision", "Contention",
                     "Correctness", "Workspace cost"):
            self.assertIn(name, out)

    def test_json_keeps_the_record_behind_the_summary(self):
        code, out, _ = run("bench", "--agents", "2", "--rounds", "1", "--json")
        self.assertEqual(code, 0)
        summary = json.loads(out)
        record = summary["replay"]
        for key in ("events", "checks", "assemblies", "active_s", "setup_s", "setup_delta_bytes"):
            self.assertIn(key, record)
        self.assertEqual(summary["throughput_attempts_per_s"], len(record["events"]) / record["active_s"])
        self.assertEqual(summary["goodput_tasks_per_s"], record["verified"] / record["active_s"])

    def test_doctor_reports_what_each_git_version_can_run(self):
        for output, expected in (("git version 2.55.0", "runnable backend"),
                                 ("git version 2.40.0", "runnable backend"),
                                 ("git version 2.39.5 (Apple Git-154)", "serial queue only"),
                                 ("git version 2.27.0", "too old"),
                                 ("unexpected", "not recognised")):
            with self.subTest(output=output):
                self.assertIn(expected, goodput.git_status(output))

    def test_unsupported_cells_are_not_measured(self):
        for argv in (["--engine", "jj"], ["--repo-size", "large"], ["--agents", "1000"]):
            with self.subTest(argv=argv):
                code, out, err = run("bench", *argv)
                self.assertEqual((code, out), (2, ""))
                self.assertIn("not measured", err)

    def test_demo_lands_one_of_the_linked_edits(self):
        code, out, _ = run("demo")
        self.assertEqual(code, 0)
        self.assertIn("linked        1 of 2", out)


class Case001(unittest.TestCase):
    def test_edits_pass_alone_and_fail_together(self):
        self.assertEqual(runpy.run_path(str(CASE))["states"](),
                         {"base": True, "A only": True, "B only": True,
                          "A then B": False, "B then A": False})


if __name__ == "__main__":
    unittest.main()
