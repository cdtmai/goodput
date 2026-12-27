"""Finite load and collision trials. Run sequentially on an idle host."""
import argparse
import json
from queue_run import replay, POLICIES
from vcs import BACKENDS


def matrix(suite, seed, engine):
    base = dict(mode="pooled", engine=engine, workers=10, seed=seed, kind="independent",
                retries=6, verify_slots=4)
    if suite=="load":
        for rate in (30,60,120,250):
            for policy in POLICIES:
                yield dict(**base, policy=policy, rounds=20, rate=rate, delay=0,
                           batch=4, backoff_ms=5 if policy=="optimistic_rebase" else 0)
    else:
        for mode in ("semantic","textual"):
            for fraction in (.15,.30):
                for batch in (1,4,8):
                    yield dict(**base, policy="serial_queue" if batch==1 else "batched_queue",
                               rounds=4, rate=120, delay=.05, batch=batch,
                               conflict_mode=mode, conflict_rate=fraction)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("suite",choices=["load","conflicts"])
    p.add_argument("--seed",type=int,default=1)
    p.add_argument("--engine",choices=BACKENDS,default="git")
    a=p.parse_args()
    for opts in matrix(a.suite,a.seed,a.engine):
        print(json.dumps(dict(**opts,**replay(**opts))),flush=True)
