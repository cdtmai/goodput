"""Drivers for B1 (verifier capacity) and B2 (worktree setup). Run from the repository root.

    python3 sprint_runs.py capacity OUTDIR
    python3 sprint_runs.py setup OUTDIR
    python3 sprint_runs.py narrow OUTDIR

Runs are sequential. Each output line is one invocation: order, UTC start and end,
source commit, command, load averages, exit code, stderr and every stdout record.

capacity: 200 offered tasks per run. For each seed the (rate, workers) blocks are
shuffled with a seed shared by each odd/even pair, so both members of a pair use the
same block order. Verifier slots ascend on odd seeds and descend on even seeds.
"""
import itertools
import json
import os
import random
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

RATES, WORKERS, SLOTS, SEEDS = (120, 250), (10, 20), (1, 4, 10, 20), (1, 2, 3, 4)


def capacity_commands():
    for seed in SEEDS:
        blocks = list(itertools.product(RATES, WORKERS))
        random.Random((seed + 1) // 2).shuffle(blocks)
        for rate, workers in blocks:
            for slots in SLOTS if seed % 2 else SLOTS[::-1]:
                yield ["queue_run.py", "--modes", "pooled", "--policies", "optimistic_rebase",
                       "--workers", str(workers), "--rounds", str(200 // workers),
                       "--verify-slots", str(slots), "--rate", str(rate), "--seed", str(seed),
                       "--delay", "0", "--retries", "6", "--backoff-ms", "5"]


def setup_commands():
    for workers, kind in itertools.product((25, 50), ("matched", "edits")):
        yield ["setup_probe.py", "--workers", str(workers), f"--{kind}", "--repeats", "30"]


def narrow_commands():
    for workers, kind in itertools.product((5, 10, 15), ("matched", "edits")):
        yield ["setup_probe.py", "--workers", str(workers), f"--{kind}", "--repeats", "30"]


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main(study, outdir):
    commands = {"capacity": capacity_commands, "setup": setup_commands,
                "narrow": narrow_commands}[study]
    source = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True,
                            check=True).stdout.strip()
    with open(Path(outdir) / f"{study}.jsonl", "x") as out:
        for index, command in enumerate(commands()):
            entry = dict(run_index=index, source=source, command=["python3", *command],
                         start_utc=now(), load_before=os.getloadavg())
            try:
                done = subprocess.run([sys.executable, "-B", *command], capture_output=True,
                                      text=True, timeout=1800)
                entry.update(exit_code=done.returncode, stderr=done.stderr, stdout=done.stdout)
            except subprocess.TimeoutExpired:
                entry.update(exit_code=None, stderr="driver timeout", stdout="")
            records = []
            for line in entry.pop("stdout").splitlines():
                try:
                    records.append(json.loads(line))
                except ValueError:
                    records.append(dict(unparsed=line))
            entry.update(end_utc=now(), load_after=os.getloadavg(), records=records)
            out.write(json.dumps(entry) + "\n")
            out.flush()
            print(index, entry["exit_code"], " ".join(command), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
