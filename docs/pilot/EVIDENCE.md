# Reporting a result

Use the short update for an early observation. Use the rest when a claim could change the project direction. Copy this into an issue or a new report. Delete instructions that do not apply.

> **Task and question** — What did you test?
> **Observation** — What happened, including failures?
> **Evidence** — Where are the command and redacted output?
> **Next step** — What should someone else reproduce, decide or help with?

## Before the run

- Name the incident, required outcome, deadline and budget. State a result that would change your mind.
- Record the repository commit, local changes, backend, tool versions, OS, CPU, memory, filesystem, free space and cache state. Keep identifiers and machine paths private.
- Identify the baseline, the one factor you will change and what stays fixed. Include workers, verifier slots, task count, offered rate, batch cap, delay, retries, seeds, repetitions and order where applicable.
- Say which clock you use. Active time includes release spacing, retries, drain and the audit. Inclusive time also includes setup. Keep simulated delay separate from real test time.

## Evidence

Paste exact commands from a clean checkout. Link the input and all redacted records, including failed cells. Use one row per run before summarising.

| Run and seed | Changed factor | Offered | Verified | Blocked or lost | Elapsed s | Checks | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| Control | | | | | | | |
| Treatment | | | | | | | |

Report required outcomes separately. Add relevant latencies with units and sample counts. If a metric is unavailable, mark it unknown. Show failures by stage. Check setup trial errors, queue validity and final-state audit separately. A safe rejection earns no credit. A lost acknowledged write, invalid final tree or skipped required check disqualifies the run.

## Interpretation and handoff

What does this result rule out? What else could explain it? Which host limits or missing cases matter? Include a contrary result if one occurred. State who reproduced the result, or mark independent replication pending. Link the task waiting on this work.

For a publication-sized comparison, follow the [protocol](../../PROTOCOL.md). For a first contribution, a single documented failure is enough to open the conversation.
