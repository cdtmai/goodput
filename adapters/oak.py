"""Oak backend (task C5): the `oak` CLI against a local `oak serve`, one clone per slot.

Oak lands one branch at a time onto `main`, on the server. `commit` records and pushes a
branch, `assemble` brings the current `main` into one proposal with `oak pull`, and
`publish` runs `oak merge`. Two things Oak does not provide, and what stands in for them:

- The server merge takes no expected parent: a stale branch with non-overlapping edits is
  merged into a combination nobody verified. `publish` holds a lock while it compares
  `main`, merges and checks the result, which protects only against writers taking it.
- Branches only parent onto `main`, so unmerged proposals cannot be combined. Groups of
  more than one change are unsupported.

`oak switch` starts new branches only from the latest `main`, so a slot is reset to a given
revision by copying a clone saved when `main` reached it: a file copy, not an Oak operation.

Client and server are the same 0.109.1 binary. Set OAK_BIN to use one that is not on PATH.
"""
import atexit
import contextlib
import fcntl
import hashlib
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
import weakref
from time import perf_counter as clock

NAME = "oak"
EXECUTABLE = "oak"
INSTALL_URL = "https://github.com/oakdotspace/oak/releases"
CAPABILITIES = {"implemented": True, "task": "C5"}
VERSION = "oak 0.109.1"
REPOSITORY = "local/repo"
CONFLICT = 5  # `oak` exit code


def environment(home):
    """Ignore the user's Oak configuration and proxies, and skip the update check."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("OAK_", "XDG_")) and not k.lower().endswith("_proxy")}
    env.update(HOME=home, NO_COLOR="1", OAK_NO_UPDATE_CHECK="1", LC_ALL="C.UTF-8")
    return env


def isolated_home():
    home = tempfile.mkdtemp(prefix="goodput-oak-")
    atexit.register(shutil.rmtree, home, ignore_errors=True)
    return home


def executable():
    found = shutil.which(os.environ.get("OAK_BIN") or EXECUTABLE)
    if not found:
        return None
    # The client later runs from the temporary repository. Join without normalising: collapsing
    # `..` as text would change where a path through a symlink leads.
    found = os.path.join(os.getcwd(), found)
    try:
        probe = subprocess.run([found, "--version"], env=environment(isolated_home()),
                               capture_output=True, text=True, timeout=90)
    except (OSError, subprocess.TimeoutExpired):  # it cannot be launched, or it hangs
        return None
    return found if not probe.returncode and probe.stdout.strip() == VERSION else None


def _stop(process):
    process.kill()
    process.wait()


class OakBackend:
    venue_class = "local_forge"
    name = NAME
    max_group = 1
    limits = ("publish is a cooperative lock, not a compare-and-swap: `oak merge` takes no expected "
              "parent, so a writer bypassing the lock can produce an unverified main",
              "one change per publication: unmerged proposals cannot be combined")

    def __init__(self, root, mode):
        if mode in ("clone", "reflink"):
            raise NotImplementedError(f"oak adapter has no {mode} mode; every slot is an oak clone")
        self.exe = executable()
        if not self.exe:
            raise NotImplementedError(f"the tested {VERSION} is not installed: {INSTALL_URL}")
        self.root, self.mode = root, mode
        self.main = root / "main"
        self.store = root / "store"
        self.store.mkdir()
        self.env = environment(isolated_home())
        self.lock = threading.Lock()
        self.revisions = {}  # published proposal -> the squash commit that is now main
        self.built_on = {}   # proposal -> the main revision it contains
        self.contains = {}   # slot -> the main revision its files are based on
        self.copies = 0
        self.unverified = None  # why main may hold content nobody verified
        self.costs = dict(ref_read=0., push=0., ref_advance=0.)
        self.costs_lock = threading.Lock()  # publish() holds self.lock while it spends
        self._serve()
        self.version = f"{VERSION} (`oak serve`, one clone per slot)"

    def _serve(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        with (self.store / "serve.log").open("w") as log:
            process = subprocess.Popen(
                [self.exe, "serve", "-d", str(self.store / "server"), "-p", str(port),
                 "--host", "127.0.0.1"], env=self.env, stdout=log, stderr=log)
        self._stop_server = weakref.finalize(self, _stop, process)  # backstop for close()
        for _ in range(200):
            if process.poll() is not None:
                break
            try:
                socket.create_connection(("127.0.0.1", port), timeout=1).close()
                return
            except OSError:
                time.sleep(.05)
        self.close()
        raise RuntimeError("oak serve did not start: " + (self.store / "serve.log").read_text())

    def close(self):
        """Stop the server. Safe to call more than once."""
        self._stop_server()

    def oak(self, cwd, *args, check=True):
        p = subprocess.run([self.exe, *args], cwd=cwd, env=self.env, capture_output=True,
                           text=True, timeout=90)
        if check and p.returncode:
            raise RuntimeError(f"oak {args[0]}: {p.stderr} {p.stdout}")
        return p

    def transport_costs(self):
        with self.costs_lock:
            return dict(self.costs)

    @contextlib.contextmanager
    def spending(self, cost):
        start = clock()
        try:
            yield
        finally:
            with self.costs_lock:
                self.costs[cost] += clock() - start

    def node(self, ws):
        return self.oak(ws, "hash").stdout.strip()

    def _branch(self, ws):
        return json.loads(self.oak(ws, "info", "--json").stdout)["branch"]

    def _head(self):
        """The server's `main`, read without changing any checkout."""
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with self.spending("ref_read"):
            with opener.open(f"{self.url}/api/{REPOSITORY}/branches", timeout=30) as reply:
                branches = json.load(reply)["branches"]
        return next(b["head"] for b in branches if b["name"] == "main")

    def _internal(self, revision):
        return self.revisions.get(revision, revision)

    def init_repo(self):
        self.main.mkdir()
        self.oak(self.main, "init")

    def snapshot(self):
        self.oak(self.main, "commit")
        self.oak(self.main, "desc", "base")
        with self.spending("push"):
            self.oak(self.main, "push", "-r", self.url, "--repo", REPOSITORY)
        with self.spending("ref_advance"):
            self.oak(self.main, "merge")  # the first merge creates the server's main
        self.base = self._head()
        self._save(self.base)
        self.refresh(self.main, self.base)
        return self.base

    def _saved(self, revision):
        return self.store / "revisions" / revision

    def _save(self, revision):
        """Clone main as it stands, to check its content and to reset slots to it later."""
        saved = self._saved(revision)
        saved.parent.mkdir(exist_ok=True)
        self.oak(self.root, "clone", REPOSITORY, str(saved), "-r", self.url)
        if self.node(saved) != revision:
            raise RuntimeError("main moved while it was being saved")
        return saved

    def create_workspace(self, wid):
        ws = self.root / f"w{wid}"
        self.refresh(ws, self.base)
        return ws

    def refresh(self, ws, rev):
        rev = self._internal(rev)
        if not self._saved(rev).is_dir():
            raise RuntimeError(f"revision was never main: {rev}")
        if ws.exists():
            shutil.rmtree(ws)
        shutil.copytree(self._saved(rev), ws, symlinks=True)
        # Copies share a branch name, and pushes of different work under one name collide.
        with self.lock:
            self.copies += 1
            name = f"slot-{self.copies}"
        self.oak(ws, "branch", "rename", self._branch(ws), name)
        self.contains[ws] = rev

    def commit(self, ws, message):
        self.oak(ws, "commit")
        self.oak(ws, "desc", message)  # the message of the squash commit
        with self.spending("push"):
            self.oak(ws, "push")
        made = self.node(ws)
        self.built_on[made] = self.contains[ws]
        return made

    def assemble(self, parent, changes):
        if len(changes) > self.max_group:
            raise NotImplementedError("oak adapter cannot combine unmerged proposals")
        parent = self._internal(parent)
        self.refresh(self.main, parent)
        for ws, rev in changes:
            self.oak(self.main, "switch", self._branch(ws))
            if self.node(self.main) != rev:
                raise RuntimeError("the proposal branch is not at the proposed revision")
            pulled = self.oak(self.main, "pull", check=False)
            # Exit 5 also reports other refusals, so require a sync that stopped on conflicts.
            if (pulled.returncode == CONFLICT and
                    json.loads(self.oak(self.main, "info", "--json").stdout)["sync_in_progress"]):
                self.oak(self.main, "pull", "--abort")
                self.refresh(self.main, parent)
                return False
            if pulled.returncode:
                raise RuntimeError(f"oak pull: {pulled.stderr} {pulled.stdout}")
            if self._head() != parent:
                raise RuntimeError("main is not at the supplied parent")
            self.contains[self.main] = parent
            self.built_on[self.node(self.main)] = parent
        return True

    @staticmethod
    def _content(ws):
        """Identity of every file outside Oak's own folder, ignored files included.

        As in a Git tree, only the kind and the executable bit of a mode count: Oak leaves a
        newly committed file 0600 and writes it 0644 in a clone.
        """
        digest = hashlib.sha256()
        for path in sorted(p for p in ws.rglob("*") if p.relative_to(ws).parts[0] != ".oak"):
            if path.is_symlink():
                kind, data = "link", os.readlink(path).encode()
            elif path.is_dir():
                continue
            else:
                kind = "executable" if path.stat().st_mode & 0o100 else "file"
                data = path.read_bytes()
            digest.update(json.dumps([path.relative_to(ws).as_posix(), kind,
                                      len(data)]).encode() + data)
        return digest.hexdigest()

    def tree(self, ws):
        status = self.oak(ws, "status", "--porcelain").stdout
        info = json.loads(self.oak(ws, "info", "--json").stdout)
        if status or info["merge_in_progress"] or info["sync_in_progress"]:
            raise RuntimeError(f"dirty or unresolved checkout: {status}")
        return self._content(ws)

    def publish(self, ws, revision, expected, tree):
        expected = self._internal(expected)
        with self.lock, (self.store / "publish.lock").open("w") as held:
            fcntl.flock(held, fcntl.LOCK_EX)
            if self.unverified:
                raise RuntimeError(self.unverified)
            if self._head() != expected:
                return False
            if self.node(ws) != revision or self.tree(ws) != tree:
                raise RuntimeError("unverified tree or revision")
            if self.built_on.get(revision) != expected:
                raise RuntimeError("wrong parent")
            # From here a failure can leave main advanced, so it is never a stale rejection.
            try:
                with self.spending("ref_advance"):
                    self.oak(ws, "merge")
                merged = self._head()
                if self._content(self._save(merged)) != tree:
                    raise RuntimeError("main does not hold the verified content")
            except Exception as error:
                self.unverified = f"main may have advanced to unverified content: {error}"
                raise RuntimeError(self.unverified) from error
            self.revisions[revision] = merged
        return True

    def audit(self, head, tree):
        head = self._internal(head)
        self.refresh(self.main, head)
        if self._head() != head or self.tree(self.main) != tree:
            raise RuntimeError("unverified canonical main")
