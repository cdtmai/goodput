"""Does a running `but` command move a Git ref backwards under a compare-and-swap writer?

One thread repeats a `but` operation in a worktree while another advances a ref with
`git update-ref <new> <expected>` and reads it back 0.3 s later. This script is the only
writer that is meant to move the ref. Outcomes are counted separately:

  reverted         the swap succeeded, then the ref read as an ancestor of the new commit
  changed          the swap succeeded, then the ref read as something else
  rejected_behind  the swap was refused and the ref read as an ancestor of the expected tip
  rejected_other   the swap was refused for any other reason, such as a held lock

The first of each is printed with its object IDs, Git's message and the ref's reflog.
It is a race, so counts vary, and zero is not a proof.

Run from the repository root: BUT_BIN=/path/to/but python3 docs/gitbutler/ref_race.py [N]
"""
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vcs import backend  # noqa: E402


def trial(operation, ref, head="main", publications=60):
    with tempfile.TemporaryDirectory() as tmp:
        v = backend("gitbutler", Path(tmp), "pooled")
        v.init_repo()
        (v.repo / "file").write_text("base\n")
        tip = v.snapshot()
        base, ws = tip, v.create_workspace(0)
        if head != "main":
            v.git("switch", "-q", "-c", head)
        v.git("update-ref", ref, base)
        tree = v.git("rev-parse", base + "^{tree}").stdout.strip()
        stop, errors = threading.Event(), []

        def churn():
            i = 0
            while not stop.is_set():
                i += 1
                try:
                    if operation == "commit":
                        (ws / "file").write_text(f"{i}\n")
                        v.commit(ws, f"c{i}")
                    else:
                        v.refresh(ws, base)
                except Exception as e:
                    errors.append(str(e)[:200])

        thread = threading.Thread(target=churn, daemon=True)
        thread.start()
        seen = dict(reverted=0, changed=0, rejected_behind=0, rejected_other=0)
        examples = []

        def behind(old, commit):
            return old != commit and not v.git("merge-base", "--is-ancestor", old, commit,
                                               check=False).returncode

        def record(kind, **facts):
            if not seen[kind]:
                log = v.git("reflog", "show", "-4", "--format=%H %gs", ref, check=False).stdout
                examples.append(f"  first {kind}: {facts}\n    reflog, newest first: {log.split(chr(10))[:4]}")
            seen[kind] += 1

        try:
            for i in range(publications):
                new = v.git("commit-tree", tree, "-p", tip, "-m", str(i)).stdout.strip()
                swap = v.git("update-ref", ref, new, tip, check=False)
                if swap.returncode:
                    now = v.git("rev-parse", ref).stdout.strip()
                    record("rejected_behind" if behind(now, tip) else "rejected_other",
                           expected=tip, new=new, found=now, exit=swap.returncode,
                           stderr=swap.stderr.strip())
                else:
                    time.sleep(.3)
                    now = v.git("rev-parse", ref).stdout.strip()
                    if now != new:
                        record("reverted" if behind(now, new) else "changed",
                               before=tip, new=new, after=now)
                tip = now
        finally:
            stop.set()
            thread.join(120)
        counts = " ".join(f"{k}={n}" for k, n in seen.items())
        print(f"{operation:<8} ref={ref:<18} HEAD={head:<5} of {publications}: {counts}"
              f" command_errors={len(errors)} {v.version.split(' (')[0]}", flush=True)
        for example in examples:
            print(example, flush=True)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    for ref, head in (("refs/heads/main", "main"), ("refs/heads/main", "other"),
                      ("refs/goodput/main", "main")):
        for operation in ("commit", "refresh"):
            trial(operation, ref, head, n)
