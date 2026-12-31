### Added

- `matched.py --base NAME` compares two backends of one venue class, such as `git-http` and `enroute`. The base was always Git before.

### Results

- macOS, shared host, loopback: the Enroute backend delivered verified tasks faster than the `git-http` control in all 31 complete pairs, excluding setup. The control is this repository's own minimal Python server, not a production Git server ([note](../results/MATCHED-forge-d59752d.md)).
