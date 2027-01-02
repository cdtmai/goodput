# D2: fresh Git scaling run (d3f9137, macOS)

A fresh Git-only run on the original shared host shows a similar shape to the [earlier curve](SCALING-5ca1.md): median throughput flattened above 10 workers while p99 landing time rose. All 15 runs were valid and each landed all 100 tasks. This is a repeat on the same machine, not an independent host or a reproduction of the other adapters.

| Workers | Verified tasks/s, excluding setup | p99 landing seconds | Verified tasks/s, including setup |
| ---: | ---: | ---: | ---: |
| 5 | 18.11 (17.42–18.68) | 0.32 | 17.72 |
| 10 | 25.28 (25.02–25.62) | 0.49 | 23.93 |
| 20 | 24.00 (22.53–24.76) | 1.02 | 21.90 |
| 50 | 24.08 (23.30–24.48) | 2.18 | 19.08 |
| 100 | 23.53 (21.43–23.95) | 4.08 | 15.19 |

Values are medians of three seeds; the throughput range is in parentheses. The host was shared, with 1-minute load before runs from 2.32 to 3.94. Fixed total work means rounds per worker fall as workers increase, so the run does not isolate worker count from rounds. The single integrator and batch limit are unchanged; these results do not establish the cause of the plateau.

Run on 2 January 2027 at repository commit `d3f9137` with Git 2.55.0, Python 3.14.6, macOS 27.2.1, Apple M4 Pro, 12 CPUs and 64 GiB memory. The original run used commit `372165ab009e82e41b9381dbf6db9a35a003194d` and Python 3.14.3; code and environment changes limit direct comparison. Each run used pooled workspaces, independent tasks, batched queue, batch 4, 0.05 s check delay, four verifier slots and three retries. Seeds 1–3 ran sequentially, each at 5, 10, 20, 50 and 100 workers, with rounds `100/workers`.

```sh
for seed in 1 2 3; do
  for w in 5 10 20 50 100; do
    python3 queue_run.py --engine git --workers "$w" --rounds "$((100/w))" --policies batched_queue --seed "$seed"
  done
done
```

[Raw records](scaling-git-rerun-d3f9137.jsonl.xz) include all events; [run metadata](scaling-git-rerun-d3f9137-runs.jsonl) records start times, load, exit status and stderr. No other adapter or independent host was tested in this rerun. The original study's other limitations still apply.
