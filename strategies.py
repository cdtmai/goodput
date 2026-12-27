"""Rotate order within each fixed seed and workload."""
import json
from queue_run import replay


def cases():
    for seed in (1,2,3):
        for mode in ("textual","semantic"):
            variants = [(4,False,False,0),(8,False,False,0),(4,True,False,0),(8,True,False,0)]
            if mode=="semantic":
                variants.extend([(8,True,True,0),(8,True,False,2),(8,True,True,2)])
            k = (seed-1)*2 % len(variants)
            for cap,greedy,disjoint,ms in variants[k:]+variants[:k]:
                yield dict(workers=10,rounds=4,mode="pooled",engine="git",seed=seed,
                           rate=120,retries=6,policy="batched_queue",delay=.05,batch=cap,
                           greedy=greedy,disjoint=disjoint,smoke_ms=ms,
                           conflict_mode=mode,conflict_rate=.30)


if __name__=="__main__":
    for opts in cases():
        print(json.dumps(dict(**opts,**replay(**opts))),flush=True)
