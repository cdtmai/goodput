# B2 · Where worktree setup fails on macOS · dcfd

**Task and question.** At what worker count does concurrent `git worktree add` fail, with and without an immediate edit? ([B2](../teams/B.md#b2-isolate-the-setup-failure); follows [the first macOS run](SETUP-02fe.md))

**Observation.** One-at-a-time creation never failed. Concurrent creation failed at every worker count tested, including 5, though not in every series. Failures became much more frequent at 25 and 50 workers. Every error was in the create stage and named `.git/worktrees/wN/commondir`.

Each series has 30 paired trials. Workers 5 to 15:

| workers | trial type | mode | failed trials | error messages | stages |
| ---: | --- | --- | ---: | ---: | --- |
| 5 | setup only | serial | 0/30 | 0 | - |
| 5 | setup only | burst | 0/30 | 0 | - |
| 5 | immediate edit | serial | 0/30 | 0 | - |
| 5 | immediate edit | burst | 1/30 | 1 | create 1 |
| 10 | setup only | serial | 0/30 | 0 | - |
| 10 | setup only | burst | 1/30 | 1 | create 1 |
| 10 | immediate edit | serial | 0/30 | 0 | - |
| 10 | immediate edit | burst | 0/30 | 0 | - |
| 15 | setup only | serial | 0/30 | 0 | - |
| 15 | setup only | burst | 0/30 | 0 | - |
| 15 | immediate edit | serial | 0/30 | 0 | - |
| 15 | immediate edit | burst | 1/30 | 2 | create 2 |

Workers 25 and 50:

| workers | trial type | mode | failed trials | error messages | stages |
| ---: | --- | --- | ---: | ---: | --- |
| 25 | setup only | serial | 0/30 | 0 | - |
| 25 | setup only | burst | 3/30 | 8 | create 8 |
| 25 | immediate edit | serial | 0/30 | 0 | - |
| 25 | immediate edit | burst | 4/30 | 15 | create 15 |
| 50 | setup only | serial | 0/30 | 0 | - |
| 50 | setup only | burst | 15/30 | 25 | create 25 |
| 50 | immediate edit | serial | 0/30 | 0 | - |
| 50 | immediate edit | burst | 17/30 | 43 | create 43 |

**What this supports.** There is no tested safe concurrent level: 5 workers failed once in 30 trials. A series with no failures does not show that its worker count is safe. Immediate edits show no consistent difference from setup only.

**Limits.** One shared host under heavy, changing load, which differs between series. No file operations were traced, so the cause is not established. `ulimit -n` 1048576, `ulimit -u` 10666.

**Evidence.** [25 and 50 workers](setup-dcfd.jsonl) · [5 to 15 workers](setup-narrow-dcfd.jsonl), with commands, UTC times, load and every trial. Source commit `a958fb0` plus the untracked [driver](sprint-dcfd-runs.py). macOS 27.2.1, Apple M4 Pro, 12 cores, 64 GiB, APFS, Git 2.55.0, Python 3.14.3.

```sh
out=$(mktemp -d)
python3 results/sprint-dcfd-runs.py setup "$out"
python3 results/sprint-dcfd-runs.py narrow "$out"
```

**Next step.** A second-host Linux control, then tracing of file operations on `commondir` with an untraced control.
