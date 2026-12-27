# Goodput work board

28 December 2026 – 10 January 2027 · [First hour](START.md) · [How to claim work](CONTRIBUTING.md) · [Next review](meetings/2027-01-03-agenda.md)

**The first priority is a real failure that two contributors can reproduce.** A team of two can start A1 and B1. A third contributor can start C1 independently. A fourth can reproduce someone else's result on another machine or take B2. Occasional contributors can submit examples, challenge a claim or review a pull request.

## What is already done

The repository runs local Git replays, counts verified landings and checks the final branch. The [1014 experiments](PACKING.md) and [e2e9 analysis](REVIEW.md) are the reference. Preserve their raw files. The 23 tests cover the current implementation. They provide no evidence about a backend that has yet to be registered.

## Pick one deliverable

**Open** means you can begin independently. **Waiting** means a specific input is missing. **Later** means keep it off the critical path. Status below reflects the launch snapshot. Check current issues for a claim before starting.

| ID | Status | Deliverable | Input or handoff |
| --- | --- | --- | --- |
| [A1](teams/A.md#a1-find-one-incident) | Open | One anonymised pair of edits that passed separately and failed together | Send the case to A2. A partial report is welcome. |
| [A2](teams/A.md#a2-make-it-repeatable) | Waiting on A1 | A reproducible case with both orders, timing and a required outcome | A second person reproduces it before B3 uses it. |
| [B1](teams/B.md#b1-vary-verification-capacity) | Open | Compare four verification slots with one per worker | Bring paired observations and limits to the review. |
| [B2](teams/B.md#b2-isolate-the-setup-failure) | Open | Reproduce or bound the worktree setup failure on another host | Share a minimal case or a documented passing range. |
| [B3](teams/B.md#b3-check-the-proposed-combination) | Waiting on A2 for a real comparison | Test the combined candidate before full verification | Agree on the design with A now. Wait for A2 before drawing conclusions. |
| [C1](teams/C.md#c1-establish-equivalence) | Open | A Git-backed Jujutsu adapter or a reproducible incompatibility | C2 needs equivalent verified publication. |
| [C2](teams/C.md#c2-run-the-matched-comparison) | Waiting on C1 | A matched Git and Jujutsu comparison | Report unsupported operations alongside results. |
| [B4](teams/B.md#b4-measure-dirty-workspaces) | Later | Actual disk growth from builds, caches and abandoned workspaces | Start if an incident identifies storage as the constraint. |

**Claiming a row.** Search Issues for the ID. Comment on the existing issue or open a task claim. The facilitator links it here and updates the row to **In progress**, **Blocked** with the missing input, **In review** or **Done** with the accepted evidence. If work stops, leave a handoff and reopen the row. No names are assigned by default.

## Checkpoints

| When | What should exist by then |
| --- | --- |
| Wed 30 Dec · asynchronous | Claims, one A1 example, B1 first paired run, B2 host/version and C1 contract notes where staffed. Record anything unclaimed. |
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
