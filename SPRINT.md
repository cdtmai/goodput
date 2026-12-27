# 28 December to 10 January · One team, three tasks

Two or three core builders can do the sprint. A fourth can reproduce a result. No one has been assigned. Claim A, B or C with your availability and first deliverable. With two people, finish A and B first, then pair on C. With three, C can prepare an adapter immediately. Publish no cross-system numbers until it passes the shared landing checks in [the protocol](PROTOCOL.md).

| Task | First contribution | Done when |
| --- | --- | --- |
| A · Workload and evidence | Bring an anonymised incident and replay it with a seeded fixture | We can explain what broke, for whom and which test would detect it. |
| B · Runner and measurement | Repeat the smoke run and isolate any setup failures | A teammate can reproduce a failure or passing range, with timings and disk limits. |
| C · Challenger | Try Jujutsu on two independent changes and a linked pair | The same final-state tests run on both tools, or we document the exact mismatch. |

## Day 1 · Monday 28 December

Pair on one end-to-end run. Agree on the event fields and the outcome that would change a real user's decision. Use one shared branch per change and small pull requests. Bring an incident with approximate repo size, actual simultaneous writers, arrival rate, observed delay or lost work, workaround and acceptable limit. Keep customer names and code private.

Three leads to investigate are disk growth during local builds, competing submissions to a shared branch and a queue of stale changes. Validate each with evidence before describing it as a production incident.

## Day 3 · Wednesday 30 December

Use the [local observations](FINDINGS.md) as a starting point. A brings two anonymised cases or labels synthetic stand-ins. B repeats the setup-only and overlapping controls on another host. Capture a syscall trace on a host that supports tracing, compare with untraced repetitions and redact paths before sharing. C uses [the common interface](ADAPTER.md). Run the independent workload at 10 workers. Step up to 50 and then 100 only within host limits. Compare full clones and worktrees. If a failure appears, reduce it to the smallest case and compare serial workspace creation with concurrent creation. A failed setup is a finding to isolate. A clean local run says nothing about remote locks or terabyte-scale build artifacts.

## Friday 1 January · Asynchronous

Reproduce the [policy comparison](POLICIES.md) and check terminal failures before interpreting rates. Use queue_run.py to separate setup time, worker refresh, queue wait and final drain. Compare the same fixture with and without artificial delay. Record successful landings separately from blocked edits. C demonstrates that an unresolved change cannot earn credit.

## Sunday 3 January · 17:00 GMT

Five minutes per task. Review pooled runs and the Jujutsu equivalence check. If the check fails, show the mismatch and withhold rankings. Show a trace, an anonymised scenario and a comparison or incompatibility. Use the remaining time to decide which failure warrants replication. Choose one challenger first. Add another only if the first uses equivalent verification and the integration loop is stable.

## Week two · 4–10 January

Keep one intervention per comparison. For metadata failures, vary workspace admission. For queueing, test whether the measured policy differences survive a larger workload or real tests. For handoffs, use eight workers and 16 paired tasks, alternating shared versus split ownership across five matched orders. Keep live agents separate and optional.

On 10 January at 17:00 GMT, bring one figure, the command that produced it, negative results and the smallest useful next experiment. Publish the best existing configuration if it meets the need. Otherwise identify the specific missing capability. A new VCS needs evidence that the underlying representation or protocol prevents a simpler solution.
