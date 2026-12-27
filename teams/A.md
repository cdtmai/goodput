# A · Turn an incident into a test

[Work board](../SPRINT.md) · [Incident form](../INCIDENT.md) · [Contributor guide](../CONTRIBUTING.md)

**Can we reproduce a failure that mattered to someone?** No coding experience is required for A1. A2 benefits from a developer familiar with the affected language or test suite.

The [existing workload](../workload.py) models a unit mismatch with perfect knowledge of the dependency. The original incident, a way to discover dependencies and actual test costs are missing. A real case that contradicts the synthetic example is especially useful.

## A1 Find one incident

Ask a maintainer for two changes that were individually green and failed together. A report about storage or queueing is also welcome. Route it to B if there is no interacting pair.

1. Ask what had to ship, what happened and what the team had to redo.
2. Identify the base revision, each edit and the first test or symptom that exposed the combined failure. Mark unknowns.
3. Open a sanitised [incident](../INCIDENT.md). Use a public example or reduced description. Leave out customer details, private diffs, tokens and logs.

**Done when** another contributor can say which two edits to try, what outcome matters and what is still missing. If the source cannot be shared, describe the behaviour and ask someone to help produce a minimal example. Label any reconstruction.

## A2 Make it repeatable

Use a disposable copy of a reviewed public example or a reduced fixture. Review unfamiliar build steps before execution. Keep credentials and production access out of the environment.

- Pin the base, both patches, dependencies and tool versions. Record the exact commands and whether caches were warm.
- Fill the [five-state table](../INCIDENT.md). Require a passing base and passing single edits. If Git rejects the combination before tests run, label it textual. If tests fail inconsistently, keep it as a flaky case until isolated.
- Time a cheap targeted check and the full suite. Note how someone could find the right test without reading the failure in advance. Identify one mandatory requirement, a deadline or resource limit, and the actual workaround.
- Have another person rerun it. Include disagreements and failed attempts.

**Handoff to B3.** Link the commands, expected outcomes, both arrival orders, observed cost and reviewer result. Preserve the raw case separately from any scripted approximation. Keep the full test independent of the scheduling logic.

**Where to work.** Start in an issue. Once shareable, propose a small directory under `cases/<case-id>/` containing a README, minimal inputs and reproduction instructions. That directory is proposed work. The current runner cannot ingest arbitrary production repositories. Coordinate any new fixture interface with B before editing [workload.py](../workload.py). Add public provenance to [SOURCES.md](../SOURCES.md).
