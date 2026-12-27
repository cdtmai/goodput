"""Hold publication order fixed with one worker and six immutable proposals."""
import json
from queue_run import replay


def cases():
    for kind in ("producer_first","readers_first"):
        yield dict(kind=kind,mode="pooled",workers=1,rounds=6,delay=0,policy="serial_queue")


if __name__=="__main__":
    for opts in cases():
        print(json.dumps(dict(**opts,**replay(**opts))),flush=True)
