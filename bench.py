"""Fixed-order burst. See queue_run for FIFO, batches and optimistic retries."""
import argparse
import json
import platform
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter as clock

from vcs import venue_class, opened, limits, BACKENDS
from workload import fixture, verify, quantile


def allocated(root):
    seen = set()
    size = 0
    for p in root.rglob("*"):
        st = p.lstat()
        key = st.st_dev, st.st_ino
        if key not in seen:
            size += st.st_blocks * 512
            seen.add(key)
    return size


def run(mode,kind,n,seed=1,engine="git"):
    if mode not in ("worktree","serial-setup","clone") or kind not in ("independent","hot","linked"):
        raise ValueError("unknown setup")
    if not 1 <= n <= 100:
        raise ValueError("expected 1–100 workers")
    with tempfile.TemporaryDirectory() as tmp, opened(engine,Path(tmp),mode) as v:
        root = Path(tmp)
        v.init_repo()
        tasks = fixture(v.main,kind,n,seed)
        head = v.snapshot()
        tree = v.tree(v.main)
        before = allocated(root)
        barrier = threading.Barrier(n,timeout=60)
        limit = threading.Semaphore(1 if mode=="serial-setup" else n)

        def worker(i):
            barrier.wait()
            start = clock()
            with limit:
                ws = v.create_workspace(i)
            ready = clock()
            name,value = tasks[i]
            with (ws / name).open("a") as f:
                f.write(value+"\n")
            change = v.commit(ws,f"task-{i}")
            return ws,dict(task=i,rev=change,file=name,value=value,submitted=clock(),
                           setup_s=ready-start,edit_commit_s=clock()-ready)

        start = clock()
        with ThreadPoolExecutor(n) as pool:
            rows = list(pool.map(worker,range(n)))
        events, landed = [], []
        for ws,e in rows:
            begin = clock()
            submitted = e.pop("submitted")
            i = e["task"]
            status = "text_conflict"
            if v.assemble(head,[(ws,e["rev"])]):
                rev = v.commit(v.main,f"land-{i}")
                candidate = v.tree(v.main)
                status = verify(v.main,landed+[tasks[i]])
                if status=="ok":
                    if not v.publish(v.main,rev,head,candidate):
                        raise RuntimeError("serial main moved")
                    head,tree = rev,candidate
                    e.update(main=head,tree=tree)
                    landed.append(tasks[i])
            e.update(status=status,queue_s=begin-submitted,decision_s=clock()-submitted,
                     submitted_s=submitted-start)
            events.append(e)
        v.audit(head,tree)
        valid = verify(v.main,landed)=="ok" and not any(e["status"]=="missing_write" for e in events)
        elapsed = clock()-start
        times = [e["decision_s"] for e in events]
        return dict(mode=mode,backend=engine,workload=kind,workers=n,seed=seed,verified=len(landed),
                    elapsed_s=elapsed,goodput_per_s=len(landed)/elapsed if valid else None,
                    valid=valid,p50_s=quantile(times,.5),p99_s=quantile(times,.99),
                    extra_bytes=allocated(root)-before,version=v.version,limits=list(getattr(v,"limits",())),
                    venue_class=venue_class(engine),
                    **({"transport_s":v.transport_costs()} if hasattr(v,"transport_costs") else {}),
                    host=platform.system()+" "+platform.machine(),events=events)
if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--workers", type=int, nargs="+", default=[2, 10])
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--workloads", nargs="+", default=["independent","hot","linked"])
    p.add_argument("--serial-control", action="store_true", help="add worktrees with one setup at a time")
    p.add_argument("--engine",choices=BACKENDS,default="git")
    a = p.parse_args()
    for n in a.workers:
        for workload in a.workloads:
            modes = ["worktree","clone"] if a.seed % 2 else ["clone","worktree"]
            if a.serial_control:
                modes.append("serial-setup")
            for mode in modes:
                try:
                    record = run(mode, workload, n, a.seed,a.engine)
                except Exception as err:
                    record = dict(backend=a.engine,mode=mode, workload=workload, workers=n, seed=a.seed,
                                  valid=False, error=str(err) or type(err).__name__,
                                  limits=limits(a.engine),venue_class=venue_class(a.engine))
                print(json.dumps(record), flush=True)
