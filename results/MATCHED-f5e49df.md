# C6: four more adapters against Git on matched cells (f5e49df, macOS)

**On this host the Git backend delivered verified tasks faster than the Sapling, GitButler, Pijul and Oak adapters in every complete pair.** These are results for each adapter's workflow on tiny repositories with independent edits, not a ranking of the version-control systems.

Verified tasks per second, Git ÷ adapter, over complete pairs:

| Adapter | Complete pairs | Excluding setup: median (range) | Including setup: median (range) | Publication |
| --- | ---: | ---: | ---: | --- |
| [Pijul](../adapters/pijul.py) | 30 of 32 | 3.2 (2.5 to 4.3) | 2.9 (2.4 to 4.1) | Cooperative lock, **weaker** |
| [Oak](../adapters/oak.py) | 15 of 32 (serial queue only) | 3.3 (3.0 to 3.5) | 3.2 (2.9 to 3.5) | Cooperative lock, **weaker** |
| [GitButler](../adapters/gitbutler.py) | 32 of 32 | 7.4 (2.3 to 11.1) | 7.2 (2.3 to 11.0) | Git compare-and-swap on a private ref |
| [Sapling](../adapters/sapling.py) | 31 of 32 | 13.0 (7.8 to 16.8) | 12.1 (7.2 to 16.2) | Git compare-and-swap |

Each adapter is compared only with the Git runs in its own batch. The batches ran one after another, so do not compare adapters with each other by these ratios. [The jj batch](MATCHED-b2d0995.md) ran earlier, on a busier host.

## What ran

`python3 matched.py run OUT --against NAME` for `sapling`, `gitbutler`, `pijul` and `oak`, at commit `f5e49df5e8216902068f938522d55849c06c20cd`, 29 December 2026, from a clean clone. 64 runs per batch: 10 and 20 workers, pooled and cold, serial and batched queue, four seeds, two rounds of independent edits, 0.05 s check delay, 4 verifier slots. macOS 27.2.1 arm64, 12 CPUs, Python 3.12.13, Git 2.55.0.

| Adapter | Program | 1-minute load before a run: range (median) |
| --- | --- | --- |
| Sapling | release 0.2.20261103-145137+6282ac56, its macOS bottle **relinked locally** to Python 3.12 | 2.7 to 8.6 (3.9) |
| GitButler | `but` 0.23.7 from the macOS app | 2.4 to 7.3 (3.4) |
| Pijul | 1.0.0-beta.26, built with `cargo install --locked` | 3.5 to 6.9 (4.4) |
| Oak | 0.109.1 release binary, client and local server | 3.2 to 5.2 (4.0) |

A summary checks rows against its version's plan, so run it from the recorded commit. The archives were committed after that commit: unpack one outside both checkouts and give the old summarizer its path. From the root of a checkout that has the archives:

```sh
git worktree add --detach ../goodput-f5e49df f5e49df5e8216902068f938522d55849c06c20cd
xz -dc results/matched-oak-f5e49df.jsonl.xz > ../matched-oak-f5e49df.jsonl
(cd ../goodput-f5e49df && python3 -B matched.py summary ../matched-oak-f5e49df.jsonl)
git worktree remove ../goodput-f5e49df
```

The other three batches work the same way. That version also prints the operation mapping.

Records: [Sapling](matched-sapling-f5e49df.jsonl.xz) · [GitButler](matched-gitbutler-f5e49df.jsonl.xz) · [Pijul](matched-pijul-f5e49df.jsonl.xz) · [Oak](matched-oak-f5e49df.jsonl.xz)

## Runs that are not in the medians

- **Oak, 16 batched-queue runs: unsupported.** Oak cannot combine unmerged proposals. Nothing was run for those cells.
- **Git, 4 of 128 runs: invalid**, two in the Pijul batch and two in the Oak batch. Each failed while adding worktrees, unable to read a worktree's `commondir`, as in [B2](SETUP-dcfd.md). One of the two in the Oak batch fell in a batched cell that Oak could not run anyway.
- **Sapling, 1 run: invalid.** `sl worktree add` failed because the `git worktree list` it calls could not read a worktree's `commondir`.

A pair with either side missing is left out of both medians, which also hides those failures from them. Every valid run landed every offered task.

## What each adapter's time includes

`matched.py summary` prints the mapping with each table. In short:

- **Sapling:** every `sl` command is a new process that starts its own runtime. Publication is Git's.
- **GitButler:** a reset removes and recreates the worktree. Publication is Git's, on `refs/goodput/main`, because [`but` can move a branch backwards](../docs/gitbutler/MAPPING.md).
- **Pijul:** a reset is a new clone, and commits are copied to a store.
- **Oak:** every publication makes a full clone to check what landed, and a reset is a file copy. The server merge takes [no expected parent](../docs/oak/MAPPING.md).

A different adapter could be faster or slower.

## Limits

- One host, one session per batch, shared with other work. Nobody has reproduced it.
- Independent edits only, so no conflicts were compared. Tiny generated repositories, scripted workers, no remote, no RAM measurement.
- Pijul and Oak results are not equivalent to Git's: their publication does not protect against a writer that bypasses the adapter's lock.
