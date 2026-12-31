### Results

- macOS, shared host, edits that conflict: the Git backend delivered verified tasks faster than each of four adapters in every complete pair, and neither side landed every task ([note](../results/MATCHED-hot-04deac9.md)).
- macOS, 10 and 20 workers: the Git backend delivered verified tasks faster than the Sapling, GitButler and Pijul adapters in every complete pair; median ratios excluding setup were 13.0, 7.4 and 3.2. This compares adapters, not tools ([note](../results/MATCHED-f5e49df.md)).
- Oak's runs from the same two sets of batches are reported on their own: it runs through a server, so it is not compared with Git ([independent edits](../results/MATCHED-f5e49df.md#oak-on-its-own), [conflicting edits](../results/MATCHED-hot-04deac9.md#oak-on-its-own)).

### Added

- `matched.py --kind hot`, for matched runs with conflicting edits.
- A chart of the matched runs: Git relative to each of four adapters, computed from the committed records.
- `matched.py --against NAME` pairs Git with any registered backend, one backend per file, and names weaker guarantees in the summary. `summary --engine NAME` reports one backend's runs alone, for a backend in another venue class.
