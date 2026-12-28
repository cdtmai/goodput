# Goodput · What can we catch before the full test?

CDTM Applied AI Lab · 27 December 2026 · Batch 1014

**The useful question for our next contributor is whether a real project has a cheap test that catches a change made unsafe by a recent merge.** In our synthetic example, a dependency map alone barely helped. Pairing it with a targeted test cut the median number of full checks from 45 to eight. All 28 compatible edits still landed.

We ran 47 local Git trials covering 3,732 offered tasks. The runner counted each task once, after verifying its publication on main and auditing the final state. These results describe scripted edits on Linux with Git 2.56.1. No coding agents or hosted services participated.

[Follow-up analysis](REVIEW.md) examines when attempts became stale and how to test the proposed batch tree.

## Why the combination worked

One edit changes an API from seconds to milliseconds. Another adds a reader that assumes seconds. Each passes against the original code. Put them in the same group and the full test fails.

1. **Separate them.** The scheduler puts edits touching the same unit in different groups. One lands first. The second can still break a later group.
2. **Check again.** Before admitting the second edit, a cheap test reads the corresponding file on the latest main. It can now see the mismatch and withhold that edit.
3. **Verify the group.** Every accepted group still passes the full test and a conditional update of main.

Each run offered 40 edits at 120/s. Twelve disjoint pairs were incompatible. Ten workers reused worktrees. Each full check added 50 ms. The early test added 2 ms per probe plus actual Git and Python time. The table shows medians across three shuffled orders with rotated policy order. All runs landed 28/40.

| Policy | Verified/s | Full checks | Failed groups split | Early rejections |
| --- | ---: | ---: | ---: | ---: |
| FIFO, cap 4 | 9.41 | 41 | 15 | 0 |
| FIFO, cap 8 | 8.36 | 45 | 19 | 0 |
| Greedy, cap 8 | 8.74 | 45 | 19 | 0 |
| Greedy + separate dependencies | 8.72 | 45 | 19 | 0 |
| Greedy + early test | 17.35 | 19 | 6 | 9 |
| Greedy + both | **36.94** | **8** | **0** | **12** |

The last three rows use a cap of eight. With both controls the three runs took 8, 8 and 7 full checks. The 40 cheap probes per run also cost time. The fixture gives us exact dependency names and a hand-written test for one known failure. We have yet to measure dependency extraction, missed interactions or false rejections on real code.

## Text conflicts need a different response

When two writers append at the same location, both edits can survive after a refresh. The greedy policy keeps compatible proposals, skips a conflicting proposal and continues scanning ready work. The skipped worker retries after the group decision. The original FIFO policy splits a failed group recursively.

| Policy | Median verified/s | Full checks by seed |
| --- | ---: | --- |
| FIFO, cap 4 | 30.14 | 16, 16, 15 |
| Greedy, cap 4 | 44.56 | 11, 11, 11 |
| FIFO, cap 8 | 32.40 | 15, 13, 12 |
| Greedy, cap 8 | **49.41** | **10, 10, 10** |

All 40 edits landed in every run. A cap of eight allows five perfectly full groups in theory. In practice the queue starts immediately with whatever is ready. Git merge-tree and commit-tree also change the cost of assembly relative to cherry-pick. This comparison includes both effects.

## More workspaces can move the wait

We offered 200 independent tasks per run with zero added verification delay. Each row below is one run at 250/s. Workers and slots increased together. The four verifier slots and six-retry limit stayed fixed.

| Policy | Slots | Landed | Verified/s | Pool p99 | Queue p99 | Landing p99 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Serial | 10 | 200 | 46.02 | 3.29 s | 0.25 s | 3.50 s |
| Serial | 50 | 200 | 43.38 | 2.52 s | 1.20 s | 3.76 s |
| Batch 4 | 10 | 200 | 103.79 | 1.02 s | 0.13 s | 1.11 s |
| Batch 4 | 50 | 200 | 114.95 | 0.53 s | 0.39 s | 0.93 s |
| Optimistic | 10 | 135 | 19.81 | 5.66 s | — | 5.98 s |
| Optimistic | 50 | 73 | 8.66 | 6.22 s | — | 7.69 s |

Pool wait covers all arrivals. Queue wait covers submitted attempts. Landing time covers successful tasks only. Their percentiles cannot be added. Optimistic workers bypass the integration queue. Checks per optimistic landing rose from 5.69 to 15.89. At 120/s, optimistic completions also fell, from 138 to 74. The harness serialises publication, so this cannot establish a Git lock limit.

## A safe result can still lose useful work

One API change conflicted with five independent readers. With the API change first, **1 of 6** landed. With the readers first, **5 of 6** landed. Both final states passed. This demonstrates order sensitivity. Deciding which outcome is useful requires the operator’s priorities. A single worker enforced each order. We held edits fixed and allowed no semantic repair. Future repair runs should count revised attempts as extra load and credit each original requirement once.

## Decision for the lab

Keep pooled Git with FIFO batches of four as the reference. Give the integration track one real incident where two separately valid changes failed together. Derive dependencies from the repository, time a targeted test and independently check rejected edits for false positives. Compare with the same full verification and publication rules. Keep workspace admission and Jujutsu as separate comparisons.

[Methods](../../PROTOCOL.md) · [Packing runs](../../results/strategies-1014.jsonl) · [Pool runs](../../results/pools-1014.jsonl) · [Order controls](../../results/fanout-1014.jsonl) · [Rebuild tables](../../review.py)
