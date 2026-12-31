"""Matched engine runs: the same queue_run cells on each engine, every outcome kept.

    python3 matched.py run OUT.jsonl [--against NAME] [--base NAME] [--kind hot]
    python3 matched.py summary OUT.jsonl

run needs a clean Git clone, so that the recorded commit is the code that ran.

Each file compares a base with one other backend: Git with jj unless --base or --against
names others. Two backends other than Git as the base must share a venue class. Git as the
base may be recorded against any backend, as earlier batches were, but summary refuses to
compare venue classes, leaving only --engine for one backend's own runs. A cell a
backend cannot run is recorded as unsupported and its pair is left out of both medians.
Backends with weaker guarantees are named in the summary.

Edits are independent unless --kind hot, which skews them towards a few files so that
concurrent changes conflict. A file holds one kind.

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
import vcs
from adapters import jj

MODES, WORKERS = ("pooled", "cold"), (10, 20)
KINDS = ("independent", "hot")
POLICIES, SEEDS = ("serial_queue", "batched_queue"), (1, 2, 3, 4)
OPERATIONS = ("init_repo", "snapshot", "create_workspace", "refresh", "commit", "assemble",
              "tree", "publish", "audit")
# What each backend does inside the timed operations, shown with every summary. Keep it true
# to the adapters: throughput is that of this workflow, not of the version-control system.
MAPPING = {
    "git": ("setup and reset: git worktree add; git reset --hard, which keeps untracked files",
            "integrate and verify: cherry-pick; git status and the commit's tree",
            "publish: compare-and-swap of refs/heads/main"),
    "jj": ("setup and reset: jj workspace add; jj new and abandon",
           "integrate and verify: jj duplicate and restore; jj log and the Git tree",
           "publish: Git compare-and-swap of refs/heads/main, not a jj operation"),
    "sapling": ("setup and reset: sl worktree add; sl goto --clean and purge",
                "integrate and verify: sl graft and revert; sl status and the Git tree",
                "publish: Git compare-and-swap of refs/heads/main, not a Sapling operation"),
    "pijul": ("setup and reset: a new pijul clone each time",
              "integrate and verify: pijul pull; pijul state, file scan and diff",
              "publish: pijul apply under a file lock, not a compare-and-swap; commit also "
              "copies the change to a store"),
    "gitbutler": ("setup and reset: but worktree new; reset removes and recreates the worktree",
                  "integrate and verify: but pick and uncommit; git status and the Git tree",
                  "publish: Git compare-and-swap of refs/goodput/main, not a GitButler branch"),
    "oak": ("setup and reset: file copy of a saved clone and a branch rename",
            "integrate and verify: oak switch and pull, one change; oak status and a hash of "
            "the files; commit also pushes to a local oak serve",
            "publish: oak merge under a lock, not a compare-and-swap, then a full clone to "
            "check the content"),
    "git-http": ("setup and reset: as git, with worktrees on local disk",
                 "integrate and verify: as git; commit does not contact the server",
                 "publish: push to git http-backend on loopback, then advance main with a lease"),
    "enroute": ("setup and reset: as git, with worktrees on local disk",
                "integrate and verify: as git; commit does not contact the server",
                "publish: push to a local enroute dev node, then advance main with a lease"),
}
SCOPE = ("setup_s is creating the workspaces. tasks/s excludes it; tasks/s_with_setup includes "
         "it. Verification is the runner's check of the checkout with the set delay. Repository "
         "creation and the base commit are outside all three. Byte counts in the rows cover the "
         "run's folder only: Oak's includes its server data and saved clones; whatever a tool "
         "keeps elsewhere, such as Sapling's and Pijul's homes, is not counted. Memory is not "
         "measured.")
# What must be identical across one file for its rows to be comparable.
ENVIRONMENT = ("source", "git_version", "jj_version", "python", "platform", "machine", "cpus")


def cells(against="jj", kind="independent", base="git"):
    """Every run in order. Neighbouring runs differ only by engine."""
    engines = (base, against)
    for seed, workers, mode, policy in itertools.product(SEEDS, WORKERS, MODES, POLICIES):
        for engine in engines if seed % 2 else engines[::-1]:
            yield dict(engine=engine, mode=mode, policy=policy, workers=workers, seed=seed,
                       rounds=2, delay=.05, kind=kind, retries=6, batch=4,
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
                      error=str(error) or type(error).__name__,
                      limits=vcs.limits(options["engine"]),
                      venue_class=vcs.venue_class(options["engine"]))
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


def run(path, trials=None, against="jj", kind="independent", base="git"):
    if against == base or vcs.venue_class(against) != vcs.venue_class(base) and base != "git":
        raise SystemExit(f"cannot compare {base} with {against}: name two backends of one venue class")
    host = provenance()
    with open(path, "x") as out:
        for index, options in enumerate(trials or cells(against, kind, base)):
            start = datetime.now(timezone.utc).isoformat(timespec="seconds")
            load = os.getloadavg()
            record = trial(options)
            record.update(run_index=index, against=against, base=base, **host, start_utc=start,
                          load_before=load, load_after=os.getloadavg())
            out.write(json.dumps(record) + "\n")
            out.flush()
            print(index, options["engine"], record["valid"], flush=True)


def identity(r):
    return r["workers"], r["mode"], r["policy"], r["seed"], r["engine"]


def checked(rows, expected=None):
    """The plan these rows belong to and the rows by identity.

    Refuses a row that is not in the plan, differs from its planned configuration, appears
    twice or was recorded elsewhere.
    """
    # Rows name their comparison. Only a file with no such field at all is a batch recorded
    # before they did, which was Git against jj. An empty or null value is not an omission.
    absent = object()
    named = {r.get("against", absent) for r in rows}
    if len(named) > 1:
        raise ValueError("one file compares a base with one backend; its rows name different "
                         "ones or only some name it")
    against = named.pop()
    # Rows recorded before the field existed compared with Git.
    bases = {r.get("base", "git") for r in rows}
    if len(bases) > 1:
        raise ValueError(f"one file has one base: {sorted(map(str, bases))}")
    base = bases.pop()
    if base not in MAPPING:
        raise ValueError(f"unknown base: {base!r}")
    if against is absent:
        against = "jj"
    elif against == base or against not in MAPPING:
        raise ValueError(f"unknown comparison: {against!r}")
    if expected is None:
        kinds = {r.get("kind") for r in rows}
        if len(kinds) > 1 or not kinds <= set(KINDS):
            raise ValueError(f"one file holds one known kind of edit: {sorted(map(str, kinds))}")
        expected = cells(against, kinds.pop(), base)
    expected = list(expected)
    engines = sorted({c["engine"] for c in expected}, key=lambda name: (name != base, name))
    plan = {identity(c): c for c in expected}
    found = {}
    for r in rows:
        key = identity(r)
        if key not in plan:
            raise ValueError(f"run is not in the plan: {key}")
        differs = [name for name, value in plan[key].items() if r.get(name) != value]
        if differs:
            raise ValueError(f"{key} differs from the plan in {differs}")
        if key in found:
            raise ValueError(f"the same run appears twice: {key}")
        found[key] = r
    mixed = [name for name in ENVIRONMENT if len({r.get(name) for r in rows}) > 1]
    if mixed:
        raise ValueError(f"rows were recorded under different {mixed}")
    for engine in engines:
        versions = {r["version"] for r in rows if r["engine"] == engine and r.get("version")}
        if len(versions) > 1:
            raise ValueError(f"rows were recorded with different {engine} versions: {sorted(versions)}")
    return plan, engines, found


def pair_ratios(rows, engine, expected=None):
    """Git over engine, verified tasks per second without setup, for each complete pair.

    Also returns how many pairs were planned. The rows pass the same checks as for a summary.
    """
    if not rows:
        raise ValueError("no rows to compare")
    vcs.one_venue(rows)
    plan, engines, found = checked(rows, expected)
    if engines != ["git", engine]:
        raise ValueError(f"these rows do not compare Git with {engine!r}: {engines}")
    pairs = sorted({key[:4] for key in plan})
    ratios = []
    for pair in pairs:
        git, other = found.get((*pair, "git")), found.get((*pair, engine))
        if git and other and git["valid"] and other["valid"]:
            ratios.append(git["active_tasks_s"] / other["active_tasks_s"])
    return ratios, len(pairs)


def summary(rows, expected=None):
    """Compare only complete pairs from the planned runs, within one venue class.

    Planned runs that are absent are listed.
    """
    if not rows:
        raise ValueError("no rows to summarise")
    vcs.one_venue(rows)
    plan, engines, found = checked(rows, expected)
    lines = ["workers mode policy engine pairs verified tasks/s tasks/s_with_setup setup_s"]
    left_out = []
    for cell in sorted({key[:3] for key in plan}):
        seeds = sorted({key[3] for key in plan if key[:3] == cell})
        complete = []
        for seed in seeds:
            pair = {e: found.get((*cell, seed, e)) for e in engines}
            why = [f"{e} " + ("missing" if r is None else
                              "unsupported" if r.get("unsupported") else "invalid")
                   for e, r in pair.items() if r is None or not r["valid"]]
            if why:
                left_out.append(" ".join(map(str, [*cell, f"seed={seed}:", ", ".join(why)])))
            else:
                complete.append(pair)
        for engine in engines:
            values = [f"{median(p[engine][name] for p in complete):.3f}" if complete else "-"
                      for name in ("verified", "active_tasks_s", "inclusive_tasks_s", "setup_s")]
            lines.append(" ".join(map(str, [*cell, engine, f"{len(complete)}/{len(seeds)}", *values])))
    if left_out:
        lines += ["", "Left out of the medians:", *left_out]
    limits = sorted({(r["engine"], limit) for r in rows for limit in r.get("limits") or ()})
    if limits:
        lines += ["", "Weaker guarantees, so these results are not equivalent:",
                  *(f"{engine}: {limit}" for engine, limit in limits)]
    lines += ["", "Adapter and workflow results, not the speed of the version-control systems.",
              "The mapping below is that of the summarising code; run it at the recorded source.",
              *(f"{engine} {line}" for engine in engines for line in MAPPING[engine]), SCOPE]
    return "\n".join(lines)


def alone(rows, engine, expected=None):
    """One backend's own runs from a recorded file, with nothing set beside them.

    For a backend whose venue class differs from that of the backend it was recorded with.
    """
    chosen = [r for r in rows if r.get("engine") == engine]
    if not chosen:
        raise ValueError(f"no rows for {engine!r}")
    vcs.one_venue(chosen)
    # The file's comparison still names the plan, so the chosen rows are checked against it.
    plan, _, found = checked(chosen, expected)
    lines = ["workers mode policy planned valid invalid unsupported missing "
             "verified tasks/s tasks/s_with_setup setup_s"]
    for cell in sorted({key[:3] for key in plan if key[4] == engine}):
        keys = [key for key in plan if key[:3] == cell and key[4] == engine]
        runs = [found[key] for key in keys if key in found]
        valid = [r for r in runs if r["valid"]]
        unsupported = sum(bool(r.get("unsupported")) for r in runs if not r["valid"])
        values = [f"{median(r[name] for r in valid):.3f}" if valid else "-"
                  for name in ("verified", "active_tasks_s", "inclusive_tasks_s", "setup_s")]
        lines.append(" ".join(map(str, [
            *cell, len(keys), len(valid), len(runs) - len(valid) - unsupported, unsupported,
            len(keys) - len(runs), *values])))
    limits = sorted({limit for r in chosen for limit in r.get("limits") or ()})
    if limits:
        lines += ["", "Weaker guarantees:", *(f"{engine}: {limit}" for limit in limits)]
    lines += ["", f"Single-backend observations of {engine}: medians over its own valid runs, not "
              "paired medians and not evidence of relative performance.",
              "The mapping below is that of the summarising code and may differ from the adapter "
              "that was recorded.",
              *(f"{engine} {line}" for line in MAPPING[engine]), SCOPE]
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("run", "summary"))
    p.add_argument("path")
    p.add_argument("--against", choices=sorted(vcs.BACKENDS), default="jj",
                   help="backend that run pairs with the base")
    p.add_argument("--base", choices=sorted(vcs.BACKENDS), default="git",
                   help="backend to compare with; see the venue class rule above")
    p.add_argument("--kind", choices=KINDS, default="independent", help="edits that run makes")
    p.add_argument("--engine", choices=sorted(vcs.BACKENDS),
                   help="summary reports only this backend's rows, without a comparison")
    a = p.parse_args()
    if a.command == "run":
        run(a.path, against=a.against, kind=a.kind, base=a.base)
    else:
        with open(a.path) as f:
            rows = [json.loads(line) for line in f]
        print(alone(rows, a.engine) if a.engine else summary(rows))


if __name__ == "__main__":
    main()
