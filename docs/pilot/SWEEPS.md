# Goodput · When does a larger batch hurt?

CDTM Applied AI Lab · 27 December 2026 · Batch 1812

**The same group of 40 edits took 37 checks with a batch limit of four and 41 with a limit of eight.** Both delivered the same number of compatible changes. The larger batches spent more time finding edits that merged cleanly but broke a test.

These are 24 single runs on Linux with Git 2.56.1. The runner used ten reusable worktrees and six retries per task. It counted a task only if the checked change reached main and survived the final audit. We used scripted edits and a synthetic test. The next step is to reproduce the reversal with more task orders and a real test suite.

## Where a conflict is caught matters

Each run offered 40 edits at 120/s with 50 ms added to every verification. Six or twelve pairs were deliberately made to interact. The other edits were independent. The table gives **verified edits per second**, with total checks in parentheses. Batch sizes are upper limits.

| Interaction | Pairs | Landed in each run | Serial | Up to 4 | Up to 8 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Same file boundary | 6 | 40/40 | 13.67 (40) | 34.53 (12) | 36.64 (11) |
| Same file boundary | 12 | 40/40 | 13.08 (40) | 26.18 (16) | 27.89 (15) |
| Incompatible units | 6 | 34/40 | 11.55 (40) | 15.37 (29) | 14.87 (30) |
| Incompatible units | 12 | 28/40 | 10.21 (40) | 10.66 (37) | 9.21 (41) |

**Textual.** Two writers append different entries to the same location. Git can reject the group before a check runs. A writer can retry on the latest revision. With twelve pairs and a cap of eight, 15 assembly attempts failed, including 11 that split a group. All entries eventually landed.

**Semantic.** One edit changes seconds to milliseconds. A second adds a reader that still expects seconds. Git accepts the combination. Only the test catches the error. With twelve pairs and a cap of eight, 17 failed group checks triggered splits. Another 12 checks rejected individual edits. The remaining 12 checks published 28 tasks, the maximum safe count.

Twelve pairs per 40 tasks means 30% of tasks must be withheld in the semantic case. It does not mean 30% of checks fail. The eight-edit policy changed places with serial between the two tested conditions. Two points cannot locate a threshold.

## What the 30/s experiment missed

Here each run offered 200 independent edits and added zero artificial delay. The fixture, Git commands, scheduling, verification and publication still take time. Optimistic retries used jittered exponential backoff. Serial and batched runs landed all 200 in every row. The optimistic column includes its landing count.

| Offered/s | Serial verified/s | Optimistic verified/s (landed) | Up to 4 verified/s | Serial / batched p99 seconds |
| ---: | ---: | ---: | ---: | ---: |
| 30 | 29.81 | 24.60 (190) | 29.93 | 0.084 / 0.068 |
| 60 | 39.21 | 17.14 (140) | 59.13 | 1.755 / 0.099 |
| 120 | 46.45 | 17.78 (139) | 113.49 | 2.610 / 0.121 |
| 250 | 42.98 | 18.91 (137) | 97.56 | 3.796 / 1.238 |

At 120/s, the batched run used 54 checks for 200 landings. At 250/s, it used 51 checks but had 131 tasks outstanding at peak and took 1.24 seconds to drain. A similar check count can hide a much longer wait. The p99 measures arrival to successful publication. It excludes rejected tasks.

## What to test next

Start with pooled Git and a fixed batch limit of four. Repeat against serial and eight using identical incident traces, rotating order and holding verifier capacity constant. Record which option meets the operator’s delivery deadline, storage budget and required publication granularity. Test a second backend under the same conditions. A single pass cannot establish sustained capacity or justify a new controller.

[Load records](../../results/load-1812.jsonl) · [Conflict records](../../results/conflicts-1812.jsonl) · [Commands and definitions](../../PROTOCOL.md) · [Earlier comparison](POLICIES.md)
