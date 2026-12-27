# Goodput pilot protocol

**Question A.** At what tested load does each system first fail to preserve changes or keep up?

**Question B.** Given the same resources, does changing the system or changing how tasks are assigned yield more verified tasks per hour?

These tests describe particular workloads. They do not establish that any VCS fails everywhere.

## Freeze the comparison

Before timing, commit the machine description, CPU and RAM limits, disk budget, timeout, task order seeds, dependency versions, warm-up and cache policy, expected outputs, retry limit and scoring profile. Choose limits using an unscored calibration run and an [anonymised incident](.github/ISSUE_TEMPLATE/scenario.md). If no incident is available, mark targets synthetic. Use local fixtures or infrastructure the lab controls.

The adapter receives a task ID, base revision, patch, dependencies and seed. It must create an isolated workspace, apply the edit, record the change, sync, propose integration, report the resulting revision and reclaim the workspace. A conflict stored as a revision is still unresolved work. Count a landing only when the authoritative tree contains the accepted change. Log missing features as unsupported.

Run the same first-in, first-out queue and tests on all adapters. Preserve native operation timings separately. If one tool normally uses a different merge policy, report that as another experiment. Never compare post-merge review against pre-merge verification under the same label.

## Three batches

1. **Git baseline, 270 trials.** Three workloads × three setups × six worker counts × five paired seeds. On one small Python repository, run 32 distinct tasks per workload, either independent modules, nearby functions in shared files, or 16 linked producer/caller pairs. Compare full clones without hard links, worktrees, and worktrees capped at four active tasks including queue time. Offer 1, 2, 4, 8, 16 and 32 workers. Report actual concurrency. Shuffle execution order within each seed and reset between trials.
2. **Assignment, 10 trials.** Eight uncapped Git worktrees, 16 linked pairs and five matched orders. Assign both edits to one worker or rotate each caller to the next worker. Keep four tasks per worker. Start each task from current main after the worker's prior task lands or terminates. Match total work and scripted responses to each version. Record retries and broken merges.
3. **Cross-system pilot, 30 additional trials.** Run Jujutsu on the same three workloads, at 8 and 16 workers for five matching seeds. Reuse the 30 uncapped Git worktree references only on the same host and configuration. Otherwise repeat the references. Record the backend in use. A Git-backed client comparison cannot establish that an independent storage engine is faster.

Total planned core and extension runs are 310 before calibration, replication or additional reference runs. The first two batches retain the original 280. If capacity is tight, narrow both sides to the same cells and publish coverage.

## What counts

The timer starts before workspace creation and ends after final verification or at the fixed deadline. Include waiting, retries and required cleanup in the measured sequence before final verification. Each unique task earns one point if present and passing its hidden test at the final head. Check preserved behaviour after each integration. A duplicate, reversal, incomplete task or failed requirement earns no credit. An explicitly rejected attempt differs from an acknowledged write that disappears. Apply [eligibility rules](SCORING.md) before comparing speed.

Event fields are run ID, task ID, worker ID, attempt, monotonic start and finish, operation, status, base and resulting revision, verification outcome, resource measurements and error class. Use one host clock for elapsed time. Record source, dependency and build bytes separately. Report p50 and p99 for commit, sync and land with sample counts. Publish individual observations when samples are too small to interpret a tail percentile.

## Beyond the pilot

A fixed 32-task batch cannot exercise 100 or 1,000 active writers. For sustained tests use fresh task IDs continuously, initial loads of 10, 100 and then 1,000 workers, both uniform and hot-file access, on roughly 100 MB and 10 GB repositories. Increase only after recording the achieved concurrency and separating worker-host exhaustion from backend failure. Start with one warm-up minute and five measured minutes at a fixed arrival rate, then drain for two minutes. Repeat five times.

Report the first load with a correctness failure immediately. For capacity, flag the first load at which the queue grows in each of the final three minutes and fails to drain within budget in at least three of five runs. Report the prior passing load and the failing load, plus the dominant operation. A plateau without backlog is saturation evidence only. If all loads pass, report “no failure observed through N”. Keep scripted, trace-replay and live-agent results separate.
