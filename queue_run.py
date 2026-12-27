"""Finite fixed-rate or closed-loop replay against a common publication contract."""
import argparse
import json
import platform
import queue
import random
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter as clock, sleep

from vcs import backend, BACKENDS
from workload import fixture, verify, quantile

POLICIES = ("serial_queue","optimistic_rebase","batched_queue")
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


def replay(mode,workers,rounds,delay,kind="independent",seed=1,retries=0,
           policy="serial_queue",batch=4,rate=0.,engine="git",verify_slots=4,
           conflict_mode="none", conflict_rate=0., backoff_ms=0.):
    n = workers
    if (not 0<=backoff_ms<=1000 or mode not in MODES or policy not in POLICIES or kind not in ("independent","hot","linked")
            or not 1<=n<=100 or not 1<=rounds<=20 or not 0<=delay<=10
            or not 0<=retries<=100 or not 1<=batch<=100 or not 1<=verify_slots<=100
            or not (rate==0 or .1<=rate<=10000)):
        raise ValueError("invalid workload or option outside local limits")
    with tempfile.TemporaryDirectory(prefix="goodput-") as tmp:
        root = Path(tmp)
        v = backend(engine,root,mode)
        v.init_repo()
        tasks = fixture(v.main,kind,n*rounds,seed,conflict_mode,conflict_rate)
        rev = v.snapshot()
        state = [(rev,v.tree(v.main),())]
        before = storage(root)
        t0 = clock()
        if mode=="pooled":
            slots = [v.create_workspace(i) for i in range(n)]
        else:
            with ThreadPoolExecutor(n) as pool:
                slots = list(pool.map(v.create_workspace,range(n)))
        setup = clock()-t0
        after = storage(root)
        pending, arrivals = queue.Queue(), queue.Queue()
        lock, stop = threading.Lock(), threading.Event()
        verifier = threading.Semaphore(verify_slots)
        ready = threading.Barrier(n,timeout=60)
        checks, events, schedule = [], [], []
        assemblies = []
        optimistic = policy=="optimistic_rebase"
        start = clock()

        def now():
            return clock()-start

        def offer():
            # A separate producer enqueues work regardless of worker availability.
            for i in range(len(tasks)):
                if stop.wait(max(0,i/rate-now())):
                    return
                schedule.append(now())
                arrivals.put(i)
            for _ in slots:
                arrivals.put(None)

        def validate(ws,change,snap,group):
            old,_,prior = snap
            ids = tuple(e["task"] for e in group)
            tree = v.tree(ws)
            with verifier:
                begin = now()
                sleep(delay)
                status = verify(ws,[tasks[i] for i in prior+ids])
                end = now()
            if status=="missing_write":
                raise RuntimeError("acknowledged change missing")
            with lock:
                if status=="ok":
                    if v.publish(ws,change,old,tree):
                        state[0] = (change,tree,prior+ids)
                        for e in group:
                            e.update(main=change,tree=tree)
                    else:
                        status = "stale_main"
                checks.append(dict(ids=ids,status=status,begin_s=begin,end_s=end,
                                   expected_main=old,tree=tree))
            return status

        def finish(group,status):
            end = now()
            for e in group:
                e.update(status=status,end_s=end)
                events.append(e)
            for e in group:
                e.pop("_ack").set()

        def integrate(group):
            snap = state[0]
            for e in group:
                e.setdefault("begin_s",now())
                e.setdefault("stale_by",len(snap[2])-e["generation"])
            changes = [(slots[e["worker"]],e["change"]) for e in group]
            status = "text_conflict"
            assembled = v.assemble(snap[0],changes)
            assemblies.append(dict(ids=[e["task"] for e in group], clean=assembled))
            if assembled:
                change = v.commit(v.main,"integrate "+str([e["task"] for e in group]))
                status = validate(v.main,change,snap,group)
            if status=="stale_main":
                raise RuntimeError("unexpected external writer")
            if status!="ok" and len(group)>1:
                mid = len(group)//2
                integrate(group[:mid])
                integrate(group[mid:])
            else:
                finish(group,status)

        def worker(i):
            ws = slots[i]
            try:
                ready.wait()
                j = 0
                while not stop.is_set():
                    if rate:
                        idx = arrivals.get()
                        if idx is None:
                            break
                        offered = schedule[idx]
                    else:
                        if j==rounds:
                            break
                        idx = j*n+i
                        offered = now()
                        j += 1
                    name,value = tasks[idx]
                    for attempt in range(1,retries+2):
                        if stop.is_set():
                            return
                        t = now()
                        with lock:
                            snap = state[0]
                        v.refresh(ws,snap[0])
                        with (ws / name).open("a") as f:
                            f.write(value+"\n")
                        change = v.commit(ws,f"task-{idx}")
                        e = dict(task=idx,worker=i,attempt=attempt,base=snap[0],
                                 generation=len(snap[2]),change=change,arrival_s=offered,
                                 start_s=t,submit_s=now())
                        if optimistic:
                            e.update(begin_s=now())
                            status = validate(ws,change,snap,[e])
                            with lock:
                                e.update(status=status,end_s=now(),
                                         stale_by=len(state[0][2])-len(snap[2])-int(status=="ok"))
                                events.append(e)
                        else:
                            ack = threading.Event()
                            e["_ack"] = ack
                            pending.put(e)
                            while not ack.wait(.1):
                                if stop.is_set():
                                    return
                        if e["status"] not in ("stale_main","text_conflict"):
                            break
                        if backoff_ms and attempt<=retries:
                            rng = random.Random(f"{seed}/{idx}/{attempt}")
                            pause = rng.uniform(0,min(1000,backoff_ms*2**(attempt-1)))/1000
                            e["backoff_s"] = pause
                            sleep(pause)
            finally:
                pending.put(None)

        with ThreadPoolExecutor(n+1) as pool:
            jobs = [pool.submit(worker,i) for i in range(n)]
            if rate:
                jobs.append(pool.submit(offer))
            try:
                done = 0
                while done<n:
                    e = pending.get()
                    if e is None:
                        done += 1
                        continue
                    group = [e]
                    while policy=="batched_queue" and len(group)<batch:
                        try:
                            item = pending.get_nowait()
                        except queue.Empty:
                            break
                        if item is None:
                            done += 1
                        else:
                            group.append(item)
                    integrate(group)
                for job in jobs:
                    job.result()
            finally:
                stop.set()
                for _ in slots:
                    arrivals.put(None)
        final,tree,credited = state[0]
        v.audit(final,tree)
        if len(set(credited))!=len(credited) or verify(v.main,[tasks[i] for i in credited])!="ok":
            raise RuntimeError("invalid final state")
        elapsed = now()
        waits = [e["begin_s"]-e["submit_s"] for e in events]
        decisions = [e["end_s"]-e["submit_s"] for e in events]
        ends = [e["end_s"]-e["arrival_s"] for e in events if e["status"]=="ok"]
        last = {e["task"]:e for e in events}
        if len(last)!=len(tasks):
            raise RuntimeError("incomplete event ledger")
        changes = sorted([(e["arrival_s"],1) for e in last.values()]+
                         [(e["end_s"],-1) for e in last.values()])
        peak = outstanding = 0
        for _,delta in changes:
            outstanding += delta
            peak = max(peak,outstanding)
        extra = {k:after[k]-before[k] for k in before}
        total = len(credited)
        return dict(valid=True,version=v.version,host=platform.system(),setup_s=setup,
                    active_s=elapsed,verified=total,active_tasks_s=total/elapsed,
                    inclusive_tasks_s=total/(elapsed+setup),base_bytes=sum(before.values()),
                    setup_delta_bytes=extra,setup_amplification=sum(extra.values())/sum(before.values()),
                    final_bytes=storage(root),peak_outstanding=peak,wait_p50_s=quantile(waits,.5),
                    decision_p99_s=quantile(decisions,.99),land_p99_s=quantile(ends,.99) if ends else None,
                    stale_p50=quantile([e["stale_by"] for e in events],.5),
                    drain_s=max(e["end_s"] for e in events)-max(e["arrival_s"] for e in events),
                    checks_per_landing=len(checks)/total if total else None,
                    verifier_s=sum(c["end_s"]-c["begin_s"] for c in checks),
                    stale_rejections=sum(e["status"]=="stale_main" for e in events),
                    attempts_per_task=len(events)/len(tasks),assemblies=assemblies,
                    text_rejects=sum(not a["clean"] for a in assemblies),
                    text_splits=sum(not a["clean"] and len(a["ids"])>1 for a in assemblies),
                    semantic_splits=sum(c["status"]=="semantic" and len(c["ids"])>1 for c in checks),
                    checks=checks,events=events)


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine",choices=BACKENDS,default="git")
    p.add_argument("--modes",nargs="+",choices=MODES,default=["pooled"])
    p.add_argument("--policies",nargs="+",choices=POLICIES,default=["serial_queue"])
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--rounds",type=int,default=3)
    p.add_argument("--delay",type=float,default=.05)
    p.add_argument("--kind",choices=["independent","hot","linked"],default="independent")
    p.add_argument("--seed",type=int,default=1)
    p.add_argument("--retries",type=int,default=3)
    p.add_argument("--rate",type=float,default=0)
    p.add_argument("--batch",type=int,default=4)
    p.add_argument("--verify-slots",type=int,default=4)
    p.add_argument("--conflict-mode",choices=["none","textual","semantic"],default="none")
    p.add_argument("--conflict-rate",type=float,default=0.)
    p.add_argument("--backoff-ms",type=float,default=0.)
    args = vars(p.parse_args())
    modes, policies = args.pop("modes"),args.pop("policies")
    for mode in modes:
        for policy in policies:
            try:
                result = replay(mode,policy=policy,**args)
            except Exception as exc:
                result = dict(valid=False,unsupported=isinstance(exc,NotImplementedError),error=str(exc))
            print(json.dumps(dict(mode=mode,policy=policy,**args,**result)),flush=True)
