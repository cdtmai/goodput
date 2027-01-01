"""Apply a declared pass/fail rule to saved queue_run or matched.py records.

    python3 score.py RULE.json RECORDS.jsonl[.xz] [--engine NAME]

A rule names the cell it covers, one mandatory task (by its index in the fixture), a
deadline for that task in seconds from the start of workspace setup, and a budget of
seconds spent in checks. A run passes only if it is valid and meets both limits.
"""
import argparse
import json
import lzma
from collections import Counter

from vcs import venue_class


def verdict(rule, record):
    """Return (pass|fail|disqualified|unsupported, reasons) for one record of the rule's cell."""
    if not record.get("valid"):
        return ("unsupported" if record.get("unsupported") else "disqualified",
                [record.get("error", "invalid run").strip()])
    reasons = []
    landed = [record["setup_s"] + e["end_s"] for e in record["events"]
              if e["task"] == rule["mandatory_task"] and e["status"] == "ok"]
    if not landed:
        reasons.append("mandatory task did not land")
    elif min(landed) > rule["deadline_s"]:
        reasons.append("mandatory task missed the deadline")
    if record["verifier_s"] > rule["check_budget_s"]:
        reasons.append("check budget exceeded")
    return ("fail" if reasons else "pass"), reasons


def score(rule, records, engine=None):
    """Tally verdicts by engine, mode and policy for the records in the rule's cell."""
    cell = [r for r in records if all(r.get(k) == v for k, v in rule["cell"].items())
            and engine in (None, r.get("engine"))]
    if not cell:
        raise ValueError("no record is in the rule's cell")
    # Tallies side by side read as a comparison, which venue classes do not allow.
    if len({venue_class(r["engine"]) for r in cell}) > 1:
        raise ValueError("records span venue classes; choose one backend with --engine")
    tallies = {}
    for r in cell:
        key = (r["engine"], r["mode"], r["policy"])
        tallies.setdefault(key, Counter())[verdict(rule, r)[0]] += 1
    return tallies


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("rule")
    p.add_argument("records")
    p.add_argument("--engine")
    a = p.parse_args()
    with open(a.rule) as f:
        rule = json.load(f)
    with (lzma.open if a.records.endswith(".xz") else open)(a.records, "rt") as f:
        records = [json.loads(line) for line in f]
    try:
        tallies = score(rule, records, a.engine)
    except ValueError as exc:
        p.error(str(exc))
    names = ("pass", "fail", "disqualified", "unsupported")
    print("engine mode policy", *names)
    for key, counts in sorted(tallies.items()):
        print(*key, *(counts[n] for n in names))
