# Goodput

Two questions about many coding agents working on one codebase:

1. **Across real version-control systems, at how many concurrent agents (10, 100, 1,000) does each one break, and what breaks first?**
2. **How much verified software lands and stays working on `main` per unit of time?** We call that goodput.

A [CDTM Applied AI Lab](https://github.com/cdtmai) project. [Start here](START.md) · [Open tasks](SPRINT.md) · [Landscape](LANDSCAPE.md) · [Meeting notes](meetings/README.md)

**Status:** the runner replays scripted edits on local Git with up to 100 workers. No other system has been benchmarked, and no live agents have been run.

## Quickstart

Python 3.10 or newer and **Git 2.40 or newer**, on Linux or macOS. Nothing else to install. The test suite includes packing tests that use `git merge-tree --merge-base`, which older Git rejects. With Git 2.28 to 2.39 you can still run the `queue_run.py` example below, which uses the serial queue.

```sh
git clone https://github.com/cdtmai/goodput.git && cd goodput
python3 goodput.py demo
python3 goodput.py bench --engine git --agents 10 --overlap hot
```

The demo makes two edits that each pass alone and fail together: one switches to milliseconds, the other expects seconds. Only one of the two lands. The benchmark runs ten scripted workers against the same few files and prints each dimension. `python3 goodput.py doctor` lists which other tools you have installed.

## The systems

| System | Kind | Where it stands here |
| --- | --- | --- |
| Git worktrees and merge queues | Open source; hosted queues | Runnable baseline (the queue is our own local replay) |
| Jujutsu | Open source | Open task C1 |
| Pijul | Open source | Open task C2 |
| GitButler | Source-available | Open task C3 |
| Sapling | Open source | Open task C4 |
| Oak | Open source and hosted | Open task C5 |
| Anthropic Scion | Internal | Reference design, not runnable |
| Cursor Origin | Hosted forge | Reference design, not in local runs |
| Cursor agent-swarm VCS | Unreleased | Reference design, not runnable |

Links, trade-offs, coordination layers and existing benchmarks are in [LANDSCAPE.md](LANDSCAPE.md).

## What we measure

**Goodput = distinct verified tasks on the final `main` ÷ elapsed seconds.** A retry earns no extra credit.

| Dimension | Question |
| --- | --- |
| Throughput | How many attempts, including retries and rejections, are decided per second? |
| Latency | p50 and p99 to a decision and to landing |
| Contention | How many conflicts, stale attempts and retries? |
| Correctness | Was any accepted write lost? Does final `main` pass? |
| Workspace cost | Time, disk and RAM per agent |

| Matrix axis | Values wanted | Runnable today |
| --- | --- | --- |
| Concurrent agents | 10, 100, 1,000 | Up to 100 scripted workers |
| Overlap | Even, hot files | Both |
| Repository size | About 100 MB, 10 GB or more | Tiny generated repositories only |

RAM is not measured yet. Disk per agent is setup growth divided by the number of agents. Higher throughput can mean more rework, so read it beside goodput. Untested cells are unknown, not passed.

**We intend to compare two things separately:** version-control mechanics (workspaces, combining changes, advancing `main`) and verification or review policy (what is checked, when, by whom). The current runner does not isolate them yet: its policies are complete Git implementations, and no other backend is registered. Any comparison must use the same correctness rules and count the cost. A system that skips checks is not faster.

## Join a team

| Team | Question | You need | First task |
| --- | --- | --- | --- |
| [A · Workloads](teams/A.md) | Which failures matter in real work? | A story from a codebase | Describe two changes that passed alone and failed together |
| [B · Git baselines](teams/B.md) | What do workspaces and queues cost? | Git and Python | Compare worktrees, clones and pools |
| [C · Other backends](teams/C.md) | Can another system deliver more? | Curiosity about jj, Pijul, GitButler, Sapling or Oak | Map one system to the contract |
| [D · Scoring and scaling](teams/D.md) | When is one result better? | Care for measurement | Write a pass/fail rule or draw a scaling curve |

Sunday working sessions run **17:00 to 17:30 GMT**. Anyone can listen, and written contributions count the same. See [how to contribute](CONTRIBUTING.md).

## Early observations

Local Git only, from the [pilot reports](docs/pilot/FINDINGS.md) and [raw records](results/README.md). Treat them as leads to reproduce.

- Creating 50 worktrees at once failed in 6 of 30 trials on Linux; one at a time failed in none.
- On a synthetic unit mismatch, [checking related edits early](docs/pilot/PACKING.md) cut median full checks from 45 to 8.
- [With four verification slots](docs/pilot/REVIEW.md) at 250 requests per second, the optimistic policy (`optimistic_rebase`) landed 135 of 200 tasks with 10 workers and 73 with 50. The serial and batched policies landed all 200 at both sizes.

[Protocol](PROTOCOL.md) · [Adapter contract](ADAPTER.md) · [Report an incident](INCIDENT.md) · [Licence](LICENSE)
