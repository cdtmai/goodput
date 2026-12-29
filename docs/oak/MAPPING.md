# Oak mapping

[Adapter](../../adapters/oak.py) · [Tests](../../test_oak.py) · [Backend contract](../../ADAPTER.md) · [Server source probe](LOCAL-SERVER.md)

The adapter runs the `oak` 0.109.1 release binary as both client and local server (`oak serve`, SQLite, no accounts). Put it on PATH or set OAK_BIN. Modes are `cold`, `pooled`, `worktree` and `serial-setup`; `clone` and `reflink` are unsupported.

Release binaries: [oakdotspace/oak v0.109.1](https://github.com/oakdotspace/oak/releases/tag/v0.109.1). SHA-256:

| Asset | SHA-256 |
| --- | --- |
| `oak-darwin-arm64` | `cbb494ce0bbe905893bc3312923661f45ed60483ed006b727cfe86a33cadc4a9` |
| `oak-linux-x86_64` | `3c72399b4e1fc1e7b652e40e8e07d4d4cdef1eb46760b900ddeabd51cf7c2e94` |

| Contract step | What runs |
| --- | --- |
| Isolated slot | A clone per worker and one for integration |
| Refresh | Copy of a clone saved when `main` reached that revision, then `oak branch rename` |
| Commit | `oak commit`, `oak desc`, `oak push` |
| Assemble | `oak switch` to the proposal, then `oak pull` to merge `main` into it |
| Publish | Lock, check of `main`, `oak merge`, then a new clone to check the content |

## Publication is not a compare-and-swap

`oak merge` takes no expected parent. The server three-way merges the branch onto whatever `main` is, so two branches that each passed alone both land, as a combination nobody verified ([test_oak.py](../../test_oak.py), `test_oak_merge_alone_accepts_a_stale_parent`). The adapter's lock protects only against writers that take it. Every result record carries this limit. The check comes after `main` has moved and nothing moves it back: if the merge or the check fails, the adapter refuses every later publication. Do not present Oak results as equivalent to Git or Jujutsu.

The server's push endpoint does check an expected branch head, but `main` is advanced by merge, and publishing through the raw API was not tried.

## Other limits

- One change per publication. Branches only parent onto `main`, so unmerged proposals cannot be combined. The `batched_queue` policy with a batch above one is reported as unsupported before any work.
- A revision is the proposal's commit. The squash commit that lands has another hash, and the adapter keeps the mapping.
- The parent check uses the adapter's own record of the `main` each proposal was based on, as for Pijul.
- Content identity is a hash computed by the adapter over the files outside `.oak`: path, content, link or file, and the executable bit. Other permission bits do not count, because Oak leaves a newly committed file 0600 and writes it 0644 in a clone.
- Publish includes a full clone to check what landed, and slot reset is a file copy. Timings reflect these choices as much as Oak.
- This is `oak serve`. The hosted service gates merges on CI and may behave differently; it was not tested or load tested.
- The server has no access control beyond binding to loopback.

## Versions

[pairing.py](pairing.py) pushes a branch and merges it for any client and server pair; [its output](pairing-output.txt) was recorded with all non-loopback network denied. 0.107.0, 0.108.2, 0.109.1 and canary 0.112.0 pushed and merged against their own server. 0.102.1, 0.103.0 and 0.105.0 servers rejected the merge. Only 0.109.1 is tested with the adapter.

With the 0.102.1 client, the adapter's `oak pull` failed after two squash merges for want of a common ancestor. 0.109.1 did not. That observation was made while writing the adapter, and its output was not kept.

The adapter tests use a loopback server and turn the client's update check off (OAK_NO_UPDATE_CHECK). Oak's network traffic was otherwise not monitored during them.
