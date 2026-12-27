"""Git-only incremental packing for the single-file replay fixtures."""
from vcs import git


def domain(name):
    # The fixture explicitly declares each caller's unit dependency.
    if name.startswith("caller"):
        return "unit" + name[6:]
    return name


def incompatible(v, parent, name):
    if name.startswith("caller"):
        other, marker = domain(name), "ms"
    elif name.startswith("unit"):
        other, marker = "caller"+name[4:], "expects_s"
    else:
        return False
    return marker in git(v.main,"show",parent+":"+other).stdout.splitlines()


def extend(v, parent, tip, event):
    result = git(v.main,"merge-tree","--write-tree","--merge-base="+event["base"],
                 tip,event["change"],check=False)
    if result.returncode==1:
        return None
    if result.returncode:
        raise RuntimeError(result.stderr)
    tree = result.stdout.strip()
    return git(v.main,"commit-tree",tree,"-p",parent,"-m","pack task "+str(event["task"])).stdout.strip()
