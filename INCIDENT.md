# One incident for Goodput

**A short report is enough to start.** What changed? What broke when the changes met? How did you notice and recover? Add a public link if you have one. A volunteer can help with the table.

[Team A guide](teams/A.md) · [Work board](SPRINT.md)

Copy these prompts into a GitHub issue. Share only public or anonymised material. A minimal example is enough if the original code is private. Mark estimates and synthetic substitutions.

- **Outcome.** What work had to ship? Which requirement was mandatory, by when, and what happened when it failed?
- **Starting point.** Give a public revision or a reduced fixture, tool versions, repository size, worker and verifier counts, and workspace mode.
- **Changes A and B.** What did each edit intend to do? Which dependency connected them? Could tooling discover it?
- **Reproduction.** Give the commands, expected behaviour and observed result for the base, each edit alone, and both together.
- **Cost.** Include preparation, targeted test and full suite times, cache state, peak disk where relevant, and any repair effort.
- **Recovery.** Which change went first? What had to be rewritten, and what workaround is already available?

| State | Targeted test and time | Full test and time | Requirement affected |
| --- | --- | --- | --- |
| Base | | | |
| A only | | | |
| B only | | | |
| A then B | | | |
| B then A | | | |

Remove customer names, credentials, private URLs and local paths. If a field is unknown, leave it marked unknown.
