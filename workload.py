import math
import random

def fixture(repo, kind, n, seed, conflict_mode="none", conflict_rate=0.):
    rng = random.Random(seed)
    patches = []
    if conflict_mode not in ("none", "textual", "semantic") or not 0 <= conflict_rate <= .5:
        raise ValueError("invalid conflict controls")
    if conflict_mode == "none" and conflict_rate:
        raise ValueError("choose a conflict mode")
    if conflict_mode != "none":
        if kind != "independent":
            raise ValueError("use independent as the controlled baseline")
        pairs = int(n * conflict_rate)
        for j in range(pairs):
            if conflict_mode == "semantic":
                patches.extend([(f"unit{j}", "ms"), (f"caller{j}", "expects_s")])
            else:
                (repo / f"unused{j}").write_text("base\n")
                patches.extend([(f"registry{j}", f"left{j}"), (f"registry{j}", f"right{j}")])
        patches.extend((f"registry{k}", f"entry{k}") for k in range(2*pairs,n))
    elif kind in ("producer_first","readers_first"):
        if n < 3:
            raise ValueError("fanout needs at least three tasks")
        patches = [("unit0","ms")] + [(f"caller0_{i}","expects_s") for i in range(n-1)]
        if kind=="readers_first":
            patches.append(patches.pop(0))
    elif kind == "linked":
        if n % 2:
            raise ValueError("linked requires an even worker count")
        for j in range(n // 2):
            # A changes the unit, B adds a reader assuming the original unit.
            patches.extend([(f"unit{j}", "ms"), (f"caller{j}", "expects_s")])
    else:
        for j in range(n):
            k = j if kind == "independent" else rng.choices(
                range(n), weights=[(i+1)**-1.2 for i in range(n)])[0]
            patches.append((f"registry{k}", f"entry{j}"))
    for filename, _ in patches:
        (repo / filename).write_text("base\n")
    if kind not in ("producer_first","readers_first"):
        rng.shuffle(patches)
    return patches


def verify(repo, expected):
    rows = {}
    for name, value in expected:
        rows.setdefault(name, set()).add(value)
    for name, values in rows.items():
        if set((repo / name).read_text().splitlines()) != values | {"base"}:
            return "missing_write"
    for name in rows:
        if name.startswith("caller"):
            api = (repo / ("unit" + name[6:].split("_")[0])).read_text().splitlines()
            returned = 5000 if "ms" in api else 5
            seconds = returned if "expects_s" in rows[name] else returned / 1000
            if seconds != 5:
                return "semantic"
    return "ok"


def quantile(values, q):
    return sorted(values)[math.ceil(q * len(values))-1]


