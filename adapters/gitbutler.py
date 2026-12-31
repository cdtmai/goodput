"""GitButler backend (task C3): the `but` CLI, one `but worktree` per slot on a Git repository.

Parallel GitButler branches can share a directory, which would not isolate workers. This
adapter does not use that mode: each worker, and the integration checkout, is a linked
worktree with its own branch. `but` creates the worktrees, commits, picks and uncommits.

Canonical `main` is `refs/goodput/main`, a ref `but` does not manage. A running `but commit`
can move `refs/heads/main` back after another writer has advanced it, so a branch cannot be
the publication target (docs/gitbutler/MAPPING.md). Publication is otherwise the Git
backend's: the parent and tree are read from the commit, and `git update-ref <new>
<expected>` moves the ref. The base commit and the verification checks also use Git. No remote, forge or AI feature
is used. Each command is a new process, so timings include process startup.

Set BUT_BIN to use a `but` that is not on PATH; the file must be named `but`.
"""
import atexit
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

NAME = "gitbutler"
EXECUTABLE = "but"
INSTALL_URL = "https://docs.gitbutler.com/cli-guides/installation"
CAPABILITIES = {"implemented": True, "task": "C3"}
INTEGRATION = "integration"
CANONICAL = "refs/goodput/main"


def environment(home):
    """Ignore the user's GitButler and Git configuration, and turn metrics off."""
    env = {k: v for k, v in os.environ.items() if k == "GIT_ALLOW_PROTOCOL" or not k.startswith(("BUT_", "GIT_", "XDG_"))}
    env.update(HOME=home, XDG_CONFIG_HOME=os.path.join(home, ".config"),
               XDG_DATA_HOME=os.path.join(home, ".local", "share"),
               XDG_CACHE_HOME=os.path.join(home, ".cache"), NO_COLOR="1",
               GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="Replay", GIT_COMMITTER_NAME="Replay",
               GIT_AUTHOR_EMAIL="worker@example.invalid", GIT_COMMITTER_EMAIL="worker@example.invalid",
               GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    # Written before the first command: macOS and Linux keep settings in different places.
    for folder in (("Library", "Application Support"), (".config",)):
        settings = Path(home, *folder, "gitbutler", "settings.json")
        settings.parent.mkdir(parents=True, exist_ok=True)
        settings.write_text(json.dumps({"telemetry": {"appMetricsEnabled": False}}))
    return env


def isolated_home():
    home = tempfile.mkdtemp(prefix="goodput-but-")
    atexit.register(shutil.rmtree, home, ignore_errors=True)
    return home


def executable():
    found = shutil.which(os.environ.get("BUT_BIN") or EXECUTABLE)
    if not found:
        return None
    # The client later runs from the temporary repository.
    # Joined, not normalised: collapsing `..` as text would break a path through a symlink.
    found = os.path.join(os.getcwd(), found)
    try:
        version = subprocess.run([found, "--version"], env=environment(isolated_home()),
                                 capture_output=True, text=True, timeout=90)
    except (OSError, subprocess.TimeoutExpired):  # it cannot be launched, or it hangs
        return None
    return found if not version.returncode and version.stdout.startswith("but ") else None


class GitButlerBackend:
    venue_class = "local_vcs"
    name = NAME
    limits = ("canonical main is a private Git ref, not a GitButler branch: a running `but` "
              "command can move refs/heads/main backwards",)

    def __init__(self, root, mode):
        if mode in ("clone", "reflink"):
            raise NotImplementedError(f"gitbutler adapter has no {mode} mode; it only uses but worktrees")
        self.exe = executable()
        if not self.exe:
            raise NotImplementedError(f"GitButler `but` is not installed: {INSTALL_URL}")
        self.root, self.mode = root, mode
        self.repo = self.main = root / "main"
        # `but` keeps worktrees under HOME, so HOME is inside the root: the checkouts are
        # counted and removed with the run.
        home = root.resolve() / "home"
        self.env = environment(str(home))
        self.workspaces = home / ".gitbutler-worktrees"
        self.version = (self.run([self.exe, "--version"], root).stdout.strip() +
                        f" (linked worktrees; main is {CANONICAL})")

    def run(self, args, cwd, check=True):
        p = subprocess.run(args, cwd=cwd, env=self.env, capture_output=True, text=True, timeout=90)
        if check and p.returncode:
            raise RuntimeError(f"{os.path.basename(args[0])} {args[1]}: {p.stderr} {p.stdout}")
        return p

    def but(self, cwd, *args):
        out = self.run([self.exe, *args, "--json"], cwd).stdout
        return json.loads(out) if out.strip() else None

    def git(self, *args, cwd=None, check=True):
        return self.run(["git", *args], cwd or self.repo, check)

    def node(self, ws):
        return self.git("rev-parse", "--verify", "HEAD", cwd=ws).stdout.strip()

    def init_repo(self):
        self.git("init", "-q", "-b", "main", str(self.repo), cwd=self.root)

    def snapshot(self):
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "--verify", "refs/heads/main").stdout.strip()
        self.git("update-ref", CANONICAL, self.base, "")  # must not exist yet
        # refs/heads/main stays at base as GitButler's target. The repository checkout stays
        # on it: with a detached HEAD, `but` refuses to commit in its worktrees.
        self.main = self._worktree(INTEGRATION, self.base)
        return self.base

    def _worktree(self, name, rev):
        made = self.but(self.repo, "worktree", "new", name, "-A", rev)
        ws = self.workspaces / self.repo.name / name
        if Path(made["path"]).resolve() != ws.resolve() or self.node(ws) != rev:
            raise RuntimeError(f"unexpected worktree: {made}")
        return ws

    def create_workspace(self, wid):
        return self._worktree(f"w{wid}", self.base)

    def refresh(self, ws, rev):
        # A new worktree holds exactly the revision: no tracked, untracked or ignored scratch.
        self.but(self.repo, "worktree", "remove", ws.name, "--force")
        self.but(self.repo, "branch", "delete", ws.name)
        self._worktree(ws.name, rev)

    def commit(self, ws, message):
        made = self.but(ws, "commit", "-m", message)["commitId"]
        if made != self.node(ws):
            raise RuntimeError("commit is not at the tip of the worktree")
        return made

    def _conflicted(self, revision):
        """GitButler records a conflict inside the commit, and the command still succeeds."""
        names = self.git("ls-tree", "--name-only", revision).stdout.splitlines()
        return ".conflict-side-0" in names

    def assemble(self, parent, changes):
        self.refresh(self.main, parent)
        for _, rev in changes:
            picked = self.but(self.main, "pick", rev)["commits"]
            if len(picked) != 1:
                raise RuntimeError(f"pick: {picked}")
            if self._conflicted(picked[0]["newCommitId"]):
                self.refresh(self.main, parent)
                return False
        # Leave the combined files uncommitted on top of parent, for the runner to commit.
        commits = self.git("rev-list", f"{parent}..HEAD", cwd=self.main).stdout.split()
        if commits:
            self.but(self.main, "uncommit", *commits)
        if self.node(self.main) != parent:
            raise RuntimeError("uncommit did not return to the parent")
        return True

    def tree(self, ws):
        status = self.git("status", "--porcelain", "--untracked-files=all", "--ignored", cwd=ws).stdout
        # A conflicted pick can leave a padding commit on top, so look below the tip too.
        messages = self.git("log", "--format=%B", f"{self.base}..HEAD", cwd=ws).stdout
        if status or "GitButler-Conflict:" in messages:
            raise RuntimeError(f"dirty or unresolved checkout: {status}")
        return self.git("rev-parse", "--verify", self.node(ws) + "^{tree}").stdout.strip()

    def _head(self):
        return self.git("rev-parse", "--verify", CANONICAL).stdout.strip()

    def publish(self, ws, revision, expected, tree):
        facts = self.git("show", "-s", "--format=%P %T", revision).stdout.split()
        if facts != [expected, tree] or self._conflicted(revision):
            raise RuntimeError("wrong parent, unresolved conflict or unverified tree")
        p = self.git("update-ref", CANONICAL, revision, expected, check=False)
        if p.returncode:
            if self._head() != expected:
                return False
            raise RuntimeError(p.stderr)
        return True

    def audit(self, head, tree):
        self.refresh(self.main, head)
        if self._head() != head or self.tree(self.main) != tree:
            raise RuntimeError("unverified canonical main")
