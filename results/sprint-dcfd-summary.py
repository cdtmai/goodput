"""Rebuild the B1 and B2 tables from the archived records.

    python3 sprint_summary.py capacity FILE.jsonl[.xz]
    python3 sprint_summary.py setup FILE.jsonl[.xz]

capacity: one row per (rate, workers, slots). Each figure is the median over the
valid runs of that cell; verified tasks also show the range. Percentiles are
computed within a run, then the median across runs is taken. Invalid runs are
listed and left out of every figure.
"""
import json
import lzma
import math
import sys
from collections import Counter, defaultdict
from statistics import median


def load(path):
    with (lzma.open if path.endswith(".xz") else open)(path, "rt") as f:
        return [json.loads(line) for line in f]


def quantile(values, q):
    return sorted(values)[math.ceil(q * len(values)) - 1] if values else float("nan")


def capacity(entries):
    cells, invalid = defaultdict(list), []
    for entry in entries:
        argv = entry["command"]
        option = {argv[i][2:]: argv[i + 1] for i in range(len(argv) - 1) if argv[i].startswith("--")}
        key = int(option["rate"]), int(option["workers"]), int(option["verify-slots"])
        record = entry["records"][0] if len(entry["records"]) == 1 else {}
        if entry["exit_code"] != 0 or not record.get("valid"):
            invalid.append((entry["run_index"], key, record.get("error") or entry["stderr"][-200:]))
            continue
        events = record["events"]
        landed = [e["end_s"] - e["arrival_s"] for e in events if e["status"] == "ok"]
        decided = [e["end_s"] - e["submit_s"] for e in events]
        waits = [c["verifier_wait_ms"] for c in record["checks"]]
        cells[key].append(dict(
            verified=record["verified"], stale=record["stale_rejections"],
            checks=record["checks_per_landing"], active=record["active_tasks_s"],
            inclusive=record["inclusive_tasks_s"], setup=record["setup_s"],
            admit=record["pool_p99_ms"] / 1000,
            vw50=quantile(waits, .5), vw99=quantile(waits, .99),
            land50=quantile(landed, .5), land99=quantile(landed, .99), landed_n=len(landed),
            dec50=quantile(decided, .5), dec99=quantile(decided, .99), decided_n=len(decided),
            load=entry["load_before"][0]))
    columns = [("verified", "{:.0f}"), ("stale", "{:.0f}"), ("checks", "{:.2f}"),
               ("active", "{:.2f}"), ("inclusive", "{:.2f}"), ("setup", "{:.2f}"),
               ("admit", "{:.2f}"), ("vw50", "{:.0f}"), ("vw99", "{:.0f}"),
               ("land50", "{:.2f}"), ("land99", "{:.2f}"), ("landed_n", "{:.0f}"),
               ("dec50", "{:.2f}"), ("dec99", "{:.2f}"), ("decided_n", "{:.0f}"), ("load", "{:.1f}")]
    names = ("rate/s|workers|slots|runs|verified of 200 (range)|stale|checks per landing|tasks/s active|"
             "tasks/s with setup|setup s|admission p99 s|verifier wait p50 ms|p99 ms|land p50 s|p99 s|n|"
             "decision p50 s|p99 s|n|load before").split("|")
    print("| " + " | ".join(names) + " |")
    print("|" + " ---: |" * len(names))
    for key in sorted(cells):
        runs = cells[key]
        values = [fmt.format(median(r[name] for r in runs)) for name, fmt in columns]
        counts = [r["verified"] for r in runs]
        values[0] += f" ({min(counts)}-{max(counts)})"
        print("| " + " | ".join([*map(str, key), str(len(runs)), *values]) + " |")
    paired(entries)
    print(f"\nRuns: {len(entries)}. Invalid: {len(invalid)}.")
    for row in invalid:
        print("invalid", row)


def paired(entries):
    """Verified tasks at each slot count minus the four-slot run with the same rate, workers and seed."""
    verified = {}
    for entry in entries:
        argv = entry["command"]
        # A timeout or unreadable output leaves no record; capacity() lists it as invalid.
        record = entry["records"][0] if len(entry["records"]) == 1 else {}
        if entry["exit_code"] == 0 and record.get("valid"):
            key = tuple(int(argv[argv.index(f"--{n}") + 1]) for n in ("rate", "workers", "verify-slots", "seed"))
            verified[key] = record["verified"]
    print("\n| rate/s | workers | slots vs 4 | seed 1 | seed 2 | seed 3 | seed 4 |")
    print("|" + " ---: |" * 7)
    for rate, workers, slots in sorted({k[:3] for k in verified if k[2] != 4}):
        cells = []
        for seed in (1, 2, 3, 4):
            a, b = verified.get((rate, workers, slots, seed)), verified.get((rate, workers, 4, seed))
            cells.append("missing" if a is None or b is None else f"{a - b:+d}")
        print(f"| {rate} | {workers} | {slots} | " + " | ".join(cells) + " |")


def setup(entries):
    print("| workers | trial type | mode | failed trials | error messages | stages |")
    print("| ---: | --- | --- | ---: | ---: | --- |")
    for entry in entries:
        kind = "immediate edit" if "--edits" in entry["command"] else "setup only"
        workers = entry["command"][entry["command"].index("--workers") + 1]
        for mode in ("serial", "burst"):
            trials = [r for r in entry["records"] if r.get("mode") == mode]
            errors = [e for t in trials for e in t["errors"]]
            stages = ", ".join(f"{k} {v}" for k, v in Counter(e["stage"] for e in errors).items()) or "-"
            failed = sum(bool(t["errors"]) for t in trials)
            print(f"| {workers} | {kind} | {mode} | {failed}/{len(trials)} | {len(errors)} | {stages} |")
        if entry["exit_code"] != 0:
            print("invocation failed:", entry["exit_code"], entry["stderr"][-200:])


if __name__ == "__main__":
    {"capacity": capacity, "setup": setup}[sys.argv[1]](load(sys.argv[2]))
