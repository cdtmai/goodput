# D2: a first scaling curve for four local adapters (5ca1, macOS)

**On one shared macOS host, going from 10 to 100 scripted workers did not materially raise the rate of verified landings for Git, jj or Sapling. p99 time to land grew with every step. Pijul's median rose slightly, but its runs spread too widely to read a trend. All 60 runs were valid and landed all 100 tasks.**

![Verified tasks per second and p99 seconds to land, by worker count, for four adapters](charts/d2-scaling-curve.png)

Median of three seeds, with the lowest and highest run in brackets.

| Verified tasks per second, without setup | 5 workers | 10 | 20 | 50 | 100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Git | 17.2 (17.1–17.4) | 23.6 (22.2–23.7) | 23.1 (21.4–24.0) | 23.2 (22.9–23.9) | 21.5 (21.5–21.7) |
| jj | 3.45 (3.44–3.45) | 4.13 (4.12–4.16) | 4.15 (3.77–4.22) | 4.05 (4.02–4.05) | 3.67 (3.64–3.70) |
| Sapling | 1.34 (1.33–1.36) | 1.64 (1.64–1.69) | 1.66 (1.61–1.66) | 1.68 (1.67–1.73) | 1.60 (1.24–1.65) |
| Pijul | 2.64 (2.59–3.46) | 2.76 (2.72–2.89) | 2.91 (2.15–2.93) | 2.93 (2.92–3.41) | 3.16 (2.95–4.02) |

| p99 seconds to land | 5 workers | 10 | 20 | 50 | 100 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Git | 0.36 | 0.61 | 1.03 | 2.28 | 4.59 |
| jj | 1.82 | 3.05 | 7.11 | 17.4 | 26.9 |
| Sapling | 3.99 | 7.08 | 15.1 | 33.8 | 61.8 |
| Pijul | 3.19 | 5.83 | 10.0 | 23.7 | 31.1 |

Counting workspace setup (`inclusive_tasks_s`), the rate falls at high worker counts: Git from 22.5 at 10 workers to 13.9 at 100, jj from 3.96 to 2.69.

## Reading it

The runner integrates and publishes in a single loop, and takes at most four changes per batch. Batches were already close to full at 10 workers (0.25 to 0.28 checks per landing, against 0.40 at 5). A likely explanation is that extra workers only queue once one integrator is filling its batches, so each curve flattens at that adapter's ceiling. This is an inference from the code and these counts, not a demonstrated cause: we did not vary the batch size or the number of integrators. The total is fixed at 100 tasks, so tasks per worker (rounds) also fall as workers rise, from 20 to 1, and these runs cannot separate the two.

## What ran

`queue_run.py` at commit `372165ab009e82e41b9381dbf6db9a35a003194d`, 31 December 2026. 100 independent tasks per run, split as workers × rounds: 5×20, 10×10, 20×5, 50×2, 100×1. Pooled workspaces, batched queue, batch 4, 0.05 s check delay, 4 verifier slots, up to 3 retries, seeds 1 to 3. Runs were sequential: for each seed and worker count, Git, jj, Sapling, then Pijul. Git 2.55.0, jj 0.48.0, Sapling 0.2.20261103-145137+6282ac56, Pijul 1.0.0-beta.26, Python 3.14.3, macOS 27.2.1, Apple M4 Pro, 12 CPUs, 64 GiB.

One run, with the client named by `JJ_BIN`, `SL_BIN` or `PIJUL_BIN` if it is not on `PATH`:

```sh
python3 queue_run.py --engine git --workers 10 --rounds 10 --policies batched_queue --seed 1
```

The [60 raw records](scaling-5ca1.jsonl.xz) hold every event. `charts.py` draws the plot from them.

On 2 January, a second contributor regenerated the D2 chart from those records using matplotlib 3.10.7. The PNG matched the committed chart byte for byte (SHA-256 `8d7cfb3f8529115fb7f715f01170ae2623819fea15c142dd29682a222bfcc702`). An independent count found 60 valid records, each with 100 verified tasks; the median throughput and p99 values rounded to the figures above. This checks the chart and summary from the saved records, not a fresh benchmark run.

A [fresh Git-only rerun](SCALING-GIT-RERUN-d3f9137.md) on the same host is also available.

## Limits

- **Shared host.** The 1-minute load before a run ranged from 2.2 to 17.1 (median 7.5), including load from the previous run ([time, load and exit status of each run](scaling-5ca1-load.txt)). One session, nobody has reproduced it.
- These are adapters, not tools. A different adapter for the same tool could be faster, and the four do different work per operation. Pijul publishes under a cooperative lock, not a compare-and-swap.
- Not a matched comparison: the order of engines was fixed and nothing pairs the runs.
- Independent edits on tiny generated repositories. No conflicts, no live agents, no remote, no RAM measurement.
- Pooled workspaces are created one at a time, so these runs do not exercise the concurrent setup failure in [B2](SETUP-dcfd.md).
- Untested: fewer than 5 workers, more than 100, GitButler, Oak, `git-http` and Enroute. The last two are in the `local_forge` class and would not be ranked here.
- The [coverage matrix](charts/benchmark-progress-matrix.png) does not count these runs yet.
