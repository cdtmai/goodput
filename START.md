# Your first hour with Goodput

**You do not need to watch a recording or catch up on every experiment.** If you only have a few minutes, read the example below and pick one [open task](SPRINT.md). If you have an incident to share, go directly to the [short form](INCIDENT.md).

## Why we started

At the [20 December kickoff](meetings/2026-12-20.md), people described coding agents leaving behind branches, workspaces and changes waiting for review. On [27 December](meetings/2026-12-27.md) we discussed two ways to investigate. One starts at the moment a tool fails under load. The other follows a request until it becomes working software. Goodput does both.

A new version-control system, a change to the way we queue work and a better way to manage workspaces are competing explanations. The lab has selected no product. The initial experiments give contributors a common point of comparison.

## Follow one request

Imagine 40 requested changes. Twelve pairs are incompatible. With no repairs, at most 28 can coexist. If those 28 pass on the final branch in four seconds, the run delivers **7 verified requirements per second**. The other 12 remain visible. This is a worked example with an illustrative time.

| Stage | What happens | A question to ask |
| --- | --- | --- |
| Arrival | A task enters the system. | How long until a worker picks it up? |
| Workspace | A worker uses a private checkout. Git worktrees share repository data while keeping files separate. | Did creation fail or did a task wait for a free slot? |
| Proposal | The worker edits a particular revision, its base. | Did another change land since the worker started? |
| Integration | A queue applies edits to the shared state. FIFO means first in, first out. A batch checks several edits together. | Did Git reject overlapping text, or did the merged code fail a test? |
| Publication | A checked revision can advance `main` only if the expected parent is still current. | Was a valid check wasted because its parent became stale? |
| Audit | The runner checks the final branch and credited requirements again. | Did every credited requirement survive? |

A **text conflict** stops assembly before the full test. A **semantic conflict** passes assembly but breaks behaviour. A **stale** result means the shared branch advanced. Each calls for a different investigation.

## Get a working copy

- **Already on GitHub?** Use the repository's **Code** menu to clone it. For a contribution without write access, fork first and clone your fork.
- **Lab ZIP?** Extract it and open a terminal inside `goodput/`. For Git history, use the bundle instructions in the ZIP's `START-HERE.md` instead. A bundle clone initially points to a local file. See [how to contribute](CONTRIBUTING.md) before pushing.
- **No local setup?** You can still review a [claim and its limits](results/README.md) or [share an incident](INCIDENT.md).

Run commands from the directory containing `queue_run.py`. Use a Linux or macOS shell. The reference host used Python 3.12.16 and Git 2.56.1. The core examples use the standard library. The packing tests also need Git's `merge-tree --write-tree` and `--merge-base` options.

```sh
python3 --version
git --version
python3 review.py
```

The last command reads archived results and checks their consistency. It should end with `producer_first 1` and `readers_first 5`. There is no new timing measurement here. One migration conflicts with five callers. Order changes how many survive. If the migration is mandatory, accepting only the five callers misses the goal.

## Run a local check

Try the [two-edit example](README.md#try-it-locally), then run the suite. It uses temporary repositories. No remote credentials are needed.

```sh
python3 -m unittest -v
```

This release has 23 tests. Look for `OK`. If you add a test, the count should change. Next, try a small batch with four workers and eight independent requests.

```sh
python3 queue_run.py --modes pooled --workers 4 --rounds 2 --policies batched_queue --batch 4 --delay .05 > first-run.jsonl
python3 - <<'PY'
import json
from pathlib import Path
row = json.loads(Path("first-run.jsonl").read_text())
if not row["valid"]:
    raise SystemExit(row.get("error", "invalid run"))
print(row["verified"], "of 8 landed in", len(row["checks"]), "checks")
print("Verified per second", round(row["active_tasks_s"], 2))
PY
```

Expect eight landings. Check counts and timings vary because the queue takes whatever is ready, up to four changes at a time. The 50 ms delay models an expensive check. Setup is excluded from `active_tasks_s` and included in `inclusive_tasks_s`. Keep the distinction when sharing results.

## If something breaks

| Symptom | What to do |
| --- | --- |
| Python cannot import a local module | Check the working directory and Python version. The repository does not need a package install. |
| Git rejects a merge-tree option | Record `git --version` and the failing command. Use a Git build supporting both options for the packing tests. You can still inspect archived results. |
| A results file is missing | Use a complete clone or extract the full ZIP. The audit depends on tracked files under `results/`. |
| The command exits successfully but reports `valid: false` | Preserve the error row. Some CLI failures are recorded as data. Exclude invalid cells from rankings. |
| A cold worktree run fails | Save the stage and error, redact local paths and open a B2 report. A setup failure may be the observation. |
| A larger run strains your machine | Stop, record the requested load and host limit, and return to the small example. Report untested sizes as unknown. |

## Leave one useful thing behind

Pick one [task ID](SPRINT.md). Send a result, a precise problem or a correction. For example, “B1 · I reproduced the small run on macOS. I can test ten workers on Wednesday. Can someone repeat it on Linux?” If the guide lost you, quote the step and what you expected. That is a useful contribution too.
