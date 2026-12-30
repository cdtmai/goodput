"""Repeat a small open-loop comparison, or summarise an existing JSONL file."""
import json
import argparse
from statistics import median
from queue_run import replay, POLICIES
from vcs import one_venue


def run(delay=.05):
    for seed in (1,2,3):
        for kind in ("independent","hot"):
            opts = dict(workers=6,rounds=4,delay=delay,rate=30,seed=seed,kind=kind,
                        retries=6,mode="pooled",engine="git",batch=4,verify_slots=4)
            modes = POLICIES[seed-1:] + POLICIES[:seed-1]
            for policy in modes:
                result = replay(**opts,policy=policy)
                print(json.dumps(dict(policy=policy,**opts,**result)),flush=True)


def summary(path):
    with open(path) as f:
        raw = list(map(json.loads,f))
    one_venue(raw)
    if len(raw)!=18:
        raise ValueError("Expected 18 matched trials")
    for kind in ("independent","hot"):
        for policy in POLICIES:
            rows = [r for r in raw if r["kind"]==kind and r["policy"]==policy]
            if sorted(r["seed"] for r in rows)!=[1,2,3] or not all(r["valid"] for r in rows):
                raise ValueError("Invalid or unpaired trials")
            print(kind,policy,*(round(median(r[k] for r in rows),3)
                                for k in ("verified","active_tasks_s","checks_per_landing",
                                          "attempts_per_task","stale_rejections","drain_s")))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--summary")
    p.add_argument("--delay",type=float,default=.05)
    a=p.parse_args()
    if a.summary:
        print("workload policy verified tasks/s checks/landing attempts/task stale_rejections drain_s")
        summary(a.summary)
    else:
        run(a.delay)
