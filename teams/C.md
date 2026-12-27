# C · Can another backend deliver more verified work?

[Work board](../SPRINT.md) · [Backend contract](../ADAPTER.md) · [Evidence template](../EVIDENCE.md)

Git is the only registered backend. Jujutsu (`jj`) is the first challenger because we want to test a different workflow while retaining a Git publication boundary. There are no Jujutsu performance results yet. Start here if you understand either system's revision and workspace model.

## C1 Establish equivalence

Run the existing contract on Git before changing anything.

```sh
python3 -m unittest -v test_contract
python3 -c 'from vcs import BACKENDS; print(sorted(BACKENDS))'
```

Initially expect two tests and `['git']`. The tests loop over registered backends. A green suite with only Git registered tells us nothing about Jujutsu.

1. Open an issue mapping the [contract](../ADAPTER.md) to a specific Jujutsu version and Git-backed storage mode. Name the authoritative branch or bookmark and the exact point at which other contributors can see the change.
2. Add a separate adapter module and register it under `jj` in [vcs.py](../vcs.py). Keep shared scoring, fixtures and queue policy unchanged. Coordinate registration with B if both touch the same file.
3. Exercise two independent workspaces, a textual conflict, a clean merge with incompatible units, a stale parent, a wrong tree and an unresolved change. Extend [test_contract.py](../test_contract.py) for gaps. Show that failures leave canonical main unchanged and that refreshing a workspace discards its scratch state.
4. Compare final contents and preserved requirements. Different tools can name the same tree differently. Include every required export or synchronisation step inside the timed path.

**Done when** the registration check lists both backends and shared tests plus explicit unresolved-state checks pass, or a small example demonstrates precisely why the contract cannot be met. The second outcome is publishable evidence. It keeps C2 blocked for the affected mode.

## C2 Run the matched comparison

After C1 passes, use [queue_run.py](../queue_run.py) with the same options on each backend. The following command is for the future adapter branch only. It will not work on the launch snapshot.

```sh
for engine in git jj; do
  python3 queue_run.py --engine "$engine" --modes pooled --policies batched_queue \
    --batch 4 --workers 10 --rounds 2 --rate 120 --delay 0 --seed 1 \
    --verify-slots 4 --retries 6 > "first-$engine.jsonl"
done
```

Both should preserve 20 independent tasks. Confirm final content equivalence through the adapter tests before comparing timings. Then try 50 workers × 4 rounds at 120 and 250 requests/s where supported. Separately run the 40-task semantic case with ten workers, four rounds, 120/s, 50 ms delay and 12 incompatible pairs. Use the [same conflict settings](../PROTOCOL.md#batch-1812-follow-up-experiments) on both engines with cap four. Rotate order and preserve seeds.

**Done when** a second contributor can compare landed requirements, setup, disk use, latency, failures and export cost under equal budgets. Keep unsupported modes visible. Greedy packing currently depends on Git commands, so use FIFO on both sides. The archived audit matrices enforce fixed designs. Keep new comparisons separate and include the checks used to validate their rows.
