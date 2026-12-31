# C · Can another backend deliver more verified work?

[Work board](../SPRINT.md) · [Backend contract](../ADAPTER.md) · [Landscape](../LANDSCAPE.md) · [Evidence template](../docs/pilot/EVIDENCE.md)

Git, Jujutsu, Pijul, Sapling, GitButler and Oak are registered. Jujutsu, Pijul, Sapling and GitButler each have a first matched run against Git ([jj](../results/MATCHED-b2d0995.md), [the other three](../results/MATCHED-f5e49df.md)). Oak runs through a server and is [reported on its own](../results/MATCHED-f5e49df.md#oak-on-its-own), not compared with Git. None of these runs has been reproduced. Follow each project's own install page.

## Before you start

Run the existing contract on Git:

```sh
python3 -m unittest -v test_contract
python3 -c 'from vcs import BACKENDS; print(sorted(BACKENDS))'
```

Expect `OK` and `['git', 'gitbutler', 'jj', 'oak', 'pijul', 'sapling']`; the challenger cases run only where those programs are installed. A green run says nothing about a system that is not registered and installed.

## Mapping checklist

Open an issue that says how your system does each operation in the [contract](../ADAPTER.md), with its version and storage mode. Write "cannot" where it cannot.

| Operation | Question to answer |
| --- | --- |
| `init_repo`, `snapshot` | What is the canonical `main`, and what names an immutable revision? |
| `create_workspace`, `refresh` | How does a worker get an isolated copy, and how is scratch state discarded? |
| `commit`, `tree` | What identifies the exact content that will be verified? How do unresolved states show up? |
| `assemble` | How are several changes combined on one parent, and how is a conflict reported? |
| `publish` | Can `main` advance only if it still equals the expected parent and the tested content? |
| `audit` | How do you read back the final contents for verification? |

Then add your class in [adapters/](../adapters/), register it in `BACKENDS` in [vcs.py](../vcs.py) and run [test_contract.py](../test_contract.py). Keep scoring, fixtures and queue policy unchanged. Time every export or synchronisation step.

**A publishable finding** is either an adapter that passes the contract plus the tests for unresolved states, or a small reproducible example showing which operation cannot meet it. A documented gap counts.

## C1 Jujutsu

[Install](https://docs.jj-vcs.dev/latest/install-and-setup/) · executable `jj`

The [adapter](../adapters/jj.py) passes the contract, publishing through a Git ref ([mapping](../ADAPTER.md#jujutsu-mapping)); reproduce it on another host or challenge a choice. Use a Git-backed repository first. Conflicts live inside commits, so show that an unresolved commit can never be published. Check how concurrent operations in the operation log affect `publish`.

## C2 Pijul

[Install](https://pijul.org/manual/installing.html) · executable `pijul`

The [adapter](../adapters/pijul.py) uses a cooperative lock because the [mapping](../docs/pijul/MAPPING.md) found no way to publish only if `main` is unchanged; reproduce or challenge that. Pijul records patches, not snapshots. Define what identifies a verified state, and whether applying patches in either order gives the same files. It is not Git-compatible, so time any export.

## C3 GitButler

[Install](https://docs.gitbutler.com/cli-guides/installation) · executable `but`

The [adapter](../adapters/gitbutler.py) passes the contract with one `but` worktree per worker, publishing to a private Git ref ([mapping](../docs/gitbutler/MAPPING.md)); reproduce it, and [the ref race](../docs/gitbutler/ref_race.py), on another host. Parallel branches can share one working directory, which the contract's isolated workspaces do not allow, so that mode is untested. The licence is source-available.

## C4 Sapling

[Install](https://sapling-scm.com/docs/introduction/installation) · executable `sl`

The [adapter](../adapters/sapling.py) passes the contract on a native Git repository ([mapping](../ADAPTER.md#sapling-mapping)); reproduce it on another host. Start with Git-compatible mode. The server and virtual filesystem are not publicly supported, so say what your result does and does not cover. Check that `sl` on your machine is Sapling.

## C5 Oak

[Install](https://github.com/oakdotspace/oak/releases/tag/v0.109.1) · executable `oak`

The [adapter](../adapters/oak.py) passes the contract against a local `oak serve`, within the limits in the [mapping](../docs/oak/MAPPING.md); reproduce it on another host. The open gap is a publication that checks the expected parent on the server. Do not load-test the hosted service.

## C6 Matched comparison

After an adapter passes, run it and Git with the same options. This only works once your engine is registered, so it is shown for Git:

```sh
python3 queue_run.py --engine git --policies batched_queue --batch 4 --workers 10 --rounds 2 --rate 120 --delay 0 --seed 1 --verify-slots 4 --retries 6
```

Both should preserve all 20 independent tasks. Confirm the final contents match before comparing times. Then try larger loads and the [conflict settings](../PROTOCOL.md#conflict-and-load-follow-up). Greedy packing uses Git commands, so compare FIFO on both sides.

**Done when** another contributor can compare landed tasks, setup, disk use, latency, failures and export cost under equal budgets.
