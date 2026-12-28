import collections, json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

def trial(extra, commits):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="p",
                   GIT_AUTHOR_EMAIL="p@example.invalid", GIT_COMMITTER_NAME="p",
                   GIT_COMMITTER_EMAIL="p@example.invalid", GIT_TRACE2_EVENT=str(root / "trace"))
        def git(cwd, *a):
            return subprocess.run(["git", *a], cwd=cwd, env=env, capture_output=True, text=True, timeout=90)
        main = root / "main"; main.mkdir()
        git(main, "init", "-q", "-b", "main")
        for k, v in extra: git(main, "config", k, v)
        for i in range(10): (main / f"f{i}").write_text("base\n")
        git(main, "add", "."); git(main, "commit", "-qm", "base")
        slots = []
        for i in range(10):
            git(main, "worktree", "add", "-q", "--detach", str(root / f"w{i}")); slots.append(root / f"w{i}")
        def work(i):
            errors = []
            for n in range(commits):
                (slots[i] / f"f{i}").write_text(f"{i} {n}\n")
                p = git(slots[i], "commit", "-qam", f"{i}-{n}")
                if p.returncode: errors.append(p.stderr.strip().splitlines()[0])
            return errors
        with ThreadPoolExecutor(10) as pool:
            errors = sum(pool.map(work, range(10)), [])
        names = collections.Counter()
        for line in (root / "trace").read_text(errors="replace").splitlines():
            try: e = json.loads(line)
            except ValueError: continue
            if e.get("event") == "child_start":
                argv = " ".join(e.get("argv", []))
                for key in ("maintenance run", "gc --auto", "repack", "prune-packed", "git prune "):
                    if key in argv: names[key] += 1
        return errors, names

CONFIGS = {"default": [], "auto off": [("maintenance.auto", "false"), ("gc.auto", "0")]}
import datetime
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
pairs, commits = int(sys.argv[1]), int(sys.argv[2])
for pair in range(pairs):
    order = list(CONFIGS)
    if pair % 2 == 0: order.reverse()
    for label in order:
        start, load = now(), os.getloadavg()[0]
        errors, names = trial(CONFIGS[label], commits)
        print(json.dumps(dict(pair=pair, config=label, commits=10 * commits, start_utc=start, load_before=round(load, 1),
                              errors=len(errors), kinds=collections.Counter(errors).most_common(),
                              maintenance_children=names)), flush=True)
