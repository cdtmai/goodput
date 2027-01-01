# D · Scoring, boundary conditions and scaling curves

[Work board](../SPRINT.md) · [Measurement protocol](../PROTOCOL.md) · [Landscape](../LANDSCAPE.md)

**When is one result better than another?** Settle that before comparing numbers. No version-control expertise is needed.

## Boundary conditions

A run that breaks any of these is disqualified, however fast it was.

| Condition | How the current runner checks it |
| --- | --- |
| No acknowledged write is lost | The final check looks for every credited change. A missing one marks the run invalid. |
| `main` passes its tests | Each candidate is verified before publication, and the final head is audited again. |
| Only the tested tree is published | Publication requires the expected parent and the tested content. |
| Cost is reported | Time, checks, attempts and disk growth are recorded. RAM and money are not yet. |

## Weighting

There is no agreed weighting. Show the raw values for every dimension first. If a team wants a weighted score, publish the weights before the run, label the score as one view, and show how the ranking changes under different weights. A weight can never offset a broken boundary condition. See [deciding what counts](../PROTOCOL.md#decide-what-counts-before-comparing).

## Keep the version-control system and the policy apart

A backend that runs fewer or weaker checks is not faster. Change one of these at a time and hold the other fixed:

- **Mechanics:** how workspaces are created, how changes are recorded and combined, how `main` advances.
- **Policy:** what is verified, in what order, how many checks run at once, who reviews.

## D1 · Write the scoring rule

Propose pass/fail limits for one scenario from Team A: a deadline, a mandatory change and a budget. **Done when** a second person applies the rule to the same records and reaches the same verdict.

### A worked rule: hot registry

[hot-registry.json](../docs/scoring/hot-registry.json) is a proposal for the [hot registry scenario](A.md#scenarios-to-look-for), with 10 workers and 20 tasks. A run passes only if it is valid, the sum of workspace setup time (`setup_s`) and task 0’s event-clock end time (`end_s`) is at most 5 seconds, and checking candidates takes at most 3 seconds in total. This sum excludes the gap after setup and before the event clock starts, including the post-setup storage scan and runner initialization; it is not a wall-clock deadline from setup start. The final audit is not counted, and records with smoke probes or other non-default controls are outside the rule. A backend with weaker guarantees than Git's can pass; the command prints what is weaker. To apply it to saved records:

```sh
python3 score.py docs/scoring/hot-registry.json results/matched-hot-jj-04deac9.jsonl.xz
```

These limits are illustrative. They were chosen after the records existed, and no operator asked for them, so a verdict shows how the rule works and does not rank backends. Agree real limits before the next run. An invalid run marked `unsupported` is counted as `unsupported`; other invalid runs are `disqualified`, including host errors and broken boundary conditions.

## D2 · Draw a first scaling curve

Run one policy at several worker counts with the same total number of tasks. This small example uses 2, 10 and 20 workers.

```sh
out=$(mktemp -d)
for w in 2 10 20; do
  python3 queue_run.py --workers "$w" --rounds "$((40/w))" --policies batched_queue --seed 1 > "$out/w$w.jsonl"
done
python3 -c 'import json,sys
for f in sys.argv[1:]:
    r=json.load(open(f))
    if not r["valid"]: print(r["workers"], "FAILED", r["error"]); continue
    print(r["workers"], r["verified"], round(r["active_tasks_s"],2), r["land_p99_s"] and round(r["land_p99_s"],2))' "$out"/w*.jsonl
```

Each line shows workers, verified tasks, verified tasks per second and p99 seconds to land. A run that failed shows `FAILED` with its error. Keep it in the results. Repeat with at least three seeds before plotting. **Done when** another person can regenerate the plot from saved records, with failed and untested points visible. The runner accepts at most 100 workers, so a 1,000-worker point needs new work and a suitable host.
