# Goodput

CDTM Applied AI Lab · Concurrent version control and software delivery

**Where does version control break as writers multiply? How much working software survives integration?** We run the same edits through different setups to answer both questions. We have no commitment to replace Git.

## Run a first comparison

Use Python 3.10+, Git and a Linux or macOS development machine. The runner creates local temporary repositories. No model, credentials or network required.

```sh
python3 -m unittest -v
python3 bench.py --workers 2 10 > smoke.jsonl
python3 report.py smoke.jsonl
# Optional, with matplotlib installed
python3 report.py smoke.jsonl --plot curves.png
```

Each JSON line is one burst. Start with independent edits. Then compare hot files and linked changes. Read the failure records even when the successful runs look fast.

**What runs today:** full local clones and linked worktrees, seeded edits, serial pre-merge verification, timings, disk estimates, matched comparisons and optional plots. See the [smoke check](SMOKE.md). These tiny synthetic fixtures expose mechanisms. They cannot establish production capacity, sustained arrival rates or live-agent productivity.

**What comes next:** a real workload description, a second version-control adapter and controlled comparisons of assignment and verification policies. [Protocol](PROTOCOL.md) · [Two-week tasks](SPRINT.md) · [Prior work](SOURCES.md)

## Join us

Sunday 17:00–17:30 GMT. Everyone can listen. Read the [latest recap](meetings/2026-12-27.md) and [sprint](SPRINT.md) before joining the discussion. Claim a task or ask a question in an issue. [Meeting guide](CONTRIBUTING.md) · [Archive](meetings/README.md)
