# Goodput protocol · Pilot

New here? Start with the [two-edit example](START.md#2-see-a-failure-that-git-does-not-5-minutes). For existing evidence, use the [index](results/README.md). For an experiment you want to run, read the [landing rule](#shared-landing-rule) and [proposed controls](#next-controls-for-the-sprint). Historical sections describe different runners. The first burst experiment uses bench.py. Later queue experiments use queue_run.py.

## Two separate outputs

1. **Failure envelope.** For each workload and setup show the highest tested passing concurrency, first observed failure, repetitions affected, stage and error. Report non-monotonic failures explicitly. Mark untested loads unknown. A single error warrants investigation. It does not establish a general limit.
2. **Verified delivery.** Count distinct requirements still present and passing at final verification per elapsed second. Also show the raw commit count, rejected edits, time to decision and disk footprint. An attempted commit is not a verified task.

## What the included runner measures

One burst creates N simultaneous worker threads with one seeded edit each, starting from a common base. A barrier releases the workers. This controls requested concurrency, not how many Git processes the OS schedules at once.

- **Independent** gives each task its own registry file. A lock error here needs no logical dependency to explain it. Classify host exhaustion separately.
- **Hot** samples registries with weights proportional to rank to the power −1.2. Appends to the same line boundary may conflict even when both entries would be valid. A text conflict alone does not prove a false positive. Verify a combined repair before making that claim.
- **Linked** pairs a change from seconds to milliseconds with a new reader expecting seconds. Both pass alone. A combined candidate would interpret five seconds as 5,000. This synthetic unit check is a deliberate trap, not a measured production failure rate. Rejecting one edit is expected.

The full clone uses Git's local upload protocol without object sharing. Worktrees share the object store. After all proposals finish, one integrator processes them in fixed task order, fetching clone commits when needed. It cherry-picks into a disposable working tree, records a detached candidate and checks all expected entries and the unit invariant before publication. This serial queue is a reproducible control, not a speculative queue, concurrent remote push test or production CI. It contains no retries or automated repair.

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

Record a clean immutable candidate tree and check the fixture on that revision. Only a successful conditional publication of that tree on main earns a landing timestamp. Audit the final revision against the complete set of credited tasks. The final check must preserve credited requirements. A deferred conflict, local commit, export or accepted submission alone earns nothing.

For a Jujutsu adapter, record version, workspace mode, storage backend and export path separately. Materialise the main bookmark at the verified revision and compare its file contents with the same oracle. Run independent, linked, unresolved-conflict and wrong-tree controls before comparing. The current Git check uses an internal fixture function, not an external command. Both implementations must run identical checks. Exclude unresolved conflicts and time the export if canonical main is on Git.

## Provisioning and repeated tasks

- setup_probe.py isolates creation. In serial mode one thread at a time may run worktree add. With --edits the semaphore releases before the edit. This is process-local admission, not a cross-process lock.
- bench.py retains its original fixed task order and allows setup to overlap edits. Use --serial-control for the locked setup comparison. The 72 archived observations predate the stronger post-commit checks. Do not pool their timings with this version.
- queue_run.py separates setup and active time. The cold mode creates worktrees concurrently, pooled creates them serially before timing the active phase, clone makes separate full clones and reflink requests a strict filesystem copy. All four reuse slots across rounds. Unsupported CoW attempts are excluded. A pool still has a startup cost. Compare inclusive rates with inclusive rates.
- Under the default policy each slot refreshes from the last published revision, commits a seeded edit, joins a FIFO queue and waits for the decision. The integrator optionally delays verification in seconds. A text conflict can cause up to --retries fresh attempts per task. Semantic failures are blocked. No automatic semantic repair occurs.
- Queue waiting is submission to service start. Staleness counts accepted changes since the worker's snapshot. Drain is the time from last submission until last decision. The policy experiment reports total outstanding tasks, including those in service. Attempts per task includes rejected attempts. Land p99 covers successfully completed tasks only. Decision p99 includes failures. This closed loop cannot establish open-loop overload.
- Storage at setup is the increase in inode-deduplicated allocated blocks divided by original repository allocation, before unique edits exist. Metadata, files and selected cache directories are separate. This is a fleet ratio. Divide by N for per-slot overhead. There are no real builds in the fixtures. Reflink sharing requires filesystem-level evidence before making physical savings claims.

## Follow-up design, outside the smoke runner

- A challenger must reproduce the fixture, isolated snapshot, operation log and final-state tests. Record backend, unresolved changes and integration semantics. A stored conflict is unfinished work. Compare tool and policy separately.
- Track task identity, base, attempt, monotonic stage times, outcome, resource limits, actual concurrency and final revision. Instrument memory, build outputs, retry count and physical disk peaks separately before drawing resource conclusions.
- For sustained load, create new tasks continuously. Hold offered arrivals fixed across systems. Sample queue length each minute. Start with one warm-up minute, five measured minutes and two minutes to drain. Flag persistent overload if the queue grows in the final three minutes and misses the drain deadline in at least three of five repeats. Compare adjacent levels around the transition. A flattening burst curve alone does not identify sustainable capacity.
- Scale to 500 or 1,000 only after checking capacity on controlled infrastructure. Compare small and large fixtures separately. A ten-gigabyte full copy per worker may exceed the machine before the VCS reaches a limit. Never load-test third-party services without authorisation.
- Replay captured task sequences only after sanitisation. Keep live coding runs in a separate series with fixed model, harness, tool limits and spend. Confirm important results on another host and repository before choosing a product.

## Policy experiment

All three entry points use the [shared backend](ADAPTER.md). Git is the only backend currently implemented. The integration checkout stays detached so a conditional update of refs/heads/main can publish only the exact tested tree against its tested parent. A worker's local commit is a proposal. The runner records an accepted publication, then audits the final tree and all credited requirements. The observed status of a failed or unverified run is separate from its rate.

Use queue_run.py with the same workspace mode, task order, delay, worker count and retry budget when comparing policies. The three treatments deliberately differ in how they use available verification slots.

| Policy | Candidate and publication | Repeated work |
| --- | --- | --- |
| serial_queue | Replay the next submitted patch on current main, verify one candidate, publish. | A text conflict can trigger another attempt. |
| optimistic_rebase | Workers verify concurrently against the base they observed. Publication uses an expected-parent check. | A stale candidate refreshes, reapplies its scripted edit and pays for another check, up to the retry limit. |
| batched_queue | Take up to B already waiting edits, apply in FIFO order and verify one combined tree. | Split a rejected group in two and process the left half before the right, against the updated base. A singleton can fail. |

Batched and serial candidates run the same per-tree verification. Batching changes the atomic publication boundary and can skip intermediate states. Record that distinction when interpreting per-change safety. The optimistic policy simulates a strict base-update requirement. It is not a description of every hosted pull request workflow. Its Python lock coordinates bookkeeping and publication while checks can run concurrently. Optimistic wait_p50_s is dispatch time, not time blocked on the verifier. Use end-to-end land latency and check counts across policies.

### Arrival model and denominators

The default is a closed loop of one outstanding task per worker. A positive --rate independently releases a finite stream at fixed intervals into a separate input queue, even when every worker is occupied. There are workers × rounds distinct offered tasks. In open mode rounds is a count multiplier, not a limit per individual worker. Actual arrival timestamps are recorded. The run ends after the last decision and audit. The smoke test does not estimate long-run queue stability.

- active_tasks_s counts final verified tasks divided by wall time including arrival spacing, failures, retries, drain and final audit. inclusive_tasks_s also includes initial workspace setup.
- peak_outstanding includes offered tasks still in the input queue, editing, verifying or waiting for publication. drain_s measures last arrival to last terminal decision. Report lost completions beside short drain times.
- land_p99_s measures first arrival to accepted publication including retries. decision_p99_s measures submission to decision per attempt. Show the sample size before interpreting either.
- checks_per_landing divides all candidate checks (including stale, rejected and bisected checks) by credited tasks. A batch can have a ratio below one. A text conflict before verification costs no check. verifier_s sums check wall times, including the artificial wait. It is neither CPU usage nor billable CI cost.
- stale_by measures intervening accepted tasks, not commit distance. For optimistic attempts it is observed at decision bookkeeping, for queued attempts at first service. Do not rank policies by that field. The experiment uses a finite retry budget with no backoff.

```sh
python3 compare.py > delayed.jsonl
python3 compare.py --delay 0 > zero.jsonl
python3 compare.py --summary delayed.jsonl
python3 compare.py --summary zero.jsonl
```

Run files separately. The historical report.py script accepts only bench.py rows. Do not mix versions. The new experiment uses a fixed-rate stream, three seeds and a rotating order. Repeat on other machines with longer windows and additional service costs before generalising.

## Conflict and load follow-up

Run each suite on its own. The archived trials used seed 1. Change the seed for a new task order. The audit checks the design, event counts, accepted trees and verification records. It cannot independently reconstruct the discarded repositories.

```sh
python3 audit.py load results/load-1812.jsonl
python3 audit.py conflicts results/conflicts-1812.jsonl
python3 sweep.py load --seed 2 > load-new.jsonl
python3 sweep.py conflicts --seed 2 > conflicts-new.jsonl
python3 audit.py load load-new.jsonl
python3 audit.py conflicts conflicts-new.jsonl
```

Both suites use ten reusable worktrees, four available verifier slots and six retries. Each cell runs once in fixed order. Repeat with counterbalanced order on another host before drawing comparative conclusions.

**Load.** Offer 200 independent tasks at 30, 60, 120 and 250/s with zero added delay. All checks still read files, and verification grows with the number of credited tasks. Optimistic retries draw a seeded uniform wait from zero to min(1,000 ms, 5 ms × 2^(failed attempt − 1)). To isolate backoff, repeat the same cell with 0 and 5 ms. Comparing directly with the policy experiment changes several factors at once.

```sh
python3 queue_run.py --workers 10 --rounds 20 --rate 120 --delay 0 --retries 6 --policies optimistic_rebase --backoff-ms 5
```

**Conflicts.** Offer 40 tasks at 120/s with 50 ms added per check. Use serial and FIFO batches capped at four or eight. There is no wait to fill a batch. With the independent fixture, --conflict-rate f plants floor(f × tasks) disjoint pairs. At 15% this means six pairs involving twelve edits. At 30% it means twelve pairs involving 24 edits. Remaining edits are independent. File count stays fixed. The rate describes planted pairs per task. It does not prescribe the fraction of failing checks.

- With --conflict-mode textual, two proposals append at the same end of file. They can collide if based on the same state. Refreshing and reapplying can preserve both. The Git adapter tries cherry-pick --no-commit in order. An unmerged index aborts assembly before a check. The runner recursively splits failed groups and can retry a failed singleton. It does not skip individual candidates to pack a maximal compatible batch.
- With --conflict-mode semantic, the unit and its reader are in different files. Assembly succeeds. Verification pays the delay and rejects the incompatible combination. One edit per pair must ultimately be withheld. If the first edit already landed, the second can invalidate a group even when its partner is absent from that group. A failed singleton is terminal.

```sh
python3 queue_run.py --workers 10 --rounds 4 --rate 120 --delay .05 --retries 6 --policies batched_queue --batch 8 --conflict-mode semantic --conflict-rate .30
```

The assemblies array includes recursive attempts. text_rejects counts all failed assemblies, text_splits counts the multi-edit subset and semantic_splits counts failed multi-edit checks. One pair can trigger multiple splits. checks includes singletons. The final audit is timed separately from candidate checks within the active window. Compare policies within each workload because their attainable counts differ.

## Admission, packing and order

Run the three scripts sequentially. review.py reads the archived files. Use audit.py on fresh files to check the design and ledger. The packing experiment requires Git with merge-tree --write-tree and --merge-base support. We used Git 2.56.1.

```sh
python3 review.py
python3 pools.py > pools-new.jsonl
python3 audit.py pools pools-new.jsonl
python3 strategies.py > strategies-new.jsonl
python3 audit.py strategies strategies-new.jsonl
python3 fanout.py > fanout-new.jsonl
python3 audit.py fanout fanout-new.jsonl
```

### Where the time goes

The input queue feeds W workers. Each holds one worktree from first dispatch through retries, including backoff. Pool size and worker count vary together. More outstanding tasks than slots means some have yet to start. Each run has four verifier slots. The optimistic policy overlaps verification but the harness lock serialises publication bookkeeping and the conditional Git update.

- pool_wait_ms measures actual release to first worker start, including dispatch overhead. Retries record null. Pool p99 includes all offers.
- queue_wait_ms measures submission to first integration service for each attempt, including any deferral before probing. Optimistic workers bypass this queue and record null. This excludes assembly, verification and publication.
- verifier_wait_ms measures time waiting for a verifier slot on each full check. land_p99_s covers all stages from release to successful publication including retries. Percentiles describe different populations and cannot be added.

### What packing changes

The default FIFO baseline recursively splits a rejected group. With --greedy, scan ready candidates in order up to the worker limit. Git merge-tree applies each proposal against the growing tip using its original base. A conflict leaves the accepted prefix intact. Continue scanning, publish the checked group, then let conflicting workers refresh under the same retry budget. Candidates beyond the cap retain priority next time. There is no wait to fill a group.

Each accepted probe creates an intermediate commit with the current canonical parent. The resulting tree is materialised and verified before conditional publication. Probes incur process and object-store costs. This compares complete implementations, including different Git commands. A clean assembly that fails verification still triggers FIFO bisection. Greedy mode is specific to pooled Git. Compare other backends first on the common FIFO policy.

With --disjoint, a producer and reader share a declared unit key. Only one per key enters a group. With --smoke-ms 2, each probe incurs a 2 ms wait and checks the counterpart's marker on **current main**. It can reject a known mismatch before full verification. It cannot see another candidate in the same group. The two options can be combined. `--probe prefix` instead checks the tree the edit would produce on the growing batch ([below](#probe-the-prospective-tree)); the default, `--probe published`, stays as the control. All accepted groups still require the full check. Record smoke rejections separately from full checks. The fixture supplies perfect dependency names and a hand-written invariant. A real extractor would need to prove coverage and avoid rejecting valid work.

### Limits of static replay

The fanout control uses a single worker to enforce order. One producer and five callers form a star. With immutable intentions the largest compatible subset contains five callers. The runner accepts the first safe proposal and never rolls it back. The paired workload has disjoint edges, so either endpoint can win without changing the safe count.

A separate repair experiment should return test feedback to an agent, preserve the original task ID and requirements, and enqueue each revised attempt as additional demand. Report original tasks delivered, repair attempts, added load, cost and wall time under a fixed deadline. A repaired task earns credit once. The direction of the effect on backlog remains open.

## Next controls for the sprint

### Vary verifier capacity

For each fixed worker count, compare four verifier slots with one per worker. Keep each stream at 200 requests. The following example uses one order and one seed. Reverse the slot order on alternate repetitions, repeat with more seeds and keep trials separate. Use a fresh output directory per repetition.

```sh
out=$(mktemp -d)
for workers in 10 50; do
  for slots in 4 "$workers"; do
    for rate in 120 250; do
      python3 queue_run.py --modes pooled --policies optimistic_rebase \
        --workers "$workers" --rounds "$((200/workers))" --verify-slots "$slots" \
        --rate "$rate" --seed 1 --delay 0 --retries 6 --backoff-ms 5 \
        > "$out/w$workers-v$slots-r$rate.jsonl"
    done
  done
done
echo "$out"
```

Check valid, verified, stale_rejections, checks_per_landing, active_tasks_s and land_p99_s alongside the per-check verifier_wait_ms values. Keep failures visible. A semaphore permits concurrency but cannot supply additional cores. Summed verifier_s is elapsed time across checks. Measure CPU separately if available. Use the [trace review](docs/pilot/REVIEW.md) for the existing four-slot comparison. The archived pools matrix has a fixed design, so audit.py pools cannot validate these new standalone rows.

### Probe the prospective tree

Keep the main-based probe as a control. `queue_run.py --policies batched_queue --greedy --smoke-ms 2 --probe prefix --kind linked` implements this for the scripted fixtures (the default `independent` kind has no dependent pairs, so it only admits). Whether a given run defers depends on which edits share a batch; `test_prefix_probe_defers_then_classifies_on_a_fresh_parent` in [test_bench.py](test_bench.py) forces that case. The probe uses the same hand-written invariant: a mismatch with the unpublished prefix is recorded as `smoke_defer` and tested again after the batch publishes (each such probe records the batch it was tested on and the tree it read; the replay repository is temporary, so that tree's ID identifies it but its contents cannot be opened afterwards, and exporting the trees is work still to do before a comparison); a mismatch with published main is `smoke_reject`. No results are claimed from it; a comparison waits for a real case (A2). The full design follows. For each ready edit, try a textual merge onto the current accepted batch prefix. Run the targeted check on the resulting tree, including the edit. Advance the prefix only if it passes. Preserve the previous prefix on failure. Defer and independently retest on a fresh parent before classifying a rejection. Never publish a partial test result. Require the same full verification and conditional update of the precise tree on every path.

Compare both probes with identical targets and dependency information. Include a missing edge, a harmless shared dependency and an interaction beyond the chosen tests. Record whether each candidate would pass the full suite against the same prefix. Count false rejections, missed failures, repeated work and materialisation time. Report audit-only counterfactual costs separately from workflow timing.

### Decide what counts before comparing

Declare original requirements, priorities, deadlines and any mandatory landing or ordering constraints. Reject unsafe runs and mark unmet mandatory outcomes explicitly. Report delivery by class, age of unfinished work, repair cost and arrival-order sensitivity. When weights are useful, report the sum of predeclared weights of distinct verified requirements delivered by deadline divided by the elapsed observation window. Also show unweighted results and sensitivity to alternate weights. Never credit commits or retries as extra requirements.
