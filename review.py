"""Rebuild the three 1014 result tables after checking the underlying runs."""
from collections import defaultdict
from pathlib import Path
from statistics import median
from audit import audit


def rows(suite):
    return audit(Path(__file__).parent/"results"/f"{suite}-1014.jsonl",suite)


if __name__=="__main__":
    print("rate workers policy verified tasks/s pool99_ms queue99_ms land99_s checks/landing")
    for r in rows("pools"):
        print(r["rate"],r["workers"],r["policy"],r["verified"],
              *(round(r[k],2) if r[k] is not None else "-" for k in
                ("active_tasks_s","pool_p99_ms","queue_p99_ms","land_p99_s","checks_per_landing")))
    groups=defaultdict(list)
    for r in rows("strategies"):
        key=tuple(r[k] for k in ("conflict_mode","batch","greedy","disjoint","smoke_ms"))
        groups[key].append((r["active_tasks_s"],len(r["checks"]),r["semantic_splits"],
                            sum(e["status"]=="smoke_reject" for e in r["events"])))
    print("mode cap greedy disjoint smoke_ms tasks/s checks splits smoke_rejects checks_by_seed rates_by_seed")
    for key,vals in groups.items():
        print(*key,*(round(median(col),2) for col in zip(*vals)),[v[1] for v in vals],
              [round(v[0],2) for v in vals])
    for r in rows("fanout"):
        print(r["kind"],r["verified"])
