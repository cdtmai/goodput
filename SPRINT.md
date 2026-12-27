# Sprint 01 · 28 December to 10 January

Six open seats, three pairs. Each person owns one task and reviews the other task in their pair. Claim an ID in WhatsApp or a GitHub issue. A lead coordinates handoffs for this sprint only. No permanent membership or previous attendance required.

| ID | Task | Show on 3 January | Deliver by 10 January |
| --- | --- | --- | --- |
| A1 | Git runner | Repeat a clone and worktree run from a clean checkout | Three configurations, raw events, full trial ledger |
| A2 | Alternative system | Smoke-test Jujutsu against the same fixture and document differences | One matched comparison and smallest failure replay, or a reproducible incompatibility |
| B1 | Workloads | Three small working cases, including a timeout mismatch | 32 tasks per workload with known final answers |
| B2 | Verification | Demonstrate a clean merge failing a hidden test | Regression checks and the paired versus split assignment experiment |
| C1 | Measurement | Validate a real trace against the scoring example | Paired comparisons, uncertainty, weights and excluded runs |
| C2 | Replication | Bring one anonymised scenario with a meaningful deadline | Independent rerun, limitations and public summary |

## How the pairs work together

- **28 December.** A1 and B1 freeze the task interface. C1 publishes a sample event. C2 asks for a real incident with workload, constraints and consequences. Freeze weights and budgets before looking at performance.
- **29 December to 2 January.** A develops adapters on the small fixture while B completes tests and C validates the scoring pipeline. Swap one trace daily. A failure in an adapter must not stall the Git experiments.
- **3 January, 17:00 GMT.** Each pair shows a command, result and blocker. Decide whether comparisons are fair enough to scale.
- **4–9 January.** Run the matched batches. Separate hosts can run different batches, but always run a candidate and its reference on the same host. C2 repeats the strongest claim independently.
- **10 January, 17:00 GMT.** Review the evidence and choose one next experiment or close the question.

## One output per pair

Open a pull request with the command, run IDs, machine configuration, one finding, a competing explanation and the smallest experiment that could settle it. Report inconclusive findings. Never attach internal logs, private code or customer data.

With three people, assign one per stream, cross-review in a circle and keep the 8-worker comparison first. Defer the larger sweep rather than change verification. With extra people, add an independent replication or a second anonymised workload.
