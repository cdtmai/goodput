import math
import random

def fixture(repo, kind, n, seed):
    rng = random.Random(seed)
    patches = []
    if kind == "linked":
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
            api = (repo / ("unit" + name[6:])).read_text().splitlines()
            returned = 5000 if "ms" in api else 5
            seconds = returned if "expects_s" in rows[name] else returned / 1000
            if seconds != 5:
                return "semantic"
    return "ok"


def quantile(values, q):
    return sorted(values)[math.ceil(q * len(values))-1]


