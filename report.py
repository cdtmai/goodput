"""Summarise one JSONL replay file. Optional plots require matplotlib."""
import argparse
import json
from collections import defaultdict
from statistics import median

from vcs import one_venue


def frontier(points):
    # Each tuple is (verified tasks/s, p99 decision seconds, extra bytes).
    def dominates(a,b):
        return a != b and a[0]>=b[0] and a[1]<=b[1] and a[2]<=b[2]
    return {k for k,b in points.items() if not any(dominates(a,b) for a in points.values())}


def flatten(rows):
    rows = list(rows)
    one_venue(rows)
    groups = defaultdict(list)
    for r in rows:
        groups[r["workload"],r["workers"]].append(r)
    for (work,n), batch in sorted(groups.items()):
        modes = defaultdict(dict)
        for r in batch:
            m = modes[r["mode"]]
            if r["seed"] in m:
                raise ValueError("duplicate cell and seed")
            m[r["seed"]] = r
        if len({frozenset(m) for m in modes.values()}) > 1:
            raise ValueError("pair the same seeds")
        points = {}
        for name, runs in modes.items():
            if not all(r["valid"] for r in runs.values()):
                print(work,n,name,"INELIGIBLE")
                continue
            points[name] = tuple(median(r[k] for r in runs.values())
                                 for k in ("goodput_per_s","p99_s","extra_bytes"))
        best = frontier(points) if set(points)==set(modes) and len(points)>1 else set()
        for name, vals in points.items():
            yield work,n,name,len(modes[name]),*vals,name in best


def plot(data, path):
    import matplotlib.pyplot as plt
    names = sorted({r[0] for r in data})
    fig, axes = plt.subplots(len(names),3,figsize=(13,3.6*len(names)),squeeze=False)
    for work,(speed,tail,pareto) in zip(names,axes):
        for mode,color in [("clone","#18386b"),("worktree","#b54318"),("serial-setup","#188360")]:
            rows = [r for r in data if r[0]==work and r[2]==mode]
            if not rows:
                continue
            for ax,col in [(speed,4),(tail,5)]:
                ax.plot([r[1] for r in rows],[r[col] for r in rows],"o-",color=color,label=mode)
                ax.set_xlabel("Workers")
            for _,n,_,_,g,t,d,best in rows:
                pareto.scatter(t,g,color=color,marker="o" if best else "x")
                pareto.annotate(str(n),(t,g),xytext=(3,4),textcoords="offset points")
        speed.set_title(work+" / verified tasks per second")
        speed.legend()
        tail.set_title("p99 decision time (seconds)")
        pareto.set_title("Verified tasks/s vs decision time")
        pareto.set_xlabel("p99 seconds   /   labels = workers")
        pareto.margins(x=.20, y=.20)
    fig.suptitle("Scripted Git bursts    •    Circles in right column mark non-dominated setups at equal load, including disk")
    fig.tight_layout()
    fig.savefig(path)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file")
    p.add_argument("--plot")
    args=p.parse_args()
    with open(args.file) as f:
        data=list(flatten(map(json.loads,f)))
    print("workload workers mode repeats verified/s p99_s extra_MiB frontier")
    for w,n,m,k,g,t,d,b in data:
        print(w,n,m,k,round(g,2),round(t,4),round(d/2**20,2),b)
    if args.plot:
        plot(data,args.plot)
