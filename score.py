"""Compare one matched pair of run summaries. See SCORING.md."""
import json
import math
import sys

PROFILES = {"delivery": (55, 15, 10, 10, 10), "limited_hardware": (35, 10, 10, 20, 25)}


def metrics(row):
    keys = ("verified", "seconds", "p95_seconds", "attempts", "cpu_seconds", "peak_mib")
    for key in keys:
        value = row[key]
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(key + " must be positive and finite")
    n = row["verified"]
    if type(n) is not int or type(row["attempts"]) is not int or row["attempts"] < n:
        raise ValueError("Invalid task or attempt counts")
    return (3600 * n / row["seconds"], row["p95_seconds"],
            row["attempts"] / n, row["cpu_seconds"] / n, row["peak_mib"])


def compare(pair):
    base, test = pair["reference"], pair["candidate"]
    if not base["cell"] or base["cell"] != test["cell"]:
        raise ValueError("Unmatched comparison cells")
    for label, row in (("reference", base), ("candidate", test)):
        if row["eligible"] is not True or row["verified"] == 0:
            return {"unranked": label, "reason": row.get("reason") or "failed gate or no output"}
    ref, new = metrics(base), metrics(test)
    ratios = [new[0] / ref[0]] + [a / b for a, b in zip(ref[1:], new[1:])]
    adjusted = [1 if 0.95 <= r <= 1.05 else r for r in ratios]
    scores = {key: round(100 * math.prod(r ** (w / 100) for r, w in zip(adjusted, weights)), 2)
              for key, weights in PROFILES.items()}
    return {"tasks_per_hour": [ref[0], new[0]], "ratios_in_table_order": ratios, "scores": scores}


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as stream:
        print(json.dumps(compare(json.load(stream)), indent=2))
