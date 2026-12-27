# B2 · Worktree setup on macOS · 02fe

**Task and question.** Does the [concurrent worktree failure](../docs/pilot/FINDINGS.md) also occur on macOS? ([B2](../teams/B.md#b2-isolate-the-setup-failure))

**Observation.** Yes. With 50 workers, 18 of 30 concurrent trials had at least one failed `git worktree add`. The 30 one-at-a-time trials had none.

| Mode | Trials | Failed trials | Error messages |
| --- | ---: | ---: | ---: |
| One add at a time | 30 | 0 | 0 |
| Concurrent add | 30 | 18 | 56 |

All 56 messages were in the create stage and read `failed to read .git/worktrees/wN/commondir`. 48 ended `Undefined error: 0` and 8 ended `No such file or directory`. Messages cluster within trials, so the trial is the sample unit.

**Evidence.** [Raw records](setup-02fe.jsonl), from source commit `60a265d` with no local changes:

```sh
python3 setup_probe.py --workers 50 --matched --repeats 30
```

A preceding [10-worker, one-repeat control](setup-small-02fe.jsonl) (`--workers 10 --matched --repeats 1`) had no errors in either mode.

**Host.** macOS 27.2.1, Apple M4 Pro, 12 cores, 64 GiB, APFS, 149 GiB free, Git 2.55.0, Python 3.14.3. The machine was shared, with a load average of about 5 to 7 from other work. Cache state was not controlled.

**Limits.** One host and one run. Setup only: no edits, and no tracing of file operations. An empty or missing `commondir` during concurrent setup remains a hypothesis. The rate should not be compared with the Linux series, since OS, Git, Python, hardware and load all differ.

**Next step.** Independent reproduction on another host is pending. Then trace file operations on `commondir`, keeping an untraced control.
