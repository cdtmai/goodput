# Goodput

**How much more working software reaches `main` when you double the number of coding agents?**

CDTM Applied AI Lab · Research pilot · [Start here](START.md) · [Open work](SPRINT.md) · [Evidence](results/README.md) · [Sunday calls](meetings/README.md)

One agent changes a function to return milliseconds. Another adds a caller that expects seconds. Both changes pass alone. Git merges them cleanly. Together they turn a five-second wait into 5,000 seconds.

That is the kind of failure Goodput measures. We count a requirement once, when it reaches the shared branch, passes the required checks and still works at the end of the run. A retry earns no extra credit.

**Goodput = distinct verified requirements ÷ elapsed seconds**

We also report how many requests failed, how long people waited and what the run cost. A queue that drops the hardest work can look fast.

## Where the project stands

We started with two explanations for why teams struggle with many agents. Version control might struggle to keep up with concurrent writers. Or work might pile up while changes wait to be checked and integrated. Both can happen in the same project.

The current benchmark replays **scripted changes on local Git**. That lets us change one part of the workflow while keeping the edits fixed. The headline question about live agents remains open. We have yet to establish which problem dominates a real project or whether replacing Git would help.

## Join the investigation

You can contribute without attending a call or writing benchmark code. **Our most useful missing example is a real pair of changes that passed alone and failed together.**

| If you have… | Start here | Your first contribution |
| --- | --- | --- |
| A story from a codebase you know | [A · Workloads](teams/A.md) | Describe the two changes, how the failure surfaced and what it cost. [Short form](INCIDENT.md) |
| A machine with Git and Python | [B · Git and verification](teams/B.md) | Repeat a small comparison and share the commands, environment and outcome. A clean run helps too. |
| Experience with Jujutsu or version control | [C · Alternative backends](teams/C.md) | Map how a verified change reaches shared `main`. Identify the first operation that cannot meet the contract. |

[Choose a task and check dependencies](SPRINT.md) · [How to claim it, get help or hand it off](CONTRIBUTING.md)

## Try it locally

From the repository root on Linux or macOS, use Python 3.10+ and Git. No model account, service or Python package installation is needed for this example. [Getting the files and troubleshooting](START.md)

```sh
python3 - <<'PY'
from queue_run import replay
for edits in ("independent", "linked"):
    run = replay("pooled", workers=2, rounds=1, delay=0, kind=edits)
    print(edits, run["verified"], "of 2", sorted(e["status"] for e in run["events"]))
PY
```

Expected output

```text
independent 2 of 2 ['ok', 'ok']
linked 1 of 2 ['ok', 'semantic']
```

The second run caught the seconds-versus-milliseconds error. Either edit can land first. The other has to change before both requirements can coexist. This example checks correctness. Two edits are too few to measure capacity.

## Three results worth challenging

| Observation | What we still need to learn |
| --- | --- |
| [Creating 50 worktrees](FINDINGS.md) failed in 6 of 30 concurrent trials and 0 of 30 serial trials on a 50-file fixture. | Can another host reproduce it? Which file operation failed? |
| [Checking related edits early](PACKING.md) reduced median full checks from 45 to 8. Both policies delivered 28 compatible edits out of 40. | The fixture supplied the dependency and the test. Can a real project discover both cheaply enough? |
| [At 250 requests/s](REVIEW.md), optimistic publication delivered 135 of 200 tasks with 10 workers and 73 with 50. | Both runs allowed four simultaneous checks. How much changes when verification capacity grows too? |

These are local observations. The [evidence index](results/README.md) connects each claim to its data, method and limitations. The [protocol](PROTOCOL.md) defines what makes a comparison fair.

## What happens next

The [two-week sprint](SPRINT.md) runs from 28 December 2026 to 10 January 2027. We will decide whether to improve integration, change workspace management, explore another backend or publish what we learned and stop there.

Sunday working sessions run **17:00–17:30 GMT**. Everyone can listen. Before joining the discussion, read the [latest recap](meetings/2026-12-27.md) and [next agenda](meetings/2027-01-03-agenda.md). Written contributions carry the same weight as work presented live.

[Background reading](SOURCES.md) · [Contributor guide](CONTRIBUTING.md) · [Adapter contract](ADAPTER.md) · [Meeting archive](meetings/README.md)
