"""Compare admission limits with the same independent requests."""
import json
from queue_run import replay, POLICIES


def cases():
    for rate in (120,250):
        for i,policy in enumerate(POLICIES):
            for workers in ((10,50) if (i+int(rate==250))%2==0 else (50,10)):
                yield dict(mode="pooled",workers=workers,rounds=200//workers,rate=rate,
                           seed=1,delay=0,policy=policy,batch=4,retries=6,verify_slots=4,
                           backoff_ms=5 if policy=="optimistic_rebase" else 0,engine="git")


if __name__=="__main__":
    for opts in cases():
        print(json.dumps(dict(**opts,**replay(**opts))),flush=True)
