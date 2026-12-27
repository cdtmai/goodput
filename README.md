# Goodput

CDTM Applied AI Lab · Concurrent version control and software delivery

**Where does version control break as writers multiply? How much working software survives integration?** We run the same edits through different setups to answer both questions. We have no commitment to replace Git.

## Join the two-week sprint

Start with the [three open tasks](SPRINT.md). The first checkpoint is 30 December. One useful contribution is a pair of changes that passed alone but failed together. [Share an anonymised incident](INCIDENT.md).

## What we know

- [Why did optimistic checks go stale?](REVIEW.md) With 50 workers at 250 requests/s, at least 172 rejected attempts were already stale before asking for a verifier. The effect of adding slots remains open.
- [Can a cheap check prevent a failed batch?](PACKING.md) Separating known dependencies and checking against main reduced median full checks from 45 to eight on a synthetic unit mismatch. All 28 compatible tasks landed. Run `python3 review.py` to regenerate the 1014 tables.
- [When does batching help?](SWEEPS.md) Larger batches lost their advantage when incompatible edits triggered repeated tests. See the [original policy comparison](POLICIES.md).
- [Can workspace setup fail before an edit?](FINDINGS.md) Six of 30 trials failed when creating 50 worktrees concurrently on a 50-file fixture. All 30 serial trials succeeded.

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
