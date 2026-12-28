# Goodput · What made 1,087 checks go stale?

CDTM Applied AI Lab · 27 December 2026 · Release e2e9

**Four verifier slots could have contributed. The traces do not establish that they caused the drop.** In the 50-worker run at 250 requests/s, 172 failed attempts had already lost their place on main before they asked for a verifier. Giving those attempts an idle verifier at that instant would still have left them checking an obsolete revision.

This is a fresh analysis of the archived 1014 runs. The runner, fixtures and observations are unchanged. Each row is one local Git run with 200 independent requests, four verifier slots, six retries and no added verification delay.

## What the workers waited for

An optimistic worker prepares a change on a snapshot of main. After verification it can publish only if main still points to that snapshot. Someone else can publish first during preparation, while the worker waits, while its check runs or before it publishes.

| Offered/s | Workers | Landed | Stale checks | Already stale before requesting a slot¹ | Slot wait over 1 ms² | Slot wait p99 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 120 | 10 | 138 | 642 | 256 | 245/780 | 42.85 ms |
| 120 | 50 | 74 | 1,055 | 185 | 172/1,129 | 29.61 ms |
| 250 | 10 | 135 | 633 | 225 | 262/768 | 47.69 ms |
| 250 | 50 | 73 | 1,087 | 172 | 182/1,160 | 53.06 ms |

¹ A lower bound. For each failed check, find the successful publication that replaced its expected parent. The runner records that success after it updates main. If the success was recorded before the failed attempt requested a slot, the attempt was already stale. A later timestamp leaves the exact order uncertain.

² All attempts, including successes and retries. At 250/s the share waiting over 1 ms fell from 34.1% to 15.7% as workers increased, even as the tail grew. A slot wait is only one part of the time between reading main and trying to publish. Python schedules threads and serialises publication in this harness. The traces cannot isolate Git lock contention.

**Next control.** At each worker count compare four slots with one per worker. Keep the same workload, host, retry policy and task order. Rotate treatment order across repeated runs. Report completions, stale attempts, wait distributions, checks per landing and elapsed time. A persistent gap would show that extra slots alone did not solve this workload. Other causes would still need isolation.

## Which revision should the quick test inspect?

In 1014, two edits could each pass a cheap test against main and then fail together. The test inspected the published revision before adding the candidate. The next comparison should test the actual proposed combination.

| Treatment | What the cheap test sees |
| --- | --- |
| Current control | Published main and the candidate's declared intent |
| Proposed control | The candidate merged with every edit admitted so far |
| Safety check in both | The exact final group before conditional publication, followed by a final audit |

Start with one real pair that passes separately and fails together. Deliberately omit its dependency edge in one replay. Test both arrival orders. If the combined probe fails, retain the previously accepted prefix and recheck the deferred edit on a fresh base. Independently test withheld cases to detect false positives. Include checkout, build and probe costs. A better snapshot still cannot catch an interaction if the targeted test never exercises it.

The earlier 4.42× ratio compares two median rates on a synthetic fixture with a known unit rule. It is a reference point for a replication, not a target for the team.

## What counts as useful work?

In the six-task replay, publishing an API migration first preserved one task. Publishing the callers first preserved five. Both outcomes passed verification. The experiment identifies **order sensitivity**. It supplies no evidence about which outcome the operator values more.

Declare mandatory requirements, deadlines and priorities before replay. If the migration is mandatory, a five-caller result that omits it is ineligible. If all six are required, both static outcomes fall short. For repair runs, keep the original requirement IDs and count each at most once. Include time and cost for all revisions. Report priority delays and unfinished work so a high aggregate rate cannot hide starvation.

## Reproduce the table

From the repository root, use the existing pool ledger. The success timestamps below are specific to the optimistic, single-change publication path.

```sh
python3 - <<'PY'
from review import rows
from workload import quantile
for run in sorted(rows("pools"), key=lambda r: (r["rate"], r["workers"])):
    if run["policy"] != "optimistic_rebase":
        continue
    replaced = {e["base"]: e["end_s"] for e in run["events"] if e["status"] == "ok"}
    checks = run["checks"]
    stale = [c for c in checks if c["status"] == "stale_main"]
    waits = [c["verifier_wait_ms"] for c in checks]
    early = sum(replaced[c["expected_main"]] <= c["begin_s"] - c["verifier_wait_ms"]/1000
                for c in stale)
    print(run["rate"], run["workers"], run["verified"], len(stale), early,
          sum(w > 1 for w in waits), len(waits), round(quantile(waits, .99), 2))
PY
```
