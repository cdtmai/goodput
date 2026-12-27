"""Local fixed-burst replay. Uses disposable repositories, no credentials or LLMs."""
import argparse
import json
import math
import os
import platform
import random
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter as clock

ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="Replay", GIT_COMMITTER_NAME="Replay",
           GIT_AUTHOR_EMAIL="worker@example.invalid", GIT_COMMITTER_EMAIL="worker@example.invalid",
           GIT_TERMINAL_PROMPT="0", LC_ALL="C")


def git(path, *args, check=True):
    p = subprocess.run(["git", *args], cwd=path, env=ENV, capture_output=True,
                       text=True, timeout=90)
    if check and p.returncode:
        raise RuntimeError(f"{args[0]}: {p.stderr} {p.stdout}")
    return p


def allocated(root):
    # Count allocated blocks per inode once. Reflinked extents may be double counted.
    seen = set()
    size = 0
    for p in root.rglob("*"):
        st = p.lstat()
        key = (st.st_dev, st.st_ino)
        if key not in seen:
            size += st.st_blocks * 512
            seen.add(key)
    return size


def fixture(repo, kind, n, seed):
    rng = random.Random(seed)
    patches = []
    if kind == "linked":
        if n % 2:
            raise ValueError("linked requires an even worker count")
        for j in range(n // 2):
            # A changes the unit, B adds a reader assuming the original unit.
            patches.extend([(f"unit{j}", "ms"), (f"caller{j}", "expects_s")])
    else:
        for j in range(n):
            k = j if kind == "independent" else rng.choices(
                range(n), weights=[(i+1)**-1.2 for i in range(n)])[0]
            patches.append((f"registry{k}", f"entry{j}"))
    for filename, _ in patches:
        (repo / filename).write_text("base\n")
    rng.shuffle(patches)
    return patches


def verify(repo, expected):
    rows = {}
    for name, value in expected:
        rows.setdefault(name, set()).add(value)
    for name, values in rows.items():
        if set((repo / name).read_text().splitlines()) != values | {"base"}:
            return "missing_write"
    for name in rows:
        if name.startswith("caller"):
            api = (repo / ("unit" + name[6:])).read_text().splitlines()
            returned = 5000 if "ms" in api else 5
            seconds = returned if "expects_s" in rows[name] else returned / 1000
            if seconds != 5:
                return "semantic"
    return "ok"


def confirm_main(repo, tree, expected):
    """Accept only the exact tested tree at the canonical branch tip."""
    rev = git(repo, "rev-parse", "refs/heads/main").stdout.strip()
    if (git(repo, "rev-parse", "HEAD").stdout.strip() != rev or
            git(repo, "rev-parse", rev+"^{tree}").stdout.strip() != tree or
            git(repo, "status", "--porcelain").stdout or
            verify(repo, expected) != "ok"):
        raise RuntimeError("unverified main")
    return rev


def quantile(values, q):
    return sorted(values)[math.ceil(q * len(values))-1]


def run(mode, kind, n, seed=1):
    if mode not in ("clone", "worktree", "serial-setup") or kind not in ("independent","hot","linked"):
        raise ValueError("unknown setup")
    if not 1 <= n <= 100:
        raise ValueError("local smoke test supports 1–100 workers")
    with tempfile.TemporaryDirectory(prefix="goodput-") as temp:
        root = Path(temp)
        main = root / "main"
        main.mkdir()
        git(main, "init", "-q", "-b", "main")
        patches = fixture(main, kind, n, seed)
        git(main, "add", ".")
        git(main, "commit", "-qm", "base")
        base = git(main, "rev-parse", "HEAD").stdout.strip()
        before = allocated(root)
        barrier = threading.Barrier(n, timeout=60)

        admission = threading.Semaphore(1 if mode == "serial-setup" else n)

        def worker(i):
            ws = root / f"w{i}"
            barrier.wait()
            t = clock()
            if mode == "clone":
                git(root, "clone", "-q", "--no-local", str(main), str(ws))
            else:
                with admission:
                    git(main, "worktree", "add", "-q", "--detach", str(ws), base)
            ready = clock()
            name, value = patches[i]
            with (ws / name).open("a") as f:
                f.write(value + "\n")
            git(ws, "commit", "-qam", f"task-{i}")
            rev = git(ws, "rev-parse", "HEAD").stdout.strip()
            return dict(task=i, file=name, value=value, rev=rev, setup_s=ready-t,
                        edit_commit_s=clock()-ready, submitted=clock())

        start = clock()
        with ThreadPoolExecutor(max_workers=n) as pool:
            events = list(pool.map(worker, range(n)))
        # Fixed integration order controls for fastest-writer bias across setups.
        landed = []
        for event in events:
            i = event["task"]
            begin = clock()
            if mode == "clone":
                git(main, "fetch", "-q", "--no-tags", str(root / f"w{i}"), "HEAD")
            pick = git(main, "cherry-pick", "--no-commit", event["rev"], check=False)
            if pick.returncode:
                if not git(main, "ls-files", "-u").stdout:
                    raise RuntimeError(pick.stderr)
                status = "text_conflict"
            else:
                status = verify(main, landed + [patches[i]])
            if status == "ok":
                tree = git(main,"write-tree").stdout.strip()
                git(main, "commit", "-qm", f"land-{i}")
                event["main"] = confirm_main(main, tree, landed + [patches[i]])
                event["tree"] = tree
                landed.append(patches[i])
            else:
                git(main, "reset", "--hard", "-q", "HEAD")
            submitted = event.pop("submitted")
            event.update(status=status, queue_s=begin-submitted, decision_s=clock()-submitted,
                         submitted_s=submitted-start)
        valid = (verify(main, landed) == "ok" and
                 not git(main, "status", "--porcelain").stdout and
                 not any(e["status"] == "missing_write" for e in events))
        elapsed = clock()-start
        times = [e["decision_s"] for e in events]
        return dict(mode=mode, workload=kind, workers=n, seed=seed, verified=len(landed),
                    elapsed_s=elapsed, goodput_per_s=len(landed)/elapsed if valid else None,
                    valid=valid, p50_s=quantile(times,.5), p99_s=quantile(times,.99),
                    extra_bytes=allocated(root)-before, git=git(main,"--version").stdout.strip(),
                    host=platform.system()+" "+platform.machine(), events=events)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, nargs="+", default=[2, 10])
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--workloads", nargs="+", default=["independent","hot","linked"])
    p.add_argument("--serial-control", action="store_true", help="add worktrees with one setup at a time")
    a = p.parse_args()
    for n in a.workers:
        for workload in a.workloads:
            modes = ["worktree","clone"] if a.seed % 2 else ["clone","worktree"]
            if a.serial_control:
                modes.append("serial-setup")
            for mode in modes:
                try:
                    record = run(mode, workload, n, a.seed)
                except (OSError, RuntimeError, threading.BrokenBarrierError, subprocess.TimeoutExpired) as err:
                    record = dict(mode=mode, workload=workload, workers=n, seed=a.seed,
                                  valid=False, error=str(err) or type(err).__name__)
                print(json.dumps(record), flush=True)
