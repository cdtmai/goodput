"""Finite fixed-rate or closed-loop replay against a common publication contract."""
import argparse
import json
import os
import platform
import queue
import random
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter as clock, sleep

from packing import domain, incompatible, extend
from vcs import venue_class, backend, opened, limits, BACKENDS, git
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
        # The Pijul adapter keeps its store and parent records at the top of the root.
        bucket = ("metadata" if {".git",".jj",".pijul",".oak"} & set(parts) or parts[0] in ("store","parents") else
                  "caches" if set(parts) & {"node_modules","target",".venv","__pycache__"}
                  else "files")
        counts[bucket] += st.st_blocks * 512
    return counts


def replay(mode,workers,rounds,delay,kind="independent",seed=1,retries=0,
           policy="serial_queue",batch=4,rate=0.,engine="git",verify_slots=4,
           conflict_mode="none", conflict_rate=0., backoff_ms=0.,
           greedy=False, disjoint=False, smoke_ms=0., probe="published", keep_trees=None):
    if not 0<=smoke_ms<=1000 or ((disjoint or smoke_ms) and not greedy):
        raise ValueError("smoke and disjoint require greedy packing")
    if probe not in ("published","prefix") or (probe=="prefix" and not smoke_ms):
        raise ValueError("probe is published or prefix; prefix needs smoke_ms")
    if keep_trees is not None:
        # Resolve the directory only: a symlink at the target itself, dangling or not, already exists.
        keep_trees = Path(keep_trees)
        keep_trees = keep_trees.parent.resolve()/keep_trees.name
        if probe!="prefix" or os.path.lexists(keep_trees):
            raise ValueError("keep_trees needs the prefix probe and a path that does not exist yet")
    if greedy and kind in ("producer_first","readers_first"):
        raise ValueError("fanout is a static order control")
    if greedy and (engine!="git" or mode!="pooled" or policy!="batched_queue"):
        raise ValueError("greedy requires pooled Git batched_queue")
    n = workers
    # Decided before any work: whether a queue forms a group depends on timing, and a run that
    # happened to publish one change at a time must not pass for a batched one.
    if policy=="batched_queue" and batch>getattr(BACKENDS.get(engine),"max_group",batch):
        raise NotImplementedError(f"{engine} cannot combine unmerged proposals, so it has no batched queue")
    if (not 0<=backoff_ms<=1000 or mode not in MODES or policy not in POLICIES or kind not in ("independent","hot","linked","producer_first","readers_first")
            or not 1<=n<=100 or not 1<=rounds<=20 or not 0<=delay<=10
            or not 0<=retries<=100 or not 1<=batch<=100 or not 1<=verify_slots<=100
            or not (rate==0 or .1<=rate<=10000)):
        raise ValueError("invalid workload or option outside local limits")
    with tempfile.TemporaryDirectory(prefix="goodput-") as tmp, opened(engine,Path(tmp),mode,backend) as v:  # matched.py replaces backend
        root = Path(tmp)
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
        assemblies, probes, deferred = [], [], []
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
            requested = now()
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
                                   verifier_wait_ms=1000*(begin-requested),expected_main=old,tree=tree))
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

        def pack(candidates):
            snap = state[0]
            parent = tip = snap[0]
            group, seen, conflicts = [], set(), []
            for e in candidates:
                name = tasks[e["task"]][0]
                if len(group)==batch or (disjoint and domain(name) in seen):
                    deferred.append(e)
                    continue
                e.setdefault("begin_s",now())
                e["stale_by"] = len(snap[2])-e["generation"]
                record = dict(task=e["task"],attempt=e["attempt"],parent=parent,
                              begin_s=now())
                probes.append(record)
                if smoke_ms and probe=="published":
                    sleep(smoke_ms/1000)
                    if incompatible(v,parent,name):
                        record.update(status="smoke_reject",end_s=now())
                        finish([e],"smoke_reject")
                        continue
                new = extend(v,parent,tip,e)
                if new is None:
                    record.update(status="text_conflict",end_s=now())
                    conflicts.append(e)
                    continue
                if probe=="prefix":
                    # The targeted check reads the tree that would be published: prefix plus this edit.
                    record.update(batch=[g["task"] for g in group],commit=new,
                                  tree=git(v.main,"rev-parse",new+"^{tree}").stdout.strip())
                    sleep(smoke_ms/1000)
                    if incompatible(v,new,name):
                        if tip==parent:
                            record.update(status="smoke_reject",end_s=now())
                            finish([e],"smoke_reject")
                        else:
                            # Not classified against an unpublished prefix: test again on a fresh parent.
                            record.update(status="smoke_defer",end_s=now())
                            deferred.append(e)
                        continue
                record.update(status="admit",end_s=now())
                tip = new
                group.append(e)
                seen.add(domain(name))
            if group:
                v.refresh(v.main,tip)
                assemblies.append(dict(ids=[e["task"] for e in group],clean=True))
                status = validate(v.main,tip,snap,group)
                if status=="semantic" and len(group)>1:
                    mid = len(group)//2
                    integrate(group[:mid])
                    integrate(group[mid:])
                elif status=="stale_main":
                    raise RuntimeError("unexpected external writer")
                else:
                    finish(group,status)
            # Hold conflicting writers until the compatible group has published.
            finish(conflicts,"text_conflict")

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
                while done<n or deferred:
                    e = deferred.pop(0) if deferred else pending.get()
                    if e is None:
                        done += 1
                        continue
                    group = [e]
                    if greedy:
                        group.extend(deferred)
                        deferred.clear()
                    while policy=="batched_queue" and len(group)<(n if greedy else batch):
                        try:
                            item = pending.get_nowait()
                        except queue.Empty:
                            break
                        if item is None:
                            done += 1
                        else:
                            group.append(item)
                    if greedy:
                        pack(group)
                    else:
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
        for e in events:
            e["pool_wait_ms"] = 1000*(e["start_s"]-e["arrival_s"]) if e["attempt"]==1 else None
            e["queue_wait_ms"] = None if optimistic else 1000*(e["begin_s"]-e["submit_s"])
        pool = [e["pool_wait_ms"] for e in events if e["attempt"]==1]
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
        transport = {"transport_s":v.transport_costs()} if hasattr(v,"transport_costs") else {}
        result = dict(**transport,valid=True,limits=list(getattr(v,"limits",())),version=v.version,
                    venue_class=venue_class(engine),host=platform.system(),setup_s=setup,
                    active_s=elapsed,verified=total,active_tasks_s=total/elapsed,
                    inclusive_tasks_s=total/(elapsed+setup),base_bytes=sum(before.values()),
                    setup_delta_bytes=extra,setup_amplification=sum(extra.values())/sum(before.values()),
                    final_bytes=storage(root),peak_outstanding=peak,wait_p50_s=quantile(waits,.5),
                    pool_p99_ms=quantile(pool,.99),
                    queue_p99_ms=None if optimistic else 1000*quantile(waits,.99),
                    decision_p99_s=quantile(decisions,.99),land_p99_s=quantile(ends,.99) if ends else None,
                    stale_p50=quantile([e["stale_by"] for e in events],.5),
                    drain_s=max(e["end_s"] for e in events)-max(e["arrival_s"] for e in events),
                    checks_per_landing=len(checks)/total if total else None,
                    verifier_s=sum(c["end_s"]-c["begin_s"] for c in checks),
                    stale_rejections=sum(e["status"]=="stale_main" for e in events),
                    attempts_per_task=len(events)/len(tasks),assemblies=assemblies,probes=probes,
                    text_rejects=sum(not a["clean"] for a in assemblies)+sum(p["status"]=="text_conflict" for p in probes),
                    text_splits=sum(not a["clean"] and len(a["ids"])>1 for a in assemblies),
                    semantic_splits=sum(c["status"]=="semantic" and len(c["ids"])>1 for c in checks),
                    checks=checks,events=events)
        if keep_trees is not None:
            # Written after every measurement. One ref per probe keeps its commit in the bundle.
            kept = [(i,p["commit"]) for i,p in enumerate(probes) if "commit" in p]
            for i,commit in kept:
                git(v.main,"update-ref",f"refs/probes/{i}",commit)
            if kept:
                # git overwrites an existing bundle, so build it beside the target and link it into
                # place: the link fails if the path appeared during the replay.
                with tempfile.TemporaryDirectory(dir=keep_trees.parent) as staging:
                    built = Path(staging)/"trees.bundle"
                    git(v.main,"bundle","create",str(built),"--glob=refs/probes/*")
                    os.link(built,keep_trees)
        return result


if __name__=="__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--engine",choices=BACKENDS,default="git")
    p.add_argument("--modes",nargs="+",choices=MODES,default=["pooled"])
    p.add_argument("--policies",nargs="+",choices=POLICIES,default=["serial_queue"])
    p.add_argument("--workers",type=int,default=4)
    p.add_argument("--rounds",type=int,default=3)
    p.add_argument("--delay",type=float,default=.05)
    p.add_argument("--kind",choices=["independent","hot","linked","producer_first","readers_first"],default="independent")
    p.add_argument("--seed",type=int,default=1)
    p.add_argument("--retries",type=int,default=3)
    p.add_argument("--rate",type=float,default=0)
    p.add_argument("--batch",type=int,default=4)
    p.add_argument("--verify-slots",type=int,default=4)
    p.add_argument("--conflict-mode",choices=["none","textual","semantic"],default="none")
    p.add_argument("--conflict-rate",type=float,default=0.)
    p.add_argument("--backoff-ms",type=float,default=0.)
    p.add_argument("--greedy",action="store_true")
    p.add_argument("--disjoint",action="store_true")
    p.add_argument("--smoke-ms",type=float,default=0.)
    p.add_argument("--probe",choices=["published","prefix"],default="published")
    p.add_argument("--keep-trees",help="write the commits the prefix probe checked to this new Git bundle")
    args = vars(p.parse_args())
    modes, policies = args.pop("modes"),args.pop("policies")
    for mode in modes:
        for policy in policies:
            try:
                result = replay(mode,policy=policy,**args)
            except Exception as exc:
                result = dict(valid=False,unsupported=isinstance(exc,NotImplementedError),error=str(exc),
                              limits=limits(args["engine"]),venue_class=venue_class(args["engine"]))
            print(json.dumps(dict(mode=mode,policy=policy,**args,**result)),flush=True)
