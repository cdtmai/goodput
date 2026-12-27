# Background

The December meeting summaries capture the lab's discussion. The following resources help contributors check assumptions before implementing an adapter.

- [Anthropic on Scion](https://www.anthropic.com/research/redesigning-source-control) gives a company account of extreme repository traffic. Use as context only.
- [Git worktrees](https://git-scm.com/docs/git-worktree) and [Jujutsu](https://github.com/jj-vcs/jj) are the first comparison candidates.
- [ForgeMark](https://github.com/entireio/forgemark) and [VC Bench](https://vcbench.dev/) cover transport and agent use of version-control commands.
- [Passes Alone, Fails Together](https://arxiv.org/abs/2609.25396) examines semantic interference. [NP-Bench](https://arxiv.org/abs/2610.07261) evaluates coordination using declared scopes.
- [RFC 5166](https://www.rfc-editor.org/rfc/rfc5166.html) explains the networking term goodput.

Later candidates include Sapling, Pijul, GitButler and Oak. Verify availability, backend, supported platform and a reproducible local setup before scheduling runs. Keep inaccessible internal systems and hosted-only services outside local rankings.
