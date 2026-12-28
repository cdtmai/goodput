# Initial check · 27 December 2026

We saw intermittent errors in concurrent workspace creation before integration. The follow-up also passed without intervention, so we cannot claim a fix or a fixed breaking point.

## First sweep

Git 2.56.1, Python 3.12.16, Linux x86_64, one local environment. Tiny synthetic fixtures, one edit per worker. Each entry counts aborted runs across three workloads and three seeds. The earlier exploratory run that prompted error logging is excluded.

| Requested writers | Clone errors | Concurrent worktree errors |
| ---: | ---: | ---: |
| 10 | 0/9 | 0/9 |
| 50 | 0/9 | 2/9 |
| 100 | 0/9 | 3/9 |

Four failures mentioned a worktree commondir and one mentioned a missing locked path. Three of the five occurred with independent files. These were command errors during setup. None demonstrates a lost acknowledged write. Expected test rejections in linked workloads are separate.

[Raw first sweep](../../results/bursts.jsonl) · [Descriptive plots](../../results/bursts.png)

A missing series point indicates an ineligible cell. Crosses also include cells with an ineligible comparator, where no frontier is awarded. The two tools use different local data paths. Do not generalise to remote hosts or other Git versions.

## Follow-up

We ran 18 fresh bursts on independent files, three seeds at 50 and 100 workers with three setups. All passed, including all six ordinary concurrent worktree bursts. With only workspace creation serialised, edits and commits still ran concurrently. At 100 writers median verified tasks per second were 82.60 for concurrent worktrees, 59.67 for serial setup and 39.40 for full clones. Timings include setup and a fixed-order integration queue. This tiny sample does not establish superiority.

[Raw control](../../results/control.jsonl)

```sh
for seed in 1 2 3; do
  python3 bench.py --workers 50 100 --workloads independent --seed "$seed" --serial-control
done > repeat.jsonl
python3 report.py repeat.jsonl
```

The first sweep preceded the addition of the optional setup semaphore. The default now permits N admissions for N workers. Do not pool the two sweeps. Repeat with interleaved order, another filesystem and a second Git version. Isolate workspace creation from writes before attributing the errors to Git itself. No live agents, alternative VCS, long-running queue or remote service were tested.
