"""Does a running `but` command move a Git ref backwards under a compare-and-swap writer?

One thread repeats a `but` operation in a worktree while another advances a ref with
`git update-ref <new> <expected>` and reads it back 0.3 s later. A count above zero means
something else rewrote the ref. It is a race, so counts vary, and zero is not a proof.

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
        moved = 0
        try:
            for i in range(publications):
                new = v.git("commit-tree", tree, "-p", tip, "-m", str(i)).stdout.strip()
                swapped = not v.git("update-ref", ref, new, tip, check=False).returncode
                time.sleep(.3)
                now = v.git("rev-parse", ref).stdout.strip()
                moved += not swapped or now != new
                tip = now
        finally:
            stop.set()
            thread.join(120)
        print(f"{operation:<8} ref={ref:<18} HEAD={head:<5} moved back {moved}/{publications}"
              f" ({len(errors)} command errors) {v.version}", flush=True)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    for ref, head in (("refs/heads/main", "main"), ("refs/heads/main", "other"),
                      ("refs/goodput/main", "main")):
        for operation in ("commit", "refresh"):
            trial(operation, ref, head, n)
