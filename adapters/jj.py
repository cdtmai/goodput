"""Jujutsu backend (task C1): Git object store, not colocated, one `jj workspace` per worker.

jj has no compare-and-swap for a bookmark. Two writers that start from the same operation
both succeed and leave `main` conflicted, so publish() takes a file lock in the repository.
That is atomic among all writers that publish through this adapter, in any process. A writer
running jj directly ignores the lock; Git's update-ref has no such gap. Each jj command is a
new process, so timings include process startup.

Set JJ_BIN to use a jj that is not on PATH.
"""
import os
import re
import shutil
import subprocess
from contextlib import contextmanager

NAME = "jj"
EXECUTABLE = "jj"
INSTALL_URL = "https://docs.jj-vcs.dev/latest/install-and-setup/"
CAPABILITIES = {"implemented": True, "task": "C1"}


def executable():
    return shutil.which(os.environ.get("JJ_BIN") or EXECUTABLE)


def environment():
    """Ignore the user's jj and Git configuration."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("JJ_", "GIT_"))}
    env.update(JJ_CONFIG=os.devnull, JJ_USER="Replay", JJ_EMAIL="worker@example.invalid",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", LC_ALL="C")
    return env


class JujutsuBackend:
    name = NAME

    def __init__(self, root, mode):
        if mode in ("clone", "reflink"):
            raise NotImplementedError(f"jj adapter has no {mode} mode; it only uses jj workspaces")
        self.exe = executable()
        if not self.exe:
            raise NotImplementedError(f"jj is not installed: {INSTALL_URL}")
        self.root, self.mode = root, mode
        self.main = root / "main"
        self.env = environment()
        self.version = self.jj(root, "--version").stdout.strip() + " (Git store, not colocated)"

    def run(self, args, cwd, label):
        p = subprocess.run(args, cwd=cwd, env=self.env, capture_output=True, text=True, timeout=90)
        if p.returncode:
            raise RuntimeError(f"{label}: {p.stderr} {p.stdout}")
        return p

    def jj(self, cwd, *args):
        label = " ".join(a for a in args[:3] if not a.startswith("-"))
        return self.run([self.exe, "--no-pager", "--color=never", *args], cwd, label)

    def log(self, cwd, revset, template, *flags):
        return self.jj(cwd, *flags, "log", "--no-graph", "-r", revset, "-T", template).stdout

    def query(self, revset, template):
        """Read through the canonical checkout without touching its working copy."""
        return self.log(self.main, revset, template, "--ignore-working-copy")

    def init_repo(self):
        self.jj(self.root, "git", "init", "--no-colocate", str(self.main))

    def snapshot(self):
        self.base = self.commit(self.main, "base")
        self.jj(self.main, "bookmark", "set", "main", "-r", self.base)
        return self.base

    def create_workspace(self, wid):
        ws = self.root / f"w{wid}"
        self.jj(self.main, "workspace", "add", "--name", f"w{wid}",
                "-r", self.base, str(ws))
        return ws

    def refresh(self, ws, rev):
        # Snapshot scratch files into the old change, then drop that change.
        old = self.log(ws, "@", "commit_id")
        self.jj(ws, "new", rev)
        self.jj(ws, "abandon", "-r", f"{old} & mutable() & ~::bookmarks() & ~::working_copies()")

    def commit(self, ws, message):
        self.jj(ws, "commit", "-m", message)
        return self.log(ws, "@-", "commit_id")

    def assemble(self, parent, changes):
        tip = parent
        for _, rev in changes:
            said = self.jj(self.main, "duplicate", rev, "--onto", tip).stderr
            copy = re.search(r"Duplicated \S+ as \S+ ([0-9a-f]+)", said)
            if not copy:
                raise RuntimeError(f"duplicate: {said}")
            tip = copy.group(1)
            if self.query(tip, "conflict") == "true":
                self.refresh(self.main, parent)
                return False
        # Leave the combined files uncommitted on top of parent, for the runner to commit.
        self.refresh(self.main, parent)
        self.jj(self.main, "restore", "--from", tip)
        return True

    def _tree(self, revision):
        """The Git tree of a commit: jj templates do not expose a content identity."""
        store = self.main / ".jj" / "repo" / "store" / "git"
        return self.run(["git", f"--git-dir={store}", "rev-parse", "--verify",
                         revision + "^{tree}"], self.root, "rev-parse").stdout.strip()

    def tree(self, ws):
        state = self.log(ws, "@", 'if(empty, "empty", "dirty") ++ " " ++ if(conflict, "conflict", "ok")')
        if state != "empty ok":
            raise RuntimeError(f"unverifiable checkout: {state}")
        return self._tree(self.log(ws, "@-", "commit_id"))

    def _head(self):
        head = self.query('bookmarks(exact:"main")', 'commit_id ++ "\\n"').split()
        if len(head) != 1:
            raise RuntimeError(f"main is conflicted or missing: {head}")
        return head[0]

    @contextmanager
    def publication_lock(self):
        """Exclusive across instances, threads and processes; freed if the holder dies."""
        import fcntl  # POSIX only; imported here so the Git backend loads without it.
        with open(self.main / ".jj" / "goodput-publish.lock", "a") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield

    def publish(self, ws, revision, expected, tree):
        facts = self.query(revision, 'parents.map(|c| c.commit_id()).join(",") ++ " " ++ conflict')
        if facts != f"{expected} false" or self._tree(revision) != tree:
            raise RuntimeError("wrong parent, unresolved conflict or unverified tree")
        with self.publication_lock():
            if self._head() != expected:
                return False
            self.jj(self.main, "--ignore-working-copy", "bookmark", "set", "main", "-r", revision)
            # A writer outside the lock can still interfere: never credit that publication.
            if self._head() != revision:
                raise RuntimeError("main moved during publication")
        return True

    def audit(self, head, tree):
        self.refresh(self.main, head)
        if self._head() != head or self.tree(self.main) != tree:
            raise RuntimeError("unverified canonical main")
