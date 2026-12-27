# Goodput · 28 December to 10 January

**Bring one real pair of changes that passed separately and failed together.** Can we catch the failure earlier and deliver more required work within the same time and compute budget?

The [1014 experiments](PACKING.md) are the frozen baseline. Read the [trace review](REVIEW.md) before interpreting the optimistic results. Claim A, B or C in an issue or WhatsApp with a first deliverable and availability. All tracks are open. With two contributors, start with A and B and pair on C later.

## Wednesday 30 December · First evidence

| Track | Bring to the checkpoint | Where to start |
| --- | --- | --- |
| A · Real workload | One anonymised incident, two passing edits and their failing combination. Include a real targeted test and full suite timings. | [Incident form](INCIDENT.md), workload.py |
| B · Git and verification | Paired runs varying verifier capacity. Capture a local trace of the 50-worktree setup error where possible. Keep an untraced control. | [Methods](PROTOCOL.md), setup_probe.py, queue_run.py |
| C · Jujutsu | A registered Git-backed adapter or a reproducible contract mismatch. Include workspace isolation, wrong-tree rejection and stale publication. | [Adapter](ADAPTER.md), vcs.py, test_contract.py |

Record host limits, versions and redacted errors. If the setup error recurs, reduce it to a minimal example. A passing run or a trace that misses the relevant file access leaves the cause open.

## Friday 1 January · Asynchronous check

A and B agree on the operator's mandatory requirements, deadlines and acceptable cost before comparing policies. Repeat both arrival orders and vary whether the dependency edge is visible. C confirms that unresolved changes receive no credit and that required export time is included.

## Sunday 3 January · 17:00–17:30 GMT

Post evidence by Saturday at 17:00 GMT. Allow five minutes per track. Bring one result, a reproduction command and a decision or blocker. Follow the [meeting guide](CONTRIBUTING.md).

- **A and B** compare pooled Git with FIFO batches of four, the existing main-based probe and a probe on the accumulated candidate tree. Include false rejections, missed interactions, total probe cost and final correctness. Show whether additional verifier slots changed the outcome.
- **C** compares only after the shared checks pass. Use identical FIFO batches of four on both backends, 50 workspaces where supported, 120 and 250 requests/s with no artificial delay and a separate 50 ms conflict replay. Report unsupported modes explicitly.

## Sunday 10 January · Decision at 17:00 GMT

| Direction | Evidence that would justify building |
| --- | --- |
| Integration | A targeted check beats the fixed baseline on a real incident after accounting for its cost and any rejected useful work. |
| Workspace management | A change in admission, cleanup or storage meets an operator limit that a tuned fixed setup misses. Include dirty build artifacts. |
| Alternative backend | With equivalent publication and verification, a second backend meets a requirement Git misses. |

Publish a recipe if existing tools solve the problem. Check Mergify, Trunk Merge, Graphite and Aviator against any remaining gap before proposing a product. If evidence is inconclusive, publish the benchmark, its limitations and the next decisive experiment.
