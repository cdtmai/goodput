# C2 Pijul: contract mapping

[Team C](../../teams/C.md#c2-pijul) · [Backend contract](../../ADAPTER.md)

**Finding: Pijul 1.0.0-beta.26 offers no way we found to advance `main` only if it still has the expected value.** There are no timing results. The [adapter](../../adapters/pijul.py) works around the gap with a cooperative lock, which is weaker than what the contract asks ([what that means](../../ADAPTER.md#pijul-mapping)). Observed once on macOS (arm64), on a two-file repository.

Reproduce it with [probe.py](probe.py): `PIJUL_BIN=/path/to/pijul python3 docs/pijul/probe.py`. It was built with `cargo install pijul --version 1.0.0-beta.26 --locked`.

| Contract operation | Pijul mapping | Basis |
| --- | --- | --- |
| `init_repo`, `snapshot` | `init`, `add`, `record`. `log --state` names the channel's state. | Observed |
| `create_workspace` | A `clone` per worker, a full repository rather than a shared workspace. | Observed |
| `refresh` | `reset` alone is not enough: it keeps untracked files and recorded local changes. A fresh clone per attempt, or removing both, is needed. | Observed; the alternatives are untested |
| `commit` | `record`, which signs with an SSH key from an agent. | Observed |
| `tree` | The state identifier. Two disjoint changes gave the same state in either order. | Observed for that one case |
| `assemble` | `pull` the changes. A conflict still exits 0, so the adapter must read `--json` output. | Observed |
| `publish` | **Gap.** Applying a change takes no expected state: a change made against an older state is merged on top, so `main` becomes a combination nobody verified. | Observed; the help of `apply`, `pull` and `push` shows no such option |
| `audit` | Compare the channel state and the files. | Untested |

## What would close the gap

- A lock around publication would exclude only writers that take it. That is weaker than the guarantee the Git and Jujutsu backends give, so its results could not be compared as equivalent.
- Publishing to a Git ref would give the same compare-and-swap, but Pijul is not Git-compatible. The export would have to be built and timed. `pijul git` imports from Git; we did not find an export.
- A server or hook that checks the expected state may exist. We did not test remotes or hooks. If you know one, this is the place to challenge the finding.
