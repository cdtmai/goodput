"""Inspect a pinned Oak source tree without running its code or contacting a server.

Usage: python3 docs/oak/probe.py /path/to/oak-git-checkout
"""
import subprocess
import sys
from pathlib import Path


REVISION = "4177c2c9339e44daa5f52996d719d9be9f3bc783"


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                          text=True, check=True).stdout


def main(repo):
    repo = Path(repo)
    actual = git(repo, "rev-parse", "HEAD").strip()
    if actual != REVISION:
        raise SystemExit(f"expected {REVISION}; checkout is {actual}")
    paths = set(git(repo, "ls-tree", "-r", "--name-only", REVISION).splitlines())
    readme = git(repo, "show", f"{REVISION}:README.md")
    cargo = git(repo, "show", f"{REVISION}:Cargo.toml")
    print(f"Oak source revision: {actual}")
    print(f"Tracked files: {len(paths)}")
    print(f"README mentions server/: {'server/' in readme}")
    print(f"Tracked files under server/: {sum(p.startswith('server/') for p in paths)}")
    print("Workspace members line:", next((s.strip() for s in cargo.splitlines()
                                           if s.strip().startswith('members =')), 'not found'))
    if any(p.startswith("server/") for p in paths):
        print("A server directory exists; inspect its build and startup instructions.")
    else:
        print("No server source in this tree. Local server capability remains unverified.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python3 docs/oak/probe.py /path/to/oak-git-checkout")
    main(sys.argv[1])
