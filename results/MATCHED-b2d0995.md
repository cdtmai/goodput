# C6: Git and Jujutsu adapters on matched cells (b2d0995, macOS)

**In this adapter and on this busy host, the Git backend delivered verified tasks faster than the jj backend in all 31 complete pairs. One of 32 planned pairs is excluded because its Git run failed during setup.**

| Git ÷ jj, verified tasks per second | Range over pairs | Median |
| --- | --- | ---: |
| Excluding workspace setup (`active_tasks_s`) | 1.7 to 7.6 | 4.1 |
| Including workspace setup (`inclusive_tasks_s`) | 1.8 to 7.0 | 4.3 |

This compares two adapters on tiny repositories with independent edits. It is not a ranking of Git and Jujutsu as tools.

## What ran

`python3 matched.py run` at commit `b2d09958c4fabe5ea9ea59249485e1f6c9ec3170`, 28 December 2026, from a clean clone. 64 runs: 10 and 20 workers, pooled and cold, serial and batched queue, four seeds, two rounds of independent edits, 0.05 s check delay, 4 verifier slots. Git 2.55.0, jj 0.48.0, Python 3.14.3, macOS 27.2.1 arm64, 12 CPUs.

A summary checks rows against its version's plan, so run it from the recorded commit. The archives were committed after that commit: unpack one outside both checkouts and give the old summarizer its path. From the root of a checkout that has the archives:

```sh
git worktree add --detach ../goodput-b2d0995 b2d09958c4fabe5ea9ea59249485e1f6c9ec3170
xz -dc results/matched-b2d0995.jsonl.xz > ../matched-b2d0995.jsonl
(cd ../goodput-b2d0995 && python3 -B matched.py summary ../matched-b2d0995.jsonl)
git worktree remove ../goodput-b2d0995
```

## Results

- 63 runs were valid. One Git run (10 workers, cold, serial, seed 1) failed in `git worktree add`, the failure recorded in [B2](SETUP-dcfd.md). Its pair is left out of both engines' medians, which also hides a Git failure from those medians.
- Every valid run landed every offered task (20 or 40).
- Median ratio per cell, excluding setup, ranged from 2.7 to 5.4.

Mean time per backend call over the complete pairs, in milliseconds. These are elapsed times of adapter calls, including the timing wrapper's unmeasured overhead. Concurrent calls each count in full. They are not process counts or CPU time.

| Operation | Git | jj |
| --- | ---: | ---: |
| create_workspace | 71 | 683 |
| refresh | 58 | 568 |
| commit | 74 | 612 |
| assemble | 62 | 523 |
| tree | 25 | 71 |
| publish | 48 | 54 |

## Limits

- **The host was busy** with unrelated builds and tests: the 1-minute load before a run ranged from 8 to 35 (median 17). Paired runs were back to back, but absolute times are not reusable.
- The jj adapter is a hybrid: jj workspaces and commits, with publication by `git update-ref`. It runs one or more `jj` processes per operation; `refresh` and `assemble` run several. A different adapter could be faster.
- Independent edits only, so there were no conflicts to compare. Tiny generated repositories, scripted workers, no remote, no RAM measurement.
- One host, one session. Nobody has reproduced it.
