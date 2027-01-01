"""Check the pass/fail rule on hand-written records."""
import unittest

from score import guarantees, score, verdict

RULE = {"cell": {"kind": "hot"}, "mandatory_task": 0, "deadline_s": 5.0, "candidate_check_budget_s": 3.0}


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
                         ("fail", ["mandatory task did not land", "candidate check budget exceeded"]))

    def test_invalid_and_unsupported_runs_are_never_passes(self):
        self.assertEqual(verdict(RULE, dict(valid=False, error="lost write"))[0], "disqualified")
        self.assertEqual(verdict(RULE, dict(valid=False, unsupported=True))[0], "unsupported")

    def test_other_workloads_and_extra_checks_are_outside_the_cell(self):
        for extra in (dict(smoke_ms=2.0), dict(rate=10), dict(conflict_mode="semantic"), dict(greedy=True)):
            with self.assertRaisesRegex(ValueError, "no record"):
                score(RULE, [record(**extra)])

    def test_a_rule_cannot_bring_smoke_probes_in(self):
        rule = {**RULE, "cell": {"kind": "hot", "smoke_ms": 2.0}}
        with self.assertRaisesRegex(ValueError, "smoke probes"):
            score(rule, [record(smoke_ms=2.0)])

    def test_saved_limits_survive_a_change_to_the_adapter(self):
        saved, current = guarantees([record(limits=["old gap"]), record(limits=["old gap"])], "git")
        self.assertEqual((saved, current), (["old gap"], []))

    def test_unknown_or_misstated_venues_are_refused(self):
        for bad in (record(engine="nonesuch"), record(venue_class="local_forge")):
            with self.assertRaisesRegex(ValueError, "unknown venue class"):
                score(RULE, [bad])

    def test_venue_classes_are_not_tallied_together(self):
        records = [record(), record(engine="oak")]
        with self.assertRaisesRegex(ValueError, "different venue classes"):
            score(RULE, records)
        self.assertEqual(score(RULE, records, "oak")[("oak", "pooled", "serial_queue")]["pass"], 1)


if __name__ == "__main__":
    unittest.main()
