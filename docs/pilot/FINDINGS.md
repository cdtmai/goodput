# Goodput findings

27 December 2026 · Linux x86_64 · Git 2.56.1 · Python 3.12.16 · local temporary storage

**Concurrent worktree creation alone reproduced the error.** No agent, application edit, merge queue or remote server was needed. This is a local provisioning result. It gives no upper limit on the number of active coding agents.

## Latest experiment · 1014

[Can a cheap check prevent a failed batch?](PACKING.md) On a synthetic unit mismatch, separating dependent edits and checking against current main reduced median full checks from 45 to eight. All 28 compatible tasks landed. The same study compares 10 and 50 workspaces and shows why arrival order can change the number of surviving edits. Run `python3 review.py` to regenerate the tables.

## Integration after setup

In [7430](POLICIES.md), adding 50 ms per check yielded 13.52 verified independent edits/s with serial integration and 26.73/s with batching. Optimistic retries had a median of 16 landings out of 24 and 5.31 checks per landing. These are separate medians over three short trials.

Hot edits appended at a shared file boundary. Git could reject the candidate before verification. The [1812 follow-up](SWEEPS.md) records those rejections separately from clean merges that fail a unit check. It also raises offered load to 250/s.

## Workspace creation · bced

Each trial used 50 requested workers in a new repository. The sample unit is the entire trial. A single failed creation counts once even when many commands report it. The two admission policies ran in seeded order within each pair. Different fixture series ran at different times.

| Fixture | Concurrent add, failed trials | One add at a time, failed trials | Raw records |
| --- | ---: | ---: | --- |
| 1 file, setup only | 0/30 | 0/30 | [Setup](../../results/setup-bced.jsonl) |
| 50 files, setup only | 6/30 | 0/30 | [Matched](../../results/matched-bced.jsonl) |
| 50 files, each worker immediately commits an independent edit | 2/30 | 0/30 | [Overlap](../../results/overlap-bced.jsonl) |

In repeat 8 of the matched series, 21 commands reported the same w10/commondir path. The errors cluster. Treating 1,500 creations as independent observations would exaggerate precision. Thirty repetitions are a starting budget. Zero errors do not establish safety. Do not infer that editing prevents failures or that file count caused the difference.

The [Git 2.56.1 reader](https://github.com/git/git/blob/v2.56.1/setup.c) checks for a commondir file and treats a nonpositive read result as fatal. The [worktree creation code](https://github.com/git/git/blob/v2.56.1/builtin/worktree.c) writes that file during setup. A transient empty file is plausible. The suffix “Success” alone does not prove the observed syscall sequence. Some messages instead report “No such file or directory”. Next, trace file opens, writes, reads and removals with process IDs on a controlled host. Preserve the untraced comparison because tracing changes scheduling.

The [previous run](SMOKE.md) recorded five failures in 18 worktree trials at 50 or 100 workers. Including 18 clone trials changes the denominator to 36. The subsequent six ordinary worktree runs all passed. These are different samples and should stay separate.

## Queue behaviour with the pool already available

Each worker completed three independent tasks. The integrator adds 50 ms of artificial delay before verification. The timer for this comparison excludes provisioning. Each row is a single smoke test with a different total task count, not a statistically estimated capacity.

| Workers | Verified tasks | Tasks/s during active phase | Median queue wait | Median changes since base | Drain after last submission |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 6 | 14.57 | 57 ms | 1 | 122 ms |
| 8 | 24 | 14.57 | 451 ms | 7 | 550 ms |
| 16 | 48 | 14.32 | 1,025 ms | 15 | 1,087 ms |

Throughput was nearly flat as waits increased under deliberately serial verification. This illustrates the effect of a slow verifier. Workers wait for acknowledgement, so the queue is bounded. These data cannot show unbounded growth, rebase storms or the capacity of a real CI system.

[Queue traces](../../results/drain-bced.jsonl) · [Mode checks](../../results/queue-bced.jsonl)

Cold worktrees, pre-created worktrees and independent full clones each verified 12/12 tasks in the four-worker check. This host rejected mandatory Linux reflinks. The runner recorded an unsupported result. There is no CoW performance conclusion. Jujutsu is still an implementation task.

## Reproduce

Run in a clean directory inside the repository. Use a host with sufficient process and disk capacity.

```sh
python3 setup_probe.py --workers 50 --repeats 30 > setup.jsonl
python3 setup_probe.py --workers 50 --repeats 30 --matched > matched.jsonl
python3 setup_probe.py --workers 50 --repeats 30 --edits > overlap.jsonl
python3 queue_run.py --modes cold pooled clone reflink > modes.jsonl
for n in 2 8 16; do
  python3 queue_run.py --workers "$n" --modes pooled --rounds 3 --delay 0.05
done > drain.jsonl
```

The first two recorded probe series predate the optional file-count field. “Setup” used a single file and “Overlap” used one per worker. The final script records both edits and file count. See [protocol](../../PROTOCOL.md) for denominators and comparisons.
