"""The Git backend and its command runner. vcs.py registers it; adapters may extend it."""
import os
import subprocess
import sys

# A caller's limit on Git transports only restricts, so every subprocess keeps it.
# Read once, at import: set it before starting Python. Later changes do not reach Git.
ENV = {k: v for k, v in os.environ.items() if k == "GIT_ALLOW_PROTOCOL" or not k.startswith("GIT_")}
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
