# Your first hour

No recordings to watch. Run one example, then pick a task.

## 1. Get the code (5 minutes)

You need Python 3.10 or newer and **Git 2.40 or newer**, on Linux or macOS. Nothing else to install. The test suite includes packing tests that use `git merge-tree --merge-base`, which older Git rejects. With Git 2.28 to 2.39, skip the test command and use the serial example in step 2.

```sh
git clone https://github.com/cdtmai/goodput.git && cd goodput
python3 --version && git --version
python3 -m unittest -v
```

Expect `OK`; the jj cases are skipped unless jj is installed. The tests create temporary repositories and need no credentials. To contribute without write access, fork first and clone your fork.

## 2. See a failure that Git does not (5 minutes)

```sh
python3 goodput.py demo
```

One edit changes a unit from seconds to milliseconds. The other adds a caller that expects seconds. Each passes alone and Git combines them cleanly, but a five-second wait becomes 5,000 seconds. The check catches it: the linked row shows `1 of 2`. [Case 001](cases/001-timeout-unit-mismatch/README.md) shows the same failure in five states.

## 3. Watch contention (5 minutes)

```sh
python3 goodput.py bench --agents 10 --overlap hot
```

Ten scripted workers append to the same few files. Under Correctness, check how many tasks were verified. Contention shows failed combinations and attempts per task. Add `--json` for the summary plus the full replay record (every attempt, check and timing); save that when you share a result.

Read two figures with care. Throughput counts every attempt, including retries and rejections, so it can rise while delivery gets worse. Disk per agent is the total disk growth during setup divided by the number of agents, not a measurement of each one.

| Term | Meaning |
| --- | --- |
| Workspace | A worker's private copy of the files |
| Base | The revision a worker started from |
| Queue | Combines and checks changes one group at a time |
| Stale | `main` moved after the change was checked |
| Text conflict | Git cannot combine the edits |
| Semantic conflict | The edits combine, and the result is wrong |

## 4. Pick a task (15 minutes)

| If you have… | Go to |
| --- | --- |
| A real failure to share | [Team A](teams/A.md), or the [short incident form](INCIDENT.md) |
| Interest in Git internals or CI | [Team B](teams/B.md) |
| Experience with another version-control system | [Team C](teams/C.md) |
| Opinions on what counts | [Team D](teams/D.md) |

The [work board](SPRINT.md) shows which tasks are open. To claim one, or to say where this guide lost you, see [contributing](CONTRIBUTING.md). A clear question is a useful contribution.

## If something breaks

| Symptom | What to do |
| --- | --- |
| Python cannot import a local module | Run from the repository root and check the Python version. |
| Git rejects a `merge-tree` option | Record `git --version` and the command. The packing tests need a newer Git. |
| Output says `"valid": false` | Keep the record. It is a result, so do not rank it. |
| A large run strains your machine | Stop, note the load and the limit, and report larger sizes as untested. |

## Background

[20 December notes](meetings/2026-12-20.md) · [27 December notes](meetings/2026-12-27.md) · [Why goodput, and pilot findings](docs/pilot/FINDINGS.md)
