"""Isolate concurrent worktree creation. Every trial starts in an empty temporary repo."""
import argparse
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Semaphore
from time import perf_counter
from bench import git


def probe(n, serial, repeat, edits=False, matched=False):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        repo = root / "source"
        git(root, "init", "-q", "-b", "main", str(repo))
        for i in range(n if edits or matched else 1):
            (repo / f"file{i}").write_text("base\n")
        git(repo, "add", ".")
        git(repo, "commit", "-qm", "initial")
        base = git(repo, "rev-parse", "HEAD").stdout.strip()
        ready, limit = Barrier(n, timeout=60), Semaphore(1 if serial else n)

        def create(i):
            ready.wait()
            with limit:
                p = git(repo, "worktree", "add", "-q", "--detach",
                        str(root / f"w{i}"), base, check=False)
            stage = "create"
            if edits and not p.returncode:
                stage = "commit"
                ws = root / f"w{i}"
                (ws / f"file{i}").write_text("changed\n")
                p = git(ws, "commit", "-qam", f"task-{i}", check=False)
            if p.returncode:
                return dict(worker=i, stage=stage, code=p.returncode, error=p.stderr.strip().replace(tmp, "<tmp>"))
        start = perf_counter()
        with ThreadPoolExecutor(n) as pool:
            errors = list(filter(None, pool.map(create, range(n))))
        return dict(repeat=repeat, edits=edits, files=n if edits or matched else 1, workers=n, mode="serial" if serial else "burst",
                    errors=errors, elapsed_s=perf_counter()-start,
                    version=git(repo, "--version").stdout.strip())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, choices=range(1,101), default=10)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--edits", action="store_true")
    p.add_argument("--matched", action="store_true", help="one file per worker, also without edits")
    a = p.parse_args()
    for repeat in range(a.repeats):
        order = [True, False]
        random.Random(repeat).shuffle(order)
        for serial in order:
            print(json.dumps(probe(a.workers, serial, repeat, a.edits, a.matched)), flush=True)
