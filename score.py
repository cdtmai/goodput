"""Apply a declared pass/fail rule to saved queue_run or matched.py records.

    python3 score.py RULE.json RECORDS.jsonl[.xz] [--engine NAME]

A rule names the cell it covers, one mandatory task (by its index in the fixture), a
limit in seconds on setup time plus the task's event-clock end time, and a budget of
seconds spent checking candidates, which leaves out the final audit. The deadline
metric excludes the gap between setup ending and the event clock starting (including
the post-setup storage scan and runner initialization); it is not elapsed wall time
from the start of setup. A run passes only if
it is valid and meets both limits. A pass does not make a backend's guarantees equal to
Git's: the weaker ones saved in the records are printed below the tally, followed by any
the current adapter states that those records do not. A rule with smoke probes is refused,
because their time is not in the records' checking total.
"""
import argparse
import json
import lzma
from collections import Counter

from vcs import limits, one_venue

# queue_run.py's defaults for controls that change the workload or add checks. matched.py
# records leave them out. A rule covers these values unless its cell says otherwise.
DEFAULTS = {"rate": 0, "conflict_mode": "none", "conflict_rate": 0.0, "backoff_ms": 0.0,
            "greedy": False, "disjoint": False, "smoke_ms": 0.0, "probe": "published"}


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
    if record["verifier_s"] > rule["candidate_check_budget_s"]:
        reasons.append("candidate check budget exceeded")
    return ("fail" if reasons else "pass"), reasons


def select(rule, records, engine=None):
    """The records in the rule's cell."""
    wanted = {**DEFAULTS, **rule["cell"]}
    return [r for r in records if all(r.get(k, DEFAULTS.get(k)) == v for k, v in wanted.items())
            and engine in (None, r.get("engine"))]


def guarantees(records, engine):
    """Weaker guarantees saved in one backend's records, and those only the current adapter states."""
    saved = list(dict.fromkeys(x for r in records if r["engine"] == engine for x in r.get("limits", ())))
    return saved, [x for x in limits(engine) if x not in saved]


def score(rule, records, engine=None):
    """Tally verdicts by engine, mode and policy for the records in the rule's cell."""
    wanted = {**DEFAULTS, **rule["cell"]}
    if wanted["smoke_ms"]:
        raise ValueError("a rule cannot cover smoke probes: their time is not in the check total")
    cell = select(rule, records, engine)
    if not cell:
        raise ValueError("no record is in the rule's cell")
    # Tallies side by side read as a comparison, which venue classes do not allow.
    one_venue(cell)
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
        p.error(f"{exc} (--engine selects one backend)")
    names = ("pass", "fail", "disqualified", "unsupported")
    print("deadline metric: setup_s + event end_s; excludes post-setup gap, not wall time")
    print("engine mode policy", *names)
    for key, counts in sorted(tallies.items()):
        print(*key, *(counts[n] for n in names))
    for engine in sorted({key[0] for key in tallies}):
        saved, current = guarantees(select(rule, records, a.engine), engine)
        for limit in saved:
            print(f"weaker guarantee, {engine}: {limit}")
        for limit in current:
            print(f"weaker guarantee, {engine}, current adapter, not in these records: {limit}")
