"""Matched engine runs: the same queue_run cells on each engine, every outcome kept.

    python3 matched.py run OUT.jsonl
    python3 matched.py summary OUT.jsonl

run needs a clean Git clone, so that the recorded commit is the code that ran.

Runs are sequential and the engine order is reversed on every other seed. jj results are a
hybrid, jj workspaces with Git publication (ADAPTER.md), and compare this adapter rather
than jj itself. Each record also holds calls and time for each backend operation; time is
summed over concurrent workers, so it can exceed the run's wall time. Calls are backend
operations, not processes, and the timings include the wrappers' own unmeasured overhead.
"""
import argparse
import itertools
import json
import os
import platform
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from time import perf_counter as clock

import queue_run
from adapters import jj

ENGINES, MODES, WORKERS = ("git", "jj"), ("pooled", "cold"), (10, 20)
POLICIES, SEEDS = ("serial_queue", "batched_queue"), (1, 2, 3, 4)
OPERATIONS = ("init_repo", "snapshot", "create_workspace", "refresh", "commit", "assemble",
              "tree", "publish", "audit")


def cells():
    """Every run in order. Neighbouring runs differ only by engine."""
    for seed, workers, mode, policy in itertools.product(SEEDS, WORKERS, MODES, POLICIES):
        for engine in ENGINES if seed % 2 else ENGINES[::-1]:
            yield dict(engine=engine, mode=mode, policy=policy, workers=workers, seed=seed,
                       rounds=2, delay=.05, kind="independent", retries=6, batch=4,
                       verify_slots=4)


def timed(v, totals):
    """Time the runner's calls. A call made inside another operation is not counted twice."""
    lock, inside = threading.Lock(), threading.local()

    def wrap(name, call):
        def measured(*args):
            if getattr(inside, "busy", False):
                return call(*args)
            inside.busy, start = True, clock()
            try:
                return call(*args)
            finally:
                spent, inside.busy = clock() - start, False
                with lock:
                    total = totals.setdefault(name, dict(calls=0, seconds=0.))
                    total["calls"] += 1
                    total["seconds"] += spent
        return measured

    for name in OPERATIONS:
        setattr(v, name, wrap(name, getattr(v, name)))
    return v


def trial(options):
    totals, make = {}, queue_run.backend
    queue_run.backend = lambda *args: timed(make(*args), totals)
    try:
        record = queue_run.replay(**options)
    except Exception as error:
        record = dict(valid=False, unsupported=isinstance(error, NotImplementedError),
                      error=str(error) or type(error).__name__)
    finally:
        queue_run.backend = make
    return dict(options, operations=totals, **record)


def output(*command):
    return subprocess.run(command, cwd=Path(__file__).parent, capture_output=True, text=True,
                          check=True).stdout.strip()


def provenance():
    """What ran and where. Refuse code that no commit holds."""
    changed = output("git", "status", "--porcelain", "--untracked-files=all")
    if changed:
        raise SystemExit(f"commit or remove these before recording runs:\n{changed}")
    exe = jj.executable()
    return dict(source=output("git", "rev-parse", "HEAD"),
                git_version=output("git", "--version"),
                jj_version=output(exe, "--version") if exe else None,
                python=platform.python_version(), platform=platform.platform(),
                machine=platform.machine(), cpus=os.cpu_count())


def run(path, trials=None):
    host = provenance()
    with open(path, "x") as out:
        for index, options in enumerate(trials or cells()):
            start = datetime.now(timezone.utc).isoformat(timespec="seconds")
            load = os.getloadavg()
            record = trial(options)
            record.update(run_index=index, **host, start_utc=start,
                          load_before=load, load_after=os.getloadavg())
            out.write(json.dumps(record) + "\n")
            out.flush()
            print(index, options["engine"], record["valid"], flush=True)


def summary(rows):
    """Compare only complete pairs, so both engines are summarised over the same seeds."""
    cells_ = {}
    for r in rows:
        pair = cells_.setdefault((r["workers"], r["mode"], r["policy"]), {}).setdefault(r["seed"], {})
        if r["engine"] in pair:
            raise ValueError("the same run appears twice")
        pair[r["engine"]] = r
    lines = ["workers mode policy engine pairs verified tasks/s tasks/s_with_setup setup_s"]
    left_out = []
    for key, seeds in sorted(cells_.items()):
        complete = []
        for seed, pair in sorted(seeds.items()):
            why = [f"{e} missing" if e not in pair else f"{e} {'unsupported' if pair[e].get('unsupported') else 'invalid'}"
                   for e in ENGINES if e not in pair or not pair[e]["valid"]]
            if why:
                left_out.append(" ".join(map(str, [*key, f"seed={seed}:", ", ".join(why)])))
            else:
                complete.append(pair)
        for engine in ENGINES:
            values = [f"{median(p[engine][name] for p in complete):.3f}" if complete else "-"
                      for name in ("verified", "active_tasks_s", "inclusive_tasks_s", "setup_s")]
            lines.append(" ".join(map(str, [*key, engine, f"{len(complete)}/{len(seeds)}", *values])))
    if left_out:
        lines += ["", "Left out of the medians:", *left_out]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("run", "summary"))
    p.add_argument("path")
    a = p.parse_args()
    if a.command == "run":
        run(a.path)
    else:
        with open(a.path) as f:
            print(summary([json.loads(line) for line in f]))


if __name__ == "__main__":
    main()
