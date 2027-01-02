# Goodput work board

28 December 2026 – 10 January 2027 · [First hour](START.md) · [How to claim work](CONTRIBUTING.md) · [Next review](meetings/2027-01-03-agenda.md)

**The first priority is a real failure that two contributors can reproduce.** A team of two can start A1 and B1. A third contributor can start any of C1 to C5 independently. A fourth can reproduce someone else's result on another machine or take B2. Occasional contributors can submit examples, challenge a claim or review a pull request.

## What we want to know

1. At what number of concurrent agents does each version-control system break, and what breaks first?
2. How much verified software lands and stays working on `main` per unit time?

| Dimension | What we record | Current runner |
| --- | --- | --- |
| Throughput | Attempts decided per second | `goodput.py bench` |
| Latency | p50 and p99 time to a decision and to landing | `goodput.py bench` |
| Contention | Conflicts, stale attempts, retries | `text_rejects`, `stale_rejections`, `attempts_per_task` |
| Correctness | No lost writes; final `main` passes | `valid`, `verified` |
| Workspace cost | Time, disk and RAM per agent | Setup time and disk; RAM not measured |

| Scale axis | Target | Runnable today |
| --- | --- | --- |
| Concurrent agents | 10, 100, 1,000 | Up to 100 scripted workers |
| Overlap | Even, hot files | `--kind independent`, `--kind hot` |
| Repository size | About 100 MB, 10 GB or more | Tiny generated repositories only |

Empty cells are untested, not passed. The aim is to compare version-control mechanics and verification or review policy separately, under the same correctness rules and cost accounting. The current runner does not isolate them yet.

## What is already done

[`goodput.py`](goodput.py) runs one cell of the matrix, and [case 001](cases/001-timeout-unit-mismatch/README.md) is a worked failure to copy. The repository runs local Git replays, counts verified landings and checks the final branch. The [packing experiments](docs/pilot/PACKING.md) and [timing analysis](docs/pilot/REVIEW.md) are the reference. Preserve their raw files. The tests cover the current implementation. They provide no evidence about a backend that has yet to be registered.

## Pick one deliverable

**Open** means you can begin independently. **Waiting** means a specific input is missing. **Later** means keep it off the critical path. D2 status is as of 2 January 2027; the other statuses are as of 1 January. Check current issues for a claim before starting.

| ID | Status | Deliverable | Input or handoff |
| --- | --- | --- | --- |
| [A1](teams/A.md#a1-find-one-incident) | Open | One anonymised pair of edits that passed separately and failed together | Send the case to A2. A partial report is welcome. |
| [A2](teams/A.md#a2-make-it-repeatable) | Waiting on A1: no incident filed | A reproducible case with both orders, timing and a required outcome | A second person reproduces it before B3 uses it. |
| [B1](teams/B.md#b1-vary-verification-capacity) | Open: first macOS run inconclusive | Compare four verification slots with one per worker | Done: [64 runs on macOS](results/CAPACITY-dcfd.md). Wanted: checks that cost real time, a quiet host, paired observations. |
| [B2](teams/B.md#b2-isolate-the-setup-failure) | In progress: Linux control pending | Reproduce or bound the worktree setup failure on another host | Done: [macOS, 5 to 50 workers](results/SETUP-dcfd.md). Wanted: a second host, then a trace of the file operations. |
| [B3](teams/B.md#b3-check-the-proposed-combination) | Waiting on A2 for a real comparison | Test the combined candidate before full verification | Agree on the design with A now. Wait for A2 before drawing conclusions. |
| [C1](teams/C.md#c1-jujutsu) | Adapter in; awaiting reproduction | Jujutsu: an adapter that passes the contract, or a documented capability gap | C6 needs one challenger through the contract. |
| [C2](teams/C.md#c2-pijul) | Adapter in; publication gap open | Pijul: an adapter that passes the contract, or a documented capability gap | C6 needs one challenger through the contract. |
| [C3](teams/C.md#c3-gitbutler) | Adapter in; publication gap open | GitButler: an adapter that passes the contract, or a documented capability gap | C6 needs one challenger through the contract. |
| [C4](teams/C.md#c4-sapling) | Adapter in; awaiting reproduction | Sapling: an adapter that passes the contract, or a documented capability gap | C6 needs one challenger through the contract. |
| [C5](teams/C.md#c5-oak) | Adapter in; publication gap open | Oak: an adapter that passes the contract, or a documented capability gap | C6 needs one challenger through the contract. |
| [C6](teams/C.md#c6-matched-comparison) | First runs in for four adapters, and Oak on its own; awaiting reproduction | A matched comparison with Git | Report unsupported operations alongside results. |
| [D1](teams/D.md#d1--write-the-scoring-rule) | [Example rule in](docs/scoring/hot-registry.json); operator limits not agreed | Pass/fail limits for one scenario | Uses a case from Team A, or a synthetic one. |
| [D2](teams/D.md#d2--draw-a-first-scaling-curve) | [First curve in](results/SCALING-5ca1.md); chart and summary independently checked, fresh benchmark rerun pending | A first scaling curve with its raw records | State failed and untested points. |
| [B4](teams/B.md#b4-measure-dirty-workspaces) | Later | Actual disk growth from builds, caches and abandoned workspaces | Start if an incident identifies storage as the constraint. |

**Claiming a row.** Search Issues for the ID. Comment on the existing issue or open a task claim. The facilitator links it here and updates the row to **In progress**, **Blocked** with the missing input, **In review** or **Done** with the accepted evidence. If work stops, leave a handoff and reopen the row. No names are assigned by default.

## Checkpoints

| When | What should exist by then |
| --- | --- |
| Wed 30 Dec · asynchronous | Claims, one A1 example, B1 first paired run, B2 host/version and C1 to C5 contract notes where staffed. Record anything unclaimed. |
| Fri 1 Jan · asynchronous | A2 reproduction or missing input. A and B agree on the operator's deadline, mandatory requirements and test budget. C documents the export boundary. |
| Sun 3 Jan · 17:00 GMT | [Review the evidence](meetings/2027-01-03-agenda.md). Select the one uncertainty most worth resolving in week two. |
| Sun 10 Jan · 17:00 GMT | Decide what to build or publish. Record the evidence, dissent, missing coverage and what would change the decision. |

## How we will decide

First exclude unsafe or incomparable runs. A mandatory migration must land even if delaying it would improve the raw count. Compare remaining choices under the same workload, deadline and resource budget. Show raw counts and delays beside any [weighted analysis](PROTOCOL.md#decide-what-counts-before-comparing).

| Direction | Evidence that would justify a next step |
| --- | --- |
| Integration | A targeted check meets a real delivery constraint after accounting for test cost, rework and rejected useful changes. |
| Workspace management | Admission or cleanup meets a storage or latency limit that a tuned fixed setup misses. |
| Alternative backend | Under equivalent publication and verification, a second backend meets a requirement Git misses. |

Check existing tools against the specific gap before building. Publish a recipe if configuration solves it. If evidence is weak, publish the results and the next decisive experiment. A negative result is a valid outcome.
