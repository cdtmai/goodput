# Interpreting the results

The primary result is **verified tasks per elapsed hour**. Plot it against actual concurrency for each workload. Divide the rate at 2N by the rate at N to measure the effect of doubling. Leave the ratio undefined when the initial rate is zero. Report accepted changes per second separately to expose differences between merges and working software.

## Eligibility comes first

Exclude a run from ranking for any lost acknowledged write, corrupted history, regression on main, bypassed check, missed deadline or breach of the agreed resource budget. Record which constraint failed. A zero-output run has no score. A safely rejected write is a retry or failure, not corruption. Compare only identical tests, policy, hardware, workloads, seeds and offered workers. If a reference fails, report feasibility instead of computing a ratio. Never drop a failed seed to improve a ranking.

## Proposed profiles

These are pilot priorities, not empirical facts or a vote by the group. Freeze them before viewing outcomes. Use the delivery profile as the default. Show both.

| Component | Delivery | Limited hardware | Input |
| --- | ---: | ---: | --- |
| Verified tasks/hour | 55% | 35% | Unique passing tasks × 3,600 / elapsed seconds |
| Tail latency | 15% | 10% | 95th percentile seconds from assignment to verified integration |
| Rework | 10% | 10% | Total attempts / verified task |
| Compute cost | 10% | 20% | CPU seconds / verified task |
| Workspace cost | 10% | 25% | Peak extra physical MiB on the host |

Correctness is mandatory. Compute and storage are separate constraints. Memory, provisioning time, contention and operation percentiles diagnose causes. Giving each correlated timing its own weight would count the same delay several times. For live agents report inference spend and human time separately. Do not combine different resource budgets.

## Calculation

Use uncapped Git worktrees as the fixed reference for a cell. Divide candidate goodput by reference goodput. Invert the ratio for each cost. A ratio of 1 means equal performance. Treat changes within 5% of parity as equal for scoring while reporting raw differences. For each profile compute 100 × product of each adjusted ratio raised to its fractional weight. A reference scores 100. The score is an index, not a percentage change in productivity.

The example has 32 verified tasks in 3,600 versus 3,000 seconds. That is 20% more delivery but the candidate uses 50% more disk. Run `python3 score.py examples/illustration.json` to see why the preferred setup changes with priorities. The calculator evaluates a single matched pair. It expects the runner to have already checked eligibility and supplied measured aggregates.

## Decision rule

Show all five paired scores and their median by workload, never a universal league table. Any eligibility failure blocks a winning claim for that cell. A median within five points of 100 is inconclusive. A profile reversal means the recommendation depends on resources. Repeat on a second machine before making a recommendation.

For a product experiment compare against the strongest eligible Git configuration. Advance a speed idea when it improves verified delivery by at least 20% on a second repository at equal budgets. For a cost idea require 20% lower target cost with at most 5% slower delivery. For a safety idea demonstrate that it prevents a reproducible regression and report its overhead. These are proposed investment thresholds. If a simple configuration performs as well, publish it. Investigate a new primitive only after isolating a repeatable system limitation that survives policy changes.
