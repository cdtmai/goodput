# B · Locate the delay or failure

[Work board](../SPRINT.md) · [Measurement protocol](../PROTOCOL.md) · [Evidence template](../docs/pilot/EVIDENCE.md)

Choose B1 for a measurement exercise or B2 for Git internals. B3 needs integration and testing experience. Different people can own these tasks. Share the command, environment and unexpected outcomes even if you cannot finish the full sweep.

## Start with workspace cost

Compare how workers get their copies: new worktrees (`cold`), worktrees created ahead of time (`pooled`), full clones (`clone`) and copy-on-write copies (`reflink`).

```sh
python3 queue_run.py --modes cold pooled clone reflink --workers 4 --rounds 1
```

This prints one JSON record per mode. Compare `setup_s` and `setup_delta_bytes`. A mode your machine cannot run reports `valid: false` with the reason. The runner measures time and disk, **not RAM**.

Keep two causes apart: errors or waits while Git creates and locks workspaces (B2), and waits for verification, which depend on policy and the number of verifier slots (B1).

## B1 Vary verification capacity

[The earlier runs](../docs/pilot/REVIEW.md) changed workers while keeping four verifier slots. We need the opposite comparison at each fixed worker count. No implementation change is needed.

Start with this small pair. It tests the procedure with 20 requests. It is too short for a capacity claim.

```sh
out=$(mktemp -d)
for v in 4 10; do
  python3 queue_run.py --modes pooled --policies optimistic_rebase \
    --workers 10 --rounds 2 --verify-slots "$v" --rate 120 \
    --delay 0 --retries 6 --backoff-ms 5 --seed 1 > "$out/v$v.jsonl"
done
python3 -c 'import json,sys
for f in sys.argv[1:]:
    r=json.load(open(f))
    print(r.get("error") or (r["verify_slots"], "slots", r["verified"], "of 20 landed", r["stale_rejections"], "stale checks"))' "$out"/v*.jsonl
echo "$out"
```

Expect two summaries. Counts vary. Inspect every error before interpreting the rates. For the actual comparison follow the [200-request matrix](../PROTOCOL.md#vary-verifier-capacity). Keep the host, request stream, retry budget and seed matched. Reverse the order on alternate runs. Preserve setup time and compare admission, verifier waits, stale attempts, completions and checks per landing. More verifier slots do not create extra CPU cores.

**Done when** a reviewer can match runs differing only in verifier capacity and see which failures remain. Report limits on host resources. A persistent gap alone cannot identify a Git bottleneck.

## B2 Isolate the setup failure

Read the [original observation](../docs/pilot/FINDINGS.md). Start on a second host with a small setup-only control.

```sh
python3 setup_probe.py --workers 10 --matched --repeats 1 > setup-small.jsonl
```

Expect two records, one serial and one concurrent. Count trials with a nonempty `errors` array. Each trial can contain many messages from the same failure. If the host can support 50 workers, repeat with 50 and the original 30 paired repetitions. Keep setup-only and immediate-edit trials separate.

If an error appears, narrow the worker count and preserve the minimal command. Record Git, OS, filesystem and resource limits. Use a host that permits tracing, keep an untraced control and redact machine paths. The [Git adapter](../vcs.py) strips inherited `GIT_*` variables. Setting `GIT_TRACE2` in a shell alone will not instrument its subprocesses. Use a separate minimal reproduction or document an instrumented branch. A Git event trace may miss the exact file operations.

**Done when** another person can repeat your failure or see the tested range and uncertainty. A plausible explanation for `commondir` remains a hypothesis until the relevant operations are observed.

## B3 Check the proposed combination

A supplies the case and independent full test. B owns [packing.py](../packing.py) and [queue_run.py](../queue_run.py). Keep the current policy available as a control. The `--probe prefix` switch tests a prospective tree for the scripted linked fixture; it does not yet support an arbitrary real case.

Compare pooled FIFO with a cap of four, the current probe against published main, and the proposed probe against the growing batch plus the new edit. Match caps and targets when isolating probe placement. Include a missing dependency edge and a harmless shared dependency. Run both orders. See [the design](../PROTOCOL.md#probe-the-prospective-tree).

**Done when** reviewers can inspect the actual trees tested, false rejections, missed failures, elapsed time including materialisation, and final publication checks. Test that a rejected edit leaves the accepted prefix intact. Hold product claims until the real case is available.

## B4 Measure dirty workspaces

Current disk snapshots omit peak build growth. If a contributor reports storage pressure, reproduce the build in isolated disposable directories. Separate source, metadata and cache usage. Record peak, after-build and after-cleanup bytes and filesystem sharing. Stop before the host runs short of space. Never clean someone else's worktrees. Compare with the operator's limit and link the incident.
