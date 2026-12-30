"""Adapter boundary. Work only in disposable repositories owned by the runner."""
import os
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol

from adapters import CHALLENGERS
from adapters.gitbutler import GitButlerBackend
from adapters.jj import JujutsuBackend
from adapters.oak import OakBackend
from adapters.pijul import PijulBackend
from adapters.sapling import SaplingBackend


class VCSBackend(Protocol):
    name: str
    main: Path
    version: str
    base: str

    def init_repo(self) -> None: ...
    def snapshot(self) -> str: ...
    def create_workspace(self, wid: int) -> Path: ...
    def refresh(self, ws: Path, rev: str) -> None: ...
    def commit(self, ws: Path, message: str) -> str: ...
    def assemble(self, parent: str, changes: list) -> bool: ...
    def tree(self, ws: Path) -> str: ...
    def publish(self, ws: Path, revision: str, expected: str, tree: str) -> bool: ...
    def audit(self, head: str, tree: str) -> None: ...


# Where a backend's work happens. Results from different classes are never ranked together.
VENUE_CLASSES = ("local_vcs",     # a version-control tool on local disk
                 "local_forge",   # a self-hosted server on the same host, over loopback
                 "remote_forge")  # a hosted service across a network
# Missing access or credentials is not a venue: such a backend reports unsupported.


class ForgeBackend(VCSBackend, Protocol):
    """A backend that publishes through a server, so transport is part of the cost."""
    venue_class: str

    def transport_costs(self) -> dict:
        """Seconds spent so far, keyed rtt, push and ref_advance."""
        ...


ENV = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
ENV.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
           GIT_AUTHOR_NAME="Replay", GIT_COMMITTER_NAME="Replay",
           GIT_AUTHOR_EMAIL="worker@example.invalid", GIT_COMMITTER_EMAIL="worker@example.invalid",
           GIT_TERMINAL_PROMPT="0", LC_ALL="C")


def git(path, *args, check=True):
    p = subprocess.run(["git", *args], cwd=path, env=ENV, capture_output=True,
                       text=True, timeout=90)
    if check and p.returncode:
        raise RuntimeError(f"{args[0]}: {p.stderr} {p.stdout}")
    return p


def provision(root, main, ws, mode, base):
    if mode == "clone":
        git(root, "clone", "-q", "--no-local", str(main), str(ws))
    elif mode == "reflink":
        if sys.platform == "darwin":
            args = ["cp","-cR",str(main),str(ws)]
        elif sys.platform.startswith("linux"):
            args = ["cp","-R","--reflink=always",str(main),str(ws)]
        else:
            raise NotImplementedError("No strict copy-on-write method for this platform")
        result = subprocess.run(args, capture_output=True, text=True, timeout=90)
        if result.returncode:
            raise NotImplementedError(result.stderr.strip().replace(str(root),"<tmp>")[:240])
    else:
        git(main,"worktree","add","-q","--detach",str(ws),base)


class GitBackend:
    name = "git"
    venue_class = "local_vcs"

    def __init__(self, root, mode):
        self.root, self.mode = root, mode
        self.main = root / "main"
        self.version = git(root,"--version").stdout.strip()
        self.separate = mode in ("clone","reflink")

    def init_repo(self):
        self.main.mkdir()
        git(self.main, "init", "-q", "-b", "main")

    def snapshot(self):
        git(self.main,"add",".")
        git(self.main,"commit","-qm","base")
        self.base = git(self.main,"rev-parse","HEAD").stdout.strip()
        # The integration checkout stays detached. Only publish() advances main.
        git(self.main,"switch","-q","--detach",self.base)
        return self.base

    def create_workspace(self, wid):
        ws = self.root / f"w{wid}"
        provision(self.root,self.main,ws,self.mode,self.base)
        return ws

    def refresh(self, ws, rev):
        if self.separate and ws != self.main and rev != self.base:
            self._fetch(ws,self.main,rev)
        git(ws,"reset","--hard","-q",rev)

    @staticmethod
    def _fetch(dest, source, revision):
        git(dest,"fetch","-q","--no-tags","--no-write-fetch-head",str(source),revision)

    def commit(self, ws, message):
        git(ws,"commit","-qam",message)
        return git(ws,"rev-parse","HEAD").stdout.strip()

    def assemble(self, parent, changes):
        self.refresh(self.main,parent)
        for ws, rev in changes:
            if self.separate:
                self._fetch(self.main,ws,rev)
            pick = git(self.main,"cherry-pick","--no-commit",rev,check=False)
            if pick.returncode:
                if not git(self.main,"ls-files","-u").stdout:
                    raise RuntimeError(pick.stderr)
                self.refresh(self.main,parent)
                return False
        return True

    def tree(self, ws):
        if git(ws,"status","--porcelain","--untracked-files=all").stdout:
            raise RuntimeError("dirty verification checkout")
        return git(ws,"rev-parse","HEAD^{tree}").stdout.strip()

    def publish(self, ws, revision, expected, tree):
        if self.separate and ws != self.main:
            self._fetch(self.main,ws,revision)
        facts = git(self.main,"show","-s","--format=%P %T",revision).stdout.split()
        if facts != [expected,tree]:
            raise RuntimeError("wrong parent or unverified tree")
        p = git(self.main,"update-ref","refs/heads/main",revision,expected,check=False)
        if p.returncode:
            if git(self.main,"rev-parse","refs/heads/main").stdout.strip() != expected:
                return False
            raise RuntimeError(p.stderr)
        return True

    def audit(self, head, tree):
        self.refresh(self.main,head)
        if (git(self.main,"rev-parse","refs/heads/main").stdout.strip() != head or
                self.tree(self.main) != tree):
            raise RuntimeError("unverified canonical main")


# It extends GitBackend, so it can only be imported once that exists.
from adapters.git_http import GitHttpBackend  # noqa: E402

BACKENDS = {"git": GitBackend, "git-http": GitHttpBackend, "jj": JujutsuBackend, "pijul": PijulBackend,
            "sapling": SaplingBackend, "gitbutler": GitButlerBackend, "oak": OakBackend}


def limits(name):
    """A backend's weaker guarantees, available even when it could not be started."""
    return list(getattr(BACKENDS.get(name), "limits", ()))


@contextmanager
def opened(name, root, mode, make=None):
    """A backend that is closed before its root is removed, on success or failure.

    A backend that starts processes defines close(); the others need nothing.
    """
    v = (make or backend)(name, root, mode)
    try:
        yield v
    finally:
        getattr(v, "close", lambda: None)()


def venue_class(name):
    """None for a name that is not registered. Backends declare it; there is no default."""
    return BACKENDS[name].venue_class if name in BACKENDS else None


def one_venue(rows):
    """Call before comparing or aggregating records. Refuse unknown or mixed venue classes.

    A row without venue_class was recorded before the field existed and takes its backend's
    class. A row naming neither was recorded when Git was the only backend.
    """
    found = set()
    for r in rows:
        stated = r.get("venue_class")
        name = r.get("engine") or r.get("backend") or ("git" if stated is None else None)
        registered = venue_class(name)
        if registered not in VENUE_CLASSES or stated not in (None, registered):
            raise ValueError(f"unknown venue class for backend {name!r}: {stated!r}")
        found.add(registered)
    if len(found) > 1:
        raise ValueError(f"rows from different venue classes: {sorted(found)}")


def backend(name, root, mode) -> VCSBackend:
    if name in CHALLENGERS:
        module = CHALLENGERS[name]
        raise NotImplementedError(f"{name} adapter is not implemented yet (task {module.CAPABILITIES['task']})")
    return BACKENDS[name](root,mode)
