"""Reusable worker slots and one serial integration queue. No external services."""
import argparse
import json
import os
import platform
import queue
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter as clock, sleep
from bench import git, fixture, quantile, verify, confirm_main

MODES = ("cold", "pooled", "clone", "reflink")


def storage(root):
    counts = dict(metadata=0, files=0, caches=0)
    seen = set()
    for path in root.rglob("*"):
        st = path.lstat()
        key = st.st_dev, st.st_ino
        if key in seen:
            continue
        seen.add(key)
        parts = path.relative_to(root).parts
        bucket = ("metadata" if ".git" in parts else
                  "caches" if set(parts) & {"node_modules","target",".venv","__pycache__"}
                  else "files")
        counts[bucket] += st.st_blocks * 512
    return counts


def provision(root, main, ws, mode, base):
    if mode == "clone":
        git(root, "clone", "-q", "--no-local", str(main), str(ws))
    elif mode == "reflink":
        if sys.platform == "darwin":
            args = ["cp","-cR",str(main),str(ws)]
        elif sys.platform.startswith("linux"):
            args = ["cp","-R","--reflink=always",str(main),str(ws)]
        else:
            raise NotImplementedError("No strict copy-on-write method for this platform")
        result = subprocess.run(args, capture_output=True, text=True, timeout=90)
        if result.returncode:
            raise NotImplementedError(result.stderr.strip().replace(str(root),"<tmp>")[:240])
    else:
        git(main,"worktree","add","-q","--detach",str(ws),base)


def replay(mode, workers, rounds, delay, kind="independent", seed=1, retries=0):
    n = workers
    if mode not in MODES or not (1 <= n <= 100 and 1 <= rounds <= 20 and
                                 0 <= delay <= 10 and 0 <= retries <= 3):
        raise ValueError("invalid or out-of-range options")
    with tempfile.TemporaryDirectory(prefix="goodput-") as temp:
        root = Path(temp)
        main = root / "main"
        main.mkdir()
        git(main,"init","-q","-b","main")
        tasks = fixture(main,kind,n*rounds,seed)
        git(main,"add",".")
        git(main,"commit","-qm","base")
        base = git(main,"rev-parse","HEAD").stdout.strip()
        before = storage(root)
        slots = [root / f"w{i}" for i in range(n)]
        provision_start = clock()

        def init(ws):
            provision(root,main,ws,mode,base)

        if mode == "pooled":
            for ws in slots:
                init(ws)
        else:
            with ThreadPoolExecutor(n) as pool:
                list(pool.map(init,slots))
        setup = clock()-provision_start
        after = storage(root)
        separate = mode in ("clone","reflink")
        landed, events = [], []
        pending = queue.Queue()
        # A single dispatcher owns main. Workers read a published immutable revision.
        head = [(base,0)]
        barrier = threading.Barrier(n, timeout=90)
        start = clock()

        def produce(i):
            ws = slots[i]
            try:
                barrier.wait()
                for j in range(rounds):
                    task = j*n+i
                    name,value = tasks[task]
                    for attempt in range(1,retries+2):
                        t = clock()
                        rev,generation = head[0]
                        if separate and rev != base:
                            git(ws,"fetch","-q","--no-tags",str(main),rev)
                        git(ws,"reset","--hard","-q",rev)
                        with (ws / name).open("a") as f:
                            f.write(value+"\n")
                        git(ws,"commit","-qam",f"task-{task}")
                        change = git(ws,"rev-parse","HEAD").stdout.strip()
                        ack = threading.Event()
                        e = dict(task=task, worker=i, attempt=attempt, base=rev,
                                 generation=generation, change=change, start_s=t-start,
                                 submit_s=clock()-start)
                        pending.put((e,ack))
                        while not ack.wait(.1):
                            if stop.is_set():
                                return
                        if e["status"] != "text_conflict":
                            break
            finally:
                pending.put(None)

        stop = threading.Event()
        with ThreadPoolExecutor(n) as pool:
            jobs = [pool.submit(produce,i) for i in range(n)]
            try:
                finished = 0
                while finished < n:
                    item = pending.get()
                    if item is None:
                        finished += 1
                        continue
                    e,ack = item
                    idx = e["task"]
                    e["begin_s"] = clock()-start
                    e["stale_by"] = len(landed)-e["generation"]
                    if separate:
                        git(main,"fetch","-q","--no-tags",str(slots[e["worker"]]),e["change"])
                    pick = git(main,"cherry-pick","--no-commit",e["change"],check=False)
                    if pick.returncode:
                        if not git(main,"ls-files","-u").stdout:
                            raise RuntimeError(pick.stderr)
                        status = "text_conflict"
                    else:
                        sleep(delay)
                        status = verify(main,landed+[tasks[idx]])
                    if status == "ok":
                        tree = git(main,"write-tree").stdout.strip()
                        git(main,"commit","-qm",f"land-{idx}")
                        rev = confirm_main(main,tree,landed+[tasks[idx]])
                        landed.append(tasks[idx])
                        head[0] = rev,len(landed)
                        e.update(main=rev,tree=tree)
                    else:
                        git(main,"reset","--hard","-q","HEAD")
                    e.update(status=status, end_s=clock()-start)
                    events.append(e)
                    ack.set()
                for job in jobs:
                    job.result()
            finally:
                stop.set()
        confirm_main(main,git(main,"rev-parse","main^{tree}").stdout.strip(),landed)
        elapsed = clock()-start
        valid = not any(e["status"]=="missing_write" for e in events)
        waits = [e["begin_s"]-e["submit_s"] for e in events]
        times = [e["end_s"]-e["submit_s"] for e in events]
        ends = [e["end_s"]-e["submit_s"] for e in events if e["status"]=="ok"]
        points = sorted([(e["submit_s"],1) for e in events]+[(e["begin_s"],-1) for e in events])
        depth = peak = 0
        for _,delta in points:
            depth += delta
            peak = max(peak,depth)
        extra = {k:after[k]-before[k] for k in before}
        return dict(valid=valid,git=git(main,"--version").stdout.strip(),host=platform.system(),
                    setup_s=setup,active_s=elapsed,verified=len(landed),
                    active_tasks_s=len(landed)/elapsed if valid else None,
                    inclusive_tasks_s=len(landed)/(elapsed+setup) if valid else None,
                    base_bytes=sum(before.values()), setup_delta_bytes=extra,
                    setup_amplification=sum(extra.values())/sum(before.values()),
                    final_bytes=storage(root), peak_waiting=peak, wait_p50_s=quantile(waits,.5),
                    decision_p99_s=quantile(times,.99), land_p99_s=quantile(ends,.99) if ends else None,
                    stale_p50=quantile([e["stale_by"] for e in events],.5),
                    drain_s=max(e["end_s"] for e in events)-max(e["submit_s"] for e in events),
                    attempts_per_task=len(events)/len(tasks),events=events)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--modes", nargs="+", choices=MODES, default=["cold","pooled"])
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--delay", type=float, default=.05)
    p.add_argument("--kind", choices=["independent","hot","linked"], default="independent")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--retries", type=int, default=0)
    args = vars(p.parse_args())
    modes = args.pop("modes")
    for mode in modes:
        try:
            result = replay(mode,**args)
        except NotImplementedError as exc:
            result = dict(valid=False, unsupported=True, error=str(exc))
        except (RuntimeError,subprocess.TimeoutExpired,OSError,threading.BrokenBarrierError) as exc:
            result = dict(valid=False, error=str(exc))
        print(json.dumps(dict(mode=mode,**args,**result)),flush=True)
