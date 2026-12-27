# Case 001 · Timeout unit mismatch

**Synthetic.** A worked example to copy, not a report of a real incident.

[Team A guide](../../teams/A.md) · [Incident form](../../INCIDENT.md)

- **A** changes a timeout from seconds to milliseconds.
- **B** adds a caller that expects seconds, with its own test.

Each passes alone. Git combines them without a conflict in either order. The combined code then waits 5,000 seconds instead of 5.

Run from the repository root:

```sh
python3 cases/001-timeout-unit-mismatch/run.py
```

Expected output

```text
base      pass
A only    pass
B only    pass
A then B  FAIL
B then A  FAIL
```

## To add your own case

Copy this directory, replace `BASE`, `A` and `B` with a reduced, shareable version of what you saw, and keep the five states. Say what had to ship, what it cost and how it was noticed. Remove private code, names, URLs and paths.
