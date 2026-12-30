"""Isolate concurrent worktree creation. Every trial starts in an empty temporary repo."""
import argparse
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, Semaphore
from time import perf_counter
from vcs import venue_class, opened, BACKENDS


def probe(n, serial, repeat, edits=False, matched=False, engine="git"):
    with TemporaryDirectory() as tmp, opened(engine, Path(tmp), "worktree") as v:
        root = Path(tmp)
        v.init_repo()
        for i in range(n if edits or matched else 1):
            (v.main / f"file{i}").write_text("base\n")
        v.snapshot()
        ready, limit = Barrier(n, timeout=60), Semaphore(1 if serial else n)

        def create(i):
            ready.wait()
            stage = "create"
            try:
                with limit:
                    ws = v.create_workspace(i)
                if edits:
                    stage = "commit"
                    (ws / f"file{i}").write_text("changed\n")
                    v.commit(ws,f"task-{i}")
            except Exception as exc:
                return dict(worker=i,stage=stage,error=str(exc).replace(tmp,"<tmp>"))
        start = perf_counter()
        with ThreadPoolExecutor(n) as pool:
            errors = list(filter(None, pool.map(create, range(n))))
        return dict(repeat=repeat, edits=edits, files=n if edits or matched else 1, workers=n, mode="serial" if serial else "burst",
                    errors=errors, elapsed_s=perf_counter()-start,
                    backend=engine,version=v.version,limits=list(getattr(v,"limits",())),
                    venue_class=venue_class(engine))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, choices=range(1,101), default=10)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--edits", action="store_true")
    p.add_argument("--matched", action="store_true", help="one file per worker, also without edits")
    p.add_argument("--engine",choices=BACKENDS,default="git")
    a = p.parse_args()
    for repeat in range(a.repeats):
        order = [True, False]
        random.Random(repeat).shuffle(order)
        for serial in order:
            print(json.dumps(probe(a.workers, serial, repeat, a.edits, a.matched, a.engine)), flush=True)
