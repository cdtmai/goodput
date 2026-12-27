# Goodput protocol · Pilot

## Two separate outputs

1. **Failure envelope.** For each workload and setup show the highest tested passing concurrency, first observed failure, repetitions affected, stage and error. Report non-monotonic failures explicitly. Mark untested loads unknown. A single error warrants investigation. It does not establish a general limit.
2. **Verified delivery.** Count distinct requirements still present and passing at final verification per elapsed second. Also show the raw commit count, rejected edits, time to decision and disk footprint. An attempted commit is not a verified task.

## What the included runner measures

One burst creates N simultaneous worker threads with one seeded edit each, starting from a common base. A barrier releases the workers. This controls requested concurrency, not how many Git processes the OS schedules at once.

- **Independent** gives each task its own registry file. A lock error here needs no logical dependency to explain it. Classify host exhaustion separately.
- **Hot** samples registries with weights proportional to rank to the power −1.2. Appends to the same line boundary may conflict even when both entries would be valid. A text conflict alone does not prove a false positive. Verify a combined repair before making that claim.
- **Linked** pairs a change from seconds to milliseconds with a new reader expecting seconds. Both pass alone. A combined candidate would interpret five seconds as 5,000. This synthetic unit check is a deliberate trap, not a measured production failure rate. Rejecting one edit is expected.

The full clone uses Git's local upload protocol without object sharing. Worktrees share the object store. After all proposals finish, one integrator processes them in fixed task order, fetching clone commits when needed. It cherry-picks into a disposable working tree, checks all expected entries and the unit invariant, then commits or resets. This serial queue is a reproducible control, not a speculative queue, concurrent remote push test or production CI. It contains no retries or automated repair.

The clock includes provisioning, editing, commit, waiting, integration and final verification. It excludes fixture generation, disk sampling and teardown. Decision latency runs from submission until acceptance or rejection, including the wait for other workers. Successful land latency can be computed from accepted events only. Report sample counts and p50. The nearest-rank p99 is usually the maximum here, not a stable tail estimate. Disk is the end-of-burst increase in allocated blocks, deduplicated by inode. It excludes deleted files, may overcount shared extents and is neither peak disk nor a measure of dependencies, RAM or IOPS.

## Safety, capacity and interpretation

Lost acknowledged writes, corruption, failed final checks or skipped required tests disqualify a run. Explicitly blocked text or semantic conflicts are safe rejections, not corruptions. Show all failures. Report command errors separately, including host limits. Do not rank incomplete cells. Inspect stderr and redact machine-specific information before publishing.

Freeze the hardware, budgets, policy, versions, task orders and deadlines before measuring. Relate thresholds to the incident. For example, if an operator needs a decision within 60 seconds, report how many exceed it. A 10 ms difference that changes neither the deadline nor delivered work is weak evidence for a product. No universal latency, disk or retry cutoff applies.

```sh
for seed in 1 2 3; do
  python3 bench.py --workers 10 50 100 --seed "$seed"
done > pilot.jsonl
python3 report.py pilot.jsonl --plot pilot.png
```

This optional sweep is 54 bursts. Alternate the order of the two setups by seed. Compare only matching seeds, hosts, versions and policies. Retain all raw observations. A cell with any invalid run cannot win. The report shows median run summaries. At the same workload and N, one choice dominates another if it delivers at least as much verified work with no greater p99 decision latency or disk use and improves at least one. Both may remain on the frontier. This describes measured trade-offs, not statistical significance.

**When priorities differ:** first remove choices that fail correctness or real operating limits. Then compare the remaining choices against a declared user need, such as minimum disk for a required delivery rate. If stakeholders want weighted preferences, publish them separately as a sensitivity analysis. Never use them to hide a failure or declare a universal winner.

## Shared landing rule

After the candidate passes the fixture checks, record its tree ID. The single integrator commits it, reads the canonical main tip, checks that HEAD and the tested tree match that tip, checks for a clean workspace and repeats verification on the committed state. Only then record a landing timestamp. The final check must preserve credited requirements. A deferred conflict, local commit, export or accepted submission alone earns nothing.

For a Jujutsu adapter, record version, workspace mode, storage backend and export path separately. Materialise the main bookmark at the verified revision and compare its file contents with the same oracle. Run independent, linked, unresolved-conflict and wrong-tree controls before comparing. The current Git check uses an internal fixture function, not an external command. Both implementations must run identical checks. Exclude unresolved conflicts and time the export if canonical main is on Git.

## Provisioning and repeated tasks

- setup_probe.py isolates creation. In serial mode one thread at a time may run worktree add. With --edits the semaphore releases before the edit. This is process-local admission, not a cross-process lock.
- bench.py retains its original fixed task order and allows setup to overlap edits. Use --serial-control for the locked setup comparison. The 72 archived observations predate the stronger post-commit checks. Do not pool their timings with this version.
- queue_run.py separates setup and active time. The cold mode creates worktrees concurrently, pooled creates them serially before timing the active phase, clone makes separate full clones and reflink requests a strict filesystem copy. All four reuse slots across rounds. Unsupported CoW attempts are excluded. A pool still has a startup cost. Compare inclusive rates with inclusive rates.
- Each slot refreshes from the last published revision, commits a seeded edit, joins a FIFO queue and waits for the decision. The integrator optionally delays verification in seconds. A text conflict can cause up to --retries fresh attempts per task. Semantic failures are blocked. No automatic semantic repair occurs.
- Queue waiting is submission to service start. Staleness counts accepted changes since the worker's snapshot. Drain is the time from last submission until last decision. Peak waiting excludes the task in service. Attempts per task includes rejected attempts. Land p99 covers successful attempts only. Decision p99 includes failures. This closed loop cannot establish open-loop overload.
- Storage at setup is the increase in inode-deduplicated allocated blocks divided by original repository allocation, before unique edits exist. Metadata, files and selected cache directories are separate. This is a fleet ratio. Divide by N for per-slot overhead. There are no real builds in the fixtures. Reflink sharing requires filesystem-level evidence before making physical savings claims.

## Follow-up design, outside the smoke runner

- A challenger must reproduce the fixture, isolated snapshot, operation log and final-state tests. Record backend, unresolved changes and integration semantics. A stored conflict is unfinished work. Compare tool and policy separately.
- Track task identity, base, attempt, monotonic stage times, outcome, resource limits, actual concurrency and final revision. Instrument memory, build outputs, retry count and physical disk peaks separately before drawing resource conclusions.
- For sustained load, create new tasks continuously. Hold offered arrivals fixed across systems. Sample queue length each minute. Start with one warm-up minute, five measured minutes and two minutes to drain. Flag persistent overload if the queue grows in the final three minutes and misses the drain deadline in at least three of five repeats. Compare adjacent levels around the transition. A flattening burst curve alone does not identify sustainable capacity.
- Scale to 500 or 1,000 only after checking capacity on controlled infrastructure. Compare small and large fixtures separately. A ten-gigabyte full copy per worker may exceed the machine before the VCS reaches a limit. Never load-test third-party services without authorisation.
- Replay captured task sequences only after sanitisation. Keep live coding runs in a separate series with fixed model, harness, tool limits and spend. Confirm important results on another host and repository before choosing a product.
