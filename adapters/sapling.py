"""Sapling backend (task C4): `sl` on a native Git repository, one `sl worktree` per worker.

Canonical `main` is `refs/heads/main`, so publication is the Git backend's own: the parent
and tree are read from the commit, and `git update-ref <new> <expected>` moves the ref.
Sapling supplies workspaces, commits and reassembly. This is Git-compatible mode only:
no Sapling server and no virtual filesystem. Each command is a new process, so timings
include process startup.

Set SL_BIN to use an `sl` that is not on PATH. Check that `sl` is Sapling.
"""
import atexit
import os
import shutil
import subprocess
import tempfile

NAME = "sapling"
EXECUTABLE = "sl"
INSTALL_URL = "https://sapling-scm.com/docs/introduction/installation"
CAPABILITIES = {"implemented": True, "task": "C4"}


def executable():
    found = shutil.which(os.environ.get("SL_BIN") or EXECUTABLE)
    if not found:
        return None
    # The client later runs from the temporary repository.
    # Joined, not normalised: collapsing `..` as text would break a path through a symlink.
    found = os.path.join(os.getcwd(), found)
    try:
        version = subprocess.run([found, "--version"], capture_output=True, text=True, timeout=90)
    except (OSError, subprocess.TimeoutExpired):  # it cannot be launched, or it hangs
        return None
    return found if not version.returncode and version.stdout.startswith("Sapling ") else None


def environment(home):
    """Ignore the user's Sapling and Git configuration."""
    env = {k: v for k, v in os.environ.items() if k == "GIT_ALLOW_PROTOCOL" or not k.startswith(("SL_", "HG", "GIT_"))}
    env.update(HOME=home, XDG_CONFIG_HOME=os.path.join(home, ".config"), HGPLAIN="1", SL_CONFIG_PATH="",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="Replay", GIT_COMMITTER_NAME="Replay",
               GIT_AUTHOR_EMAIL="worker@example.invalid", GIT_COMMITTER_EMAIL="worker@example.invalid",
               GIT_TERMINAL_PROMPT="0", LC_ALL="C.UTF-8")
    return env


class SaplingBackend:
    venue_class = "local_vcs"
    name = NAME

    def __init__(self, root, mode):
        if mode in ("clone", "reflink"):
            raise NotImplementedError(f"sapling adapter has no {mode} mode; it only uses sl worktrees")
        self.exe = executable()
        if not self.exe:
            raise NotImplementedError(f"Sapling `sl` is not installed: {INSTALL_URL}")
        self.root, self.mode = root, mode
        self.main = root / "main"
        home = tempfile.mkdtemp(prefix="goodput-sl-")
        atexit.register(shutil.rmtree, home, ignore_errors=True)
        self.env = environment(home)
        self.version = (self.run([self.exe, "--version"], root).stdout.splitlines()[0] +
                        " (native Git repository; main is a Git ref)")

    def run(self, args, cwd, check=True):
        p = subprocess.run(args, cwd=cwd, env=self.env, capture_output=True, text=True, timeout=90)
        if check and p.returncode:
            raise RuntimeError(f"{os.path.basename(args[0])} {args[-1]}: {p.stderr} {p.stdout}")
        return p

    def sl(self, cwd, *args, check=True):
        return self.run([self.exe, "--config", "ui.username=Replay <worker@example.invalid>",
                         "--config", "worktree.git-enabled=true", *args], cwd, check)

    def git(self, *args, cwd=None, check=True):
        return self.run(["git", *args], cwd or self.main, check)

    def node(self, ws):
        return self.sl(ws, "log", "-r", ".", "-T", "{node}").stdout.strip()

    def init_repo(self):
        self.git("init", "-q", "-b", "main", str(self.main), cwd=self.root)

    def snapshot(self):
        self.sl(self.main, "add", ".")
        self.base = self.commit(self.main, "base")
        # The integration checkout stays detached. Only publish() advances main.
        self.git("update-ref", "--no-deref", "HEAD", self.base)
        if self._head() != self.base:
            raise RuntimeError("main does not hold the base commit")
        return self.base

    def create_workspace(self, wid):
        ws = self.root / f"w{wid}"
        self.sl(self.main, "worktree", "add", str(ws), "-r", self.base)
        return ws

    def refresh(self, ws, rev):
        self.sl(ws, "goto", "--clean", rev)
        # Untracked and ignored files both count as scratch; versioned files are kept.
        self.sl(ws, "purge", "--files", "--dirs", "--ignored")

    def commit(self, ws, message):
        self.sl(ws, "commit", "-m", message)
        return self.node(ws)

    def assemble(self, parent, changes):
        self.refresh(self.main, parent)
        for _, rev in changes:
            graft = self.sl(self.main, "graft", "-r", rev, check=False)
            if graft.returncode:
                if "U " not in self.sl(self.main, "resolve", "--list").stdout:
                    raise RuntimeError(f"graft: {graft.stderr} {graft.stdout}")
                self.sl(self.main, "graft", "--abort")
                self.refresh(self.main, parent)
                return False
        # Leave the combined files uncommitted on top of parent, for the runner to commit.
        tip = self.node(self.main)
        self.refresh(self.main, parent)
        self.sl(self.main, "revert", "--all", "-r", tip)
        return True

    def tree(self, ws):
        status = self.sl(ws, "status", "--modified", "--added", "--removed", "--deleted",
                         "--unknown", "--ignored").stdout
        if status:
            raise RuntimeError(f"dirty or unresolved checkout: {status}")
        return self.git("rev-parse", "--verify", self.node(ws) + "^{tree}").stdout.strip()

    def _head(self):
        return self.git("rev-parse", "--verify", "refs/heads/main").stdout.strip()

    def publish(self, ws, revision, expected, tree):
        facts = self.git("show", "-s", "--format=%P %T", revision).stdout.split()
        if facts != [expected, tree]:
            raise RuntimeError("wrong parent or unverified tree")
        p = self.git("update-ref", "refs/heads/main", revision, expected, check=False)
        if p.returncode:
            if self._head() != expected:
                return False
            raise RuntimeError(p.stderr)
        return True

    def audit(self, head, tree):
        self.refresh(self.main, head)
        if self._head() != head or self.tree(self.main) != tree:
            raise RuntimeError("unverified canonical main")
