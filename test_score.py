"""Check the pass/fail rule on hand-written records."""
import unittest

from score import score, verdict

RULE = {"cell": {"kind": "hot"}, "mandatory_task": 0, "deadline_s": 5.0, "check_budget_s": 3.0}


def record(end_s=4.0, status="ok", verifier_s=1.0, engine="git", **extra):
    return dict(valid=True, kind="hot", engine=engine, mode="pooled", policy="serial_queue",
                setup_s=1.0, verifier_s=verifier_s,
                events=[dict(task=0, status=status, end_s=end_s)], **extra)


class Rule(unittest.TestCase):
    def test_limits_are_inclusive_and_count_setup(self):
        self.assertEqual(verdict(RULE, record(verifier_s=3.0))[0], "pass")
        self.assertEqual(verdict(RULE, record(end_s=4.5)), ("fail", ["mandatory task missed the deadline"]))

    def test_a_fast_run_without_the_mandatory_task_fails(self):
        self.assertEqual(verdict(RULE, record(status="text_conflict", verifier_s=3.5)),
                         ("fail", ["mandatory task did not land", "check budget exceeded"]))

    def test_invalid_and_unsupported_runs_are_never_passes(self):
        self.assertEqual(verdict(RULE, dict(valid=False, error="lost write"))[0], "disqualified")
        self.assertEqual(verdict(RULE, dict(valid=False, unsupported=True))[0], "unsupported")

    def test_venue_classes_are_not_tallied_together(self):
        records = [record(), record(engine="oak")]
        with self.assertRaisesRegex(ValueError, "venue classes"):
            score(RULE, records)
        self.assertEqual(score(RULE, records, "oak")[("oak", "pooled", "serial_queue")]["pass"], 1)


if __name__ == "__main__":
    unittest.main()
