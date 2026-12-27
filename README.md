# Goodput

CDTM Applied AI Lab · Concurrent version control and software delivery

**Where does version control break as writers multiply? How much working software survives integration?** We run the same edits through different setups to answer both questions. We have no commitment to replace Git.

## Latest experiment · 1014

[Can a cheap check prevent a failed batch?](PACKING.md) On a synthetic unit mismatch, separating dependent edits and checking against current main reduced median full checks from 45 to eight. All 28 compatible tasks landed. The same study compares 10 and 50 workspaces and shows why arrival order can change the number of surviving edits. Run `python3 review.py` to regenerate the tables.

## When does batching help?

With 12 incompatible pairs among 40 tasks, batches of up to eight fell behind serial integration. Batches of up to four still narrowly led. All three landed the same 28 compatible edits. [Read the load and conflict results](SWEEPS.md) before choosing a default.

## Integration policy experiment

[Read the comparison](POLICIES.md) of serial verification, optimistic retries and batched publication on the same Git backend. The [adapter contract](ADAPTER.md) is the starting point for contributors adding Jujutsu. [Methods and commands](PROTOCOL.md) explain the arrival model, verification costs and counting rules.

## First finding

In a 50-file test, 6 of 30 attempts to create 50 worktrees concurrently failed before any edit. Serial creation had 0 failures in 30 trials. A smaller fixture passed both ways. [Read the evidence, limitations and commands](FINDINGS.md).

## Run a first comparison

Use Python 3.10+, Git and a Linux or macOS development machine. The runner creates local temporary repositories. No model, credentials or network required.

```sh
python3 -m unittest -v
python3 setup_probe.py --workers 10 --matched > setup.jsonl
python3 queue_run.py --modes cold pooled clone > queue.jsonl
python3 bench.py --workers 2 10 > smoke.jsonl
python3 report.py smoke.jsonl
# Optional, with matplotlib installed
python3 report.py smoke.jsonl --plot curves.png
```

Use report.py only with bench.py output. The setup and queue commands emit separate JSONL formats. Start with independent edits. Then compare hot files and linked changes. Read the failure records even when the successful runs look fast.

**What runs today:** full local clones and linked worktrees, seeded edits, three pre-merge verification policies, timings, disk estimates, matched comparisons and optional plots. See the [original smoke check](SMOKE.md) and the [provisioning and queue experiments](FINDINGS.md). These tiny synthetic fixtures expose mechanisms. They cannot establish production capacity, sustained arrival rates or live-agent productivity.

**What comes next:** a real workload description, a second version-control adapter and controlled comparisons of assignment and verification policies. [Protocol](PROTOCOL.md) · [Two-week tasks](SPRINT.md) · [Prior work](SOURCES.md)

## Join us

Sunday 17:00–17:30 GMT. Everyone can listen. Read the [latest recap](meetings/2026-12-27.md) and [sprint](SPRINT.md) before joining the discussion. Claim a task or ask a question in an issue. [Meeting guide](CONTRIBUTING.md) · [Archive](meetings/README.md)
