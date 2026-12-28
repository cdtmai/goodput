# B1 · Verifier capacity on macOS · dcfd

**Task and question.** With the worker count fixed, do more verification slots change what lands? ([B1](../teams/B.md#b1-vary-verification-capacity))

**Observation: inconclusive.** These runs do not show whether verifier slots change what lands. There are only 3 or 4 runs per cell, two matched cells are missing, and host load varied widely. Within-seed differences from four slots mostly change sign from seed to seed. Waiting for a slot was small (p99 about 0.1 s or less) beside the time to land (p50 about 16 to 28 s).

Cells with 10 workers had median 110 to 122 verified tasks of 200, and cells with 20 workers 70 to 84. This describes these runs. Worker count was not varied in isolation from block order and load, and we make no causal claim.

Checks here add no delay and are very cheap. A slow test suite could behave differently.

## Design

`optimistic_rebase`, pooled worktrees, 200 offered tasks, 10 or 20 workers, 1, 4, 10 or 20 slots, offered rate 120 or 250 per second, seeds 1 to 4, no added delay, 6 retries, 5 ms backoff. 64 runs, one at a time. Slots ascend on odd seeds and descend on even seeds. The order of (rate, workers) blocks is shuffled, the same way within each seed pair.

## Results

Medians over the valid runs of each cell. Percentiles are computed within a run first.

| rate/s | workers | slots | runs | verified of 200 (range) | stale | checks per landing | tasks/s active | tasks/s with setup | setup s | admission p99 s | verifier wait p50 ms | p99 ms | land p50 s | p99 s | n | decision p50 s | p99 s | n | load before |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 120 | 10 | 1 | 4 | 122 (116-132) | 758 | 7.39 | 3.15 | 3.02 | 1.86 | 33.67 | 7 | 52 | 17.19 | 35.21 | 122 | 0.21 | 0.59 | 876 | 11.5 |
| 120 | 10 | 4 | 4 | 112 (106-119) | 776 | 7.96 | 2.18 | 1.96 | 2.89 | 44.21 | 0 | 43 | 21.55 | 49.45 | 112 | 0.30 | 0.79 | 888 | 12.5 |
| 120 | 10 | 10 | 3 | 117 (107-123) | 726 | 7.21 | 2.84 | 2.05 | 16.57 | 38.56 | 0 | 0 | 20.30 | 40.87 | 117 | 0.20 | 0.50 | 843 | 12.1 |
| 120 | 10 | 20 | 4 | 112 (110-116) | 728 | 7.47 | 2.44 | 2.09 | 10.61 | 41.21 | 0 | 0 | 21.74 | 43.57 | 112 | 0.24 | 0.53 | 840 | 11.0 |
| 120 | 20 | 1 | 4 | 75 (73-95) | 1022 | 14.63 | 1.88 | 1.64 | 1.28 | 36.34 | 23 | 89 | 16.39 | 42.37 | 75 | 0.41 | 0.76 | 1096 | 10.8 |
| 120 | 20 | 4 | 4 | 78 (72-88) | 988 | 13.84 | 1.79 | 1.25 | 12.19 | 38.04 | 10 | 86 | 20.44 | 41.74 | 78 | 0.50 | 1.05 | 1068 | 11.8 |
| 120 | 20 | 10 | 4 | 84 (71-89) | 965 | 12.41 | 1.81 | 1.45 | 10.73 | 42.05 | 0 | 50 | 21.39 | 45.39 | 84 | 0.49 | 1.09 | 1051 | 12.7 |
| 120 | 20 | 20 | 4 | 82 (67-90) | 966 | 12.85 | 1.42 | 1.22 | 13.46 | 47.20 | 0 | 0 | 28.14 | 50.23 | 82 | 0.55 | 1.14 | 1050 | 10.8 |
| 250 | 10 | 1 | 4 | 117 (108-127) | 756 | 7.40 | 3.46 | 3.14 | 3.84 | 31.21 | 3 | 32 | 16.94 | 32.78 | 117 | 0.20 | 0.42 | 870 | 12.2 |
| 250 | 10 | 4 | 4 | 116 (114-123) | 774 | 7.57 | 2.89 | 2.68 | 2.60 | 34.04 | 0 | 36 | 15.85 | 36.93 | 116 | 0.23 | 0.57 | 890 | 11.7 |
| 250 | 10 | 10 | 3 | 110 (108-116) | 806 | 8.33 | 2.89 | 2.85 | 0.53 | 35.02 | 0 | 0 | 16.12 | 36.49 | 110 | 0.27 | 0.54 | 916 | 10.1 |
| 250 | 10 | 20 | 4 | 111 (106-116) | 786 | 8.05 | 2.81 | 2.59 | 0.79 | 37.12 | 0 | 0 | 19.73 | 39.00 | 111 | 0.27 | 0.44 | 894 | 12.9 |
| 250 | 20 | 1 | 4 | 70 (67-88) | 1030 | 16.02 | 1.56 | 1.53 | 1.18 | 38.18 | 22 | 113 | 21.43 | 42.61 | 70 | 0.54 | 1.01 | 1098 | 15.4 |
| 250 | 20 | 4 | 4 | 74 (67-92) | 1038 | 15.32 | 1.68 | 1.49 | 0.78 | 38.78 | 14 | 96 | 21.63 | 42.47 | 74 | 0.51 | 1.15 | 1111 | 13.2 |
| 250 | 20 | 10 | 4 | 74 (65-85) | 1020 | 14.92 | 1.76 | 1.45 | 4.59 | 38.56 | 0 | 54 | 21.26 | 41.69 | 74 | 0.48 | 0.95 | 1095 | 12.6 |
| 250 | 20 | 20 | 4 | 81 (67-92) | 1012 | 13.51 | 1.89 | 1.46 | 8.55 | 40.73 | 0 | 0 | 21.39 | 43.89 | 81 | 0.46 | 1.12 | 1096 | 13.6 |

## Paired differences

Verified tasks with 1, 10 or 20 slots, minus the run with 4 slots and the same rate, workers and seed. No significance test was run.

| rate/s | workers | slots vs 4 | seed 1 | seed 2 | seed 3 | seed 4 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 120 | 10 | 1 | +9 | +15 | +15 | +3 |
| 120 | 10 | 10 | +16 | missing | +1 | -2 |
| 120 | 10 | 20 | +9 | -7 | +7 | -7 |
| 120 | 20 | 1 | +7 | +3 | -8 | +1 |
| 120 | 20 | 10 | +1 | +11 | -12 | +14 |
| 120 | 20 | 20 | +2 | +11 | -16 | +8 |
| 250 | 10 | 1 | +0 | -7 | +4 | +2 |
| 250 | 10 | 10 | +2 | -5 | -15 | missing |
| 250 | 10 | 20 | +1 | +1 | -17 | -11 |
| 250 | 20 | 1 | -4 | -12 | +2 | +2 |
| 250 | 20 | 10 | -7 | +4 | -2 | -2 |
| 250 | 20 | 20 | +0 | +9 | +0 | +6 |

One row (120 per second, 10 workers, 1 slot) is positive for all four seeds. With 12 rows examined, that can easily happen by chance. It is something to retest, not a finding.

## Invalid runs

62 of 64 runs are valid. Runs 21 and 53 (both 10 workers, 10 slots) stopped with `unable to create temporary file: No such file or directory` while committing. They stay in the data, are excluded from the table and were not rerun.

A separate exploratory probe looked at Git's automatic maintenance. It does **not** identify the cause of the two B1 failures. It ran 4,000 commits from 10 worktrees per trial:

| Round | Order | Default settings: failed trials | `maintenance.auto=false`, `gc.auto=0`: failed trials |
| --- | --- | ---: | ---: |
| 1 | all default trials first | 3/6 | 0/6 |
| 2 | alternating | 1/8 | 0/8 |

Commit errors appeared only with maintenance on. That is an association in a small probe:

- The only archived round is round 2 ([records](probe-dcfd.jsonl)). Its one error reads `Invalid argument`, not the B1 message.
- Round 1 included the B1 message (`No such file or directory`), but it was only printed to the terminal, so it is unarchived.
- A lighter first attempt, 1,000 commits per trial and 5 trials per setting, had no failures with either setting.
- The probe does not check the exit codes of `init`, `config` or `worktree add`, and its Git trace files were not kept. No file operations were traced.

## Limits

- One shared host and heavy, varying load: the 1-minute load average before a run ranged from 3.6 to 37.6 on 12 cores. Setup time varied widely with it. Do not read small differences in rates.
- The offered rate barely matters here: 200 tasks arrive within 2 s and each run takes far longer. Treat both rates as a burst.
- With 10 workers, at most 10 checks can be in flight, so 20 slots cannot add anything.
- A seed fixes the inputs, not thread scheduling or exact arrival times.

## Evidence

[Raw records](capacity-dcfd.jsonl.xz), one line per run with order, UTC times, source commit, command, load, exit code, error output and the full replay record. Source commit `a958fb0` plus the untracked driver. macOS 27.2.1, Apple M4 Pro, 12 cores, 64 GiB, APFS, Git 2.55.0, Python 3.14.3.

```sh
out=$(mktemp -d)
python3 results/sprint-dcfd-runs.py capacity "$out"
python3 results/sprint-dcfd-summary.py capacity results/capacity-dcfd.jsonl.xz
```

The first command repeats the 64 runs and takes more than an hour on this host. The second rebuilds the table from the archived records.

**Next step.** Repeat with a check that costs real time (`--delay`), on a quiet host, and on a second machine.
