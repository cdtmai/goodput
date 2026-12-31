# Two local forges: Enroute against the git-http control (d59752d, macOS)

**On this host the Enroute backend delivered verified tasks faster than the `git-http` control in all 31 complete pairs**, excluding setup. `git-http` is this repository's own [minimal server](../adapters/git_http.py): a threaded Python HTTP server inside the runner process that starts `git http-backend` for every request. Enroute runs as a separate `enroute dev` node. The result compares these two setups on loopback. It does not show how Enroute compares with a production Git server, and it does not say why this control is slower.

Verified tasks per second, Enroute ÷ git-http:

| Queue | Workers | Complete pairs | Excluding setup: median (range) | Including setup: median (range) |
| --- | ---: | ---: | ---: | ---: |
| serial | 10 | 8 of 8 | 1.58 (1.51 to 1.81) | 1.57 (1.49 to 1.78) |
| serial | 20 | 8 of 8 | 1.61 (1.58 to 2.77) | 1.61 (1.55 to 2.74) |
| batched | 10 | 8 of 8 | 1.55 (1.06 to 1.61) | 1.51 (0.98 to 1.56) |
| batched | 20 | 7 of 8 | 1.59 (1.41 to 1.63) | 1.49 (1.36 to 1.61) |
| **all** | | 31 of 32 | 1.58 (1.06 to 2.77) | 1.55 (0.98 to 2.74) |

Each row pools the pooled and cold modes. Both backends are in the `local_forge` [venue class](../ADAPTER.md#venue-classes), so neither is compared with Git or the other local tools here.

Time inside `publish`, summed over workers and over the complete pairs: 132 s for git-http and 51 s for Enroute. Workspaces, commits and reassembly are the Git backend's in both, so publication is where the two differ by design.

## What failed

One of 64 runs was invalid: `git-http`, 20 workers, cold, batched queue, seed 4. `git worktree add` failed during setup (`failed to read .git/worktrees/w18/commondir`), before any task ran. Its pair is left out. Enroute landed all 960 offered tasks; git-http landed 920 of 960, the difference being that run.

## What ran

`python3 matched.py run OUT --base git-http --against enroute`, at commit `d59752deddd61ea90ea3d0ca183417e02d2eea9b`, 31 December 2026, from a clean worktree, with `GIT_ALLOW_PROTOCOL=file:http`. 10 and 20 workers, pooled and cold, serial and batched queue, four seeds, two rounds of independent edits, 0.05 s check delay, 4 verifier slots. macOS 27.2.1 arm64, 12 CPUs, Python 3.14.3, Git 2.55.0, Enroute 0.4.2. 1-minute load before a run: 4.5 to 8.8 (median 6.3), on a shared host.

[Runs](matched-forge-enroute-d59752d.jsonl.xz). `python3 matched.py summary` on the decompressed file gives the medians by cell.

## Limits

One host, one session, tiny generated repositories, independent edits and loopback only. No network latency, authentication or concurrent repositories were measured.
