# Goodput

**How much more working software reaches main when we double the number of coding agents?**

CDTM Applied AI Lab · 28 December 2026 to 10 January 2027 · First sprint

One worker changes a timeout API from seconds to milliseconds. Another adds a caller that expects seconds. Git merges both files cleanly. A five-second wait becomes 83 minutes and 20 seconds. A benchmark that counts only successful merges would reward both changes.

Goodput counts distinct requirements that still pass on the integrated revision per elapsed hour. Our first experiment uses scripts to isolate infrastructure effects. It cannot establish how productive real coding agents are.

## Start here

1. Read the [latest notes](meetings/2026-12-27.md) and [next agenda](meetings/2027-01-03.md).
2. Pick a [two-week task](SPRINT.md). First-time contributors can also review a test or reproduce a result.
3. Read the [meeting guide](CONTRIBUTING.md). Our Sunday call runs from 17:00 to 17:30 GMT, year-round. Anyone can listen.

## Two questions, one experiment

| Question | Comparison | Evidence we need |
| --- | --- | --- |
| Where does each version-control system first struggle? | Tuned Git and one runnable alternative under matching conditions | The last load that works, the first that fails and a replay of the failure |
| Does a different way of organising work help? | Clones, worktrees, a concurrency cap and task assignment on Git | Verified tasks per hour, regressions and resources per task |

We keep the tests and integration policy fixed when comparing systems. Then we vary policy on one system. Otherwise we risk crediting a version-control tool for the effect of a different review process.

We could end up recommending a configuration, combining existing tools, building an integration layer or investigating a new version-control primitive. A well-supported decision to build nothing is a useful result.

## Run the scoring example

Python 3.10+ with no external dependencies. All example numbers are fictional.

```sh
python3 score.py examples/illustration.json
python3 -m unittest -v
```

[Protocol](PROTOCOL.md) · [Scoring rules](SCORING.md) · [Meeting archive](meetings/README.md) · [Evidence and reading](SOURCES.md)

This repository contains the sprint plan, a working score calculator and its tests. The workload runner and measured results are sprint deliverables.
