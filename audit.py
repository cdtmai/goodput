"""Check the full sweep design and regenerate the numbers from raw traces."""
import argparse
import json
import math
from pathlib import Path
from sweep import matrix
import pools
import strategies
import fanout
from workload import quantile

DESIGNS = {"pools": pools.cases, "strategies": strategies.cases, "fanout": fanout.cases}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def audit(path, suite):
    rows = [json.loads(line) for line in Path(path).read_text().splitlines()]
    require(rows, "empty file")
    expected = (list(DESIGNS[suite]()) if suite in DESIGNS else
                list(matrix(suite, rows[0]["seed"], rows[0]["engine"])))
    require(len(rows)==len(expected), "incomplete matrix")
    for r, opts in zip(rows, expected):
        require(r["valid"] and all(r[k]==v for k,v in opts.items()), "unexpected cell")
        n = r["workers"] * r["rounds"]
        events, checks = r["events"], r["checks"]
        last = {e["task"]:e for e in events}
        landed = [e for e in events if e["status"]=="ok"]
        ids = {e["task"] for e in landed}
        require(set(last)==set(range(n)), "missing tasks")
        require(len(landed)==len(ids)==r["verified"] and
                all(e["tree"] and e["main"] and e==last[e["task"]] for e in landed),
                "credit mismatch")
        require(sorted((i,c["tree"]) for c in checks if c["status"]=="ok" for i in c["ids"])
                == sorted((e["task"],e["tree"]) for e in landed), "unverified publication")
        require(math.isclose(len(ids)/r["active_s"],r["active_tasks_s"]), "bad rate")
        if ids:
            require(math.isclose(len(checks)/len(ids),r["checks_per_landing"]), "bad checks")
        if suite in DESIGNS:
            first = [e for e in events if e["attempt"]==1]
            require(len(first)==n and all(math.isclose(e["pool_wait_ms"],1000*(e["start_s"]-e["arrival_s"]))
                                           for e in first), "pool attribution")
            require(math.isclose(r["pool_p99_ms"],quantile([e["pool_wait_ms"] for e in first],.99)), "pool p99")
            if r["policy"]!="optimistic_rebase":
                require(all(math.isclose(e["queue_wait_ms"],1000*(e["begin_s"]-e["submit_s"]))
                            for e in events), "queue attribution")
            if suite=="strategies":
                require(len(ids)==(28 if r["conflict_mode"]=="semantic" else 40), "lost compatible tasks")
                if r["greedy"]:
                    probes = r["probes"]
                    require(sorted((e["task"],e["attempt"]) for e in events)==
                            sorted((p["task"],p["attempt"]) for p in probes), "missing probe")
                    require(r["text_splits"]==0,"unexpected text split")
            if suite=="fanout":
                require(len(ids)==(1 if r["kind"]=="producer_first" else 5), "order control")
        assemblies = r["assemblies"]
        if r["policy"]!="optimistic_rebase":
            require([a["ids"] for a in assemblies if a["clean"]]==[c["ids"] for c in checks],
                    "check on failed assembly or missing check")
        require(sum(not a["clean"] for a in assemblies)+sum(p["status"]=="text_conflict" for p in r.get("probes",[]))==r["text_rejects"], "text count")
        require(sum(not a["clean"] and len(a["ids"])>1 for a in assemblies)==r["text_splits"],
                "text split count")
        require(sum(c["status"]=="semantic" and len(c["ids"])>1 for c in checks)
                ==r["semantic_splits"], "semantic split count")
    return rows


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("suite",choices=["load","conflicts",*DESIGNS])
    p.add_argument("file")
    args=p.parse_args()
    print("mode fraction offered policy cap landed tasks/s p99_s peak drain_s checks per_land text_rejects text_splits semantic_splits")
    for r in audit(args.file,args.suite):
        print(r.get("conflict_mode","none"),r.get("conflict_rate",0),r.get("rate",0),r["policy"],
              r.get("batch",1),r["verified"],round(r["active_tasks_s"],2),round(r["land_p99_s"],3)
              if r["verified"] else "-",r["peak_outstanding"],round(r["drain_s"],2),
              len(r["checks"]),round(r["checks_per_landing"],2) if r["verified"] else "-",
              r["text_rejects"],r["text_splits"],r["semantic_splits"])
