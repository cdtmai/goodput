# Goodput · Integration policies · 7430

**On independent edits with 50 ms of added verification time, batching almost doubled verified delivery. On hot files the gain was 14%.** Without the delay, the three policies stayed near the offered rate of 30 tasks per second. That low-load comparison cannot tell us their maximum capacity.

This tests integration policy on Git 2.56.1 under Linux x86_64. It does not compare Git with Jujutsu. The previous serial experiment had no competing policy. Taking the reciprocal of throughput and subtracting the imposed sleep does not isolate Git overhead.

## How to read the experiment

Each of 36 measured runs released 24 requests at a nominal 30/s, starting at time zero. Six workers reused pre-created worktrees. Per run the workload was either independent appends or seeded hot-file appends. The runner allowed four simultaneous verification slots, batches up to four and six retries per task. Each policy received the same task list for a given seed. Policy order rotated across three seeds. Values below are medians of three runs for each condition. The timing starts before the first arrival and includes the final audit.

| Added delay | Edits | Policy | Verified out of 24 | Verified/s | Checks per landing | Drain, seconds |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 50 ms | Independent | Serial | 24 | 13.52 | 1.00 | 1.00 |
| 50 ms | Independent | Optimistic | 16 | 12.10 | 5.31 | 0.55 |
| 50 ms | Independent | Batched | 24 | 26.73 | 0.50 | 0.12 |
| 50 ms | Hot files | Serial | 24 | 12.82 | 1.00 | 1.10 |
| 50 ms | Hot files | Optimistic | 17 | 12.73 | 5.00 | 0.56 |
| 50 ms | Hot files | Batched | 24 | 14.60 | 0.75 | 0.86 |
| 0 ms | Independent | Serial | 24 | 29.83 | 1.00 | 0.03 |
| 0 ms | Independent | Optimistic | 24 | 29.96 | 1.00 | 0.02 |
| 0 ms | Independent | Batched | 24 | 29.36 | 1.00 | 0.04 |
| 0 ms | Hot files | Serial | 24 | 29.21 | 1.00 | 0.05 |
| 0 ms | Hot files | Optimistic | 24 | 30.25 | 1.00 | 0.02 |
| 0 ms | Hot files | Batched | 24 | 29.70 | 1.00 | 0.03 |

The first request arrives immediately. With only 23 intervals between 24 requests, a short run can slightly exceed the nominal rate. Zero delay removes only the artificial wait. The fixture still runs.

## What changed

- The serial policy spends one added wait on every change. Batching amortises that cost when several compatible requests are ready. On hot files a failed group may need to split.
- Optimistic workers can verify a change that becomes stale before publication. When retries run out, the task earns nothing. Its shorter drain time in the delayed case comes with fewer completions. No accepted work went missing in this comparison.
- These are short, scripted trials. Separate medians need not describe the same run. The experiment does not establish runaway backlog, a universal optimum or a throughput decline as concurrency grows.

[The follow-up](SWEEPS.md) varies arrival rate and separates textual from semantic failures. Next, repeat with a real test suite. Keep the same hidden requirements. Report whether batching preserves the required release semantics. If the difference vanishes, publish the configuration and avoid building an unnecessary tool.

[Delayed traces](../../results/policies-7430.jsonl) · [Zero-delay traces](../../results/zero-7430.jsonl) · [Reproduction commands](../../PROTOCOL.md)

The earlier 72 burst and 180 provisioning observations remain in the archive. They use different runners and are excluded from this comparison. A preliminary development pass with unbalanced policy order was superseded by the rotating-order series. Host restrictions prevented syscall tracing. The commondir mechanism remains a hypothesis.
