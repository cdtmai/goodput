# Goodput

Two questions about many coding agents working on one codebase:

1. **Across real version-control systems, at how many concurrent agents (10, 100, 1,000) does each one break, and what breaks first?**
2. **How much verified software lands and stays working on `main` per unit of time?** We call that goodput.

A [CDTM Applied AI Lab](https://github.com/cdtmai) project.

## Find your way in 60 seconds

| You want to… | Go to |
| --- | --- |
| See what we know so far | [Where we stand](#where-we-stand), below |
| See what changed | [CHANGELOG.md](CHANGELOG.md) |
| Run something | [Quickstart](#quickstart) |
| Pick a task | [Work board](SPRINT.md) · [First hour](START.md) |
| Check a number | [Evidence index](results/README.md) |
| Compare systems | [Landscape](LANDSCAPE.md) |
| Join the Sunday session | [Meeting notes](meetings/README.md) |

## Where we stand

As of 1 January 2027. Everything measured so far uses **scripted edits in local repositories**, with Git and with adapters for five other systems and the Enroute server, some of which publish through Git or with a weaker guarantee. No live agents have been run. Four of the five have been timed against Git, Oak, which runs through a server, only on its own, and Enroute has been [compared with the `git-http` control](results/MATCHED-forge-d59752d.md) only; all on one macOS host, and nobody has reproduced it.

| Question | Status | What we found | Still open | Evidence |
| --- | --- | --- | --- | --- |
| Where does workspace setup break? | **Observed** on one macOS host | Adding worktrees one at a time: 0 of 300 trials failed. Concurrently: failures at every tested level from 5 to 50 workers, reaching 15 and 17 of 30 trials at 50. | Cause; a Linux control; other hosts | [Note](results/SETUP-dcfd.md) |
| Do more verifier slots land more work? | **Inconclusive** | No answer from 62 valid runs with 1 to 20 slots on a busy host, with checks that add no delay. | A repeat with slower checks on a quiet host | [Note](results/CAPACITY-dcfd.md) |
| Which failures matter in real work? | **Open** | One synthetic example, no real incident yet. | [Share one](INCIDENT.md) | [Case 001](cases/001-timeout-unit-mismatch/README.md) |
| Do more workers land more work? | **Observed** on one shared macOS host | From 10 to 100 workers the Git, jj and Sapling adapters landed verified tasks at about the same rate or slower, while p99 time to land grew. One integrator, batches of four, independent edits. | Larger batches; a quiet host; conflicting edits | [Note](results/SCALING-5ca1.md) |
| Can another system do better than Git? | **Open**; matched runs on one host | With 10 and 20 workers and independent edits, the Git backend delivered verified tasks faster than each of four adapters in every complete pair ([jj](results/MATCHED-b2d0995.md), [Sapling, GitButler and Pijul](results/MATCHED-f5e49df.md)). That compares these adapters, not the tools, and Pijul publishes with a weaker guarantee. With conflicting edits Git was also faster than four adapters in every complete pair, and neither side landed every task ([note](results/MATCHED-hot-04deac9.md)). Oak is not compared: it runs through a server. | A quiet host; reproduction | [Team C](teams/C.md) |

![Share of trials in which concurrent git worktree add failed, by worker count](results/charts/b2-worktree-setup-failures.png)

![Verified tasks by number of verifier slots, for 10 and 20 workers; inconclusive](results/charts/b1-verifier-capacity-goodput.png)

![Which systems, scales and dimensions have been measured](results/charts/benchmark-progress-matrix.png)

![Verified tasks per second of the Git backend relative to each of four adapters, in matched pairs](results/charts/c6-matched-adapter-ratios.png)

Charts are computed from the committed records by [charts.py](charts.py). In the progress matrix, pilot cells come from a few early runs whose correctness check was weaker than the current one ([protocol](PROTOCOL.md)).

## Quickstart

Python 3.10 or newer and **Git 2.40 or newer**, on Linux or macOS. Nothing else to install. The test suite includes packing tests that use `git merge-tree --merge-base`, which older Git rejects. With Git 2.28 to 2.39 you can still run `python3 goodput.py demo` below, which uses the serial queue.

```sh
git clone https://github.com/cdtmai/goodput.git && cd goodput
python3 goodput.py demo
python3 goodput.py bench --engine git --agents 10 --overlap hot
```

The demo makes two edits that each pass alone and fail together: one switches to milliseconds, the other expects seconds. Only one of the two lands. The benchmark runs ten scripted workers against the same few files and prints each dimension. `python3 goodput.py doctor` lists which other tools you have installed.

### Run another backend

`bench` takes `--engine`. Git is the default. Each of the others needs its own tool, found on `PATH` or through the variable below, and gets the same scripted workers and checks.

| `--engine` | Needs | Point to it with | Version tested in CI | How it maps to the contract |
| --- | --- | --- | --- | --- |
| `git` | Git | `PATH` | The CI runner's Git | [Adapter contract](ADAPTER.md) |
| `jj` | Jujutsu and Git | `JJ_BIN` | 0.48.0 | [Adapter](adapters/jj.py) |
| `pijul` | Pijul | `PIJUL_BIN` | 1.0.0-beta.26 | [Mapping](docs/pijul/MAPPING.md) |
| `sapling` | Sapling and Git | `SL_BIN` | 0.2.20261103-145137 | [Adapter](adapters/sapling.py) |
| `gitbutler` | GitButler's `but` and Git | `BUT_BIN` (the file must be named `but`) | 0.23.7 | [Mapping](docs/gitbutler/MAPPING.md) |
| `oak` | Oak | `OAK_BIN` | 0.109.1 | [Mapping](docs/oak/MAPPING.md) |
| `enroute` | Enroute and Git | `ENROUTE_BIN` | 0.4.2 | [Contract](ADAPTER.md#venue-classes) |

```sh
python3 goodput.py bench --engine jj --agents 10 --overlap hot
```

Some adapters give a weaker publish guarantee than Git; their output says so in `WARNING` lines. A single `bench` run is a smoke test, not a comparison.

## The systems

| System | Kind | Where it stands here |
| --- | --- | --- |
| Git worktrees and merge queues | Open source; hosted queues | Runnable baseline (the queue is our own local replay) |
| Jujutsu | Open source | [Adapter](adapters/jj.py); [matched run](results/MATCHED-b2d0995.md) |
| Pijul | Open source | [Adapter](adapters/pijul.py) with a [weaker publish guarantee](docs/pijul/MAPPING.md); [matched run](results/MATCHED-f5e49df.md) |
| GitButler | Source-available | [Adapter](adapters/gitbutler.py), [publishes to a private ref](docs/gitbutler/MAPPING.md); [matched run](results/MATCHED-f5e49df.md) |
| Sapling | Open source | [Adapter](adapters/sapling.py), Git-compatible mode; [matched run](results/MATCHED-f5e49df.md) |
| Oak | Open source and hosted | [Adapter](adapters/oak.py) for a local `oak serve`, with a [weaker publish guarantee](docs/oak/MAPPING.md); [its own runs](results/MATCHED-f5e49df.md#oak-on-its-own), not compared with Git |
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

**We intend to compare two things separately:** version-control mechanics (workspaces, combining changes, advancing `main`) and verification or review policy (what is checked, when, by whom). The runner applies the same queue policies (`--policy`) to every registered backend, so either can be varied with the other held fixed. The adapters' publish guarantees still differ; each run records them under `limits`. Any comparison must use the same correctness rules and count the cost. A system that skips checks is not faster.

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
