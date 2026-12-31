"""Pijul backend (task C2): a store repository, and a full clone per workspace and refresh.

A revision is the Pijul state identifier, and each one is kept as a channel in the store.
Canonical `main` is the store's `main` channel.

Publication is weaker than Git's. Pijul has no conditional apply that we found
(docs/pijul/MAPPING.md), so publish() takes a file lock, compares, applies and checks the
resulting state. That is atomic only among writers that take the lock. A writer running
pijul directly is merged in: publish() then raises, but `main` has already changed.

The parent check is weaker too. A Pijul state has no parent, so the adapter records it, and
it holds only while nobody else writes to a workspace during commit().

Store access is serialised by the same lock, and every refresh is a new clone, so timings
reflect this adapter as much as Pijul. Set PIJUL_BIN to use a pijul that is not on PATH.

Pijul signs changes with a key held by an SSH agent. The adapter starts a private agent
with a throwaway key and its own HOME, and stops it when the process exits.
"""
import atexit
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path

NAME = "pijul"
EXECUTABLE = "pijul"
INSTALL_URL = "https://pijul.org/manual/installing.html"
CAPABILITIES = {"implemented": True, "task": "C2",
                "atomic_publish": "cooperative lock; not a native compare-and-swap",
                "parent_check": "adapter record; assumes no other workspace writer"}
# Copied into every result record, so a number cannot travel without them.
LIMITS = ("publication is a cooperative lock, not a compare-and-swap",
          "the parent check assumes no other writer in a workspace")
_setup, _identity = threading.Lock(), {}


def executable():
    found = shutil.which(os.environ.get("PIJUL_BIN") or EXECUTABLE)
    # Absolute, because the client later runs from the temporary repository.
    # Joined, not normalised: collapsing `..` as text would break a path through a symlink.
    return os.path.join(os.getcwd(), found) if found else None


def _call(args, cwd, env):
    p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=90)
    if p.returncode:
        raise RuntimeError(f"{' '.join(map(str, args[1:3]))}: {p.stderr} {p.stdout}")
    return p.stdout


def identity(exe):
    """One agent, key and HOME per process. The user's keys and settings are not used."""
    with _setup:
        if _identity:
            return _identity
        # Short, because a Unix socket path is limited to about 100 bytes.
        home = tempfile.mkdtemp(prefix="gp-")
        atexit.register(shutil.rmtree, home, ignore_errors=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("PIJUL_", "SSH_"))}
        env.update(HOME=home, XDG_CONFIG_HOME=os.path.join(home, ".config"), LC_ALL="C")
        agent = _call(["ssh-agent", "-s", "-a", os.path.join(home, "agent")], home, env)
        env.update(re.findall(r"(SSH_AUTH_SOCK|SSH_AGENT_PID)=([^;]+);", agent))
        atexit.register(subprocess.run, ["ssh-agent", "-k"], env=dict(env), capture_output=True)
        _call(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", os.path.join(home, "key")], home, env)
        _call(["ssh-add", "-q", os.path.join(home, "key")], home, env)
        _call([exe, "identity", "new", "replay", "--no-link", "--display-name", "Replay",
               "--email", "worker@example.invalid"], home, env)
        _identity.update(env)
        return _identity


class PijulBackend:
    venue_class = "local_vcs"
    name, limits = NAME, LIMITS

    def __init__(self, root, mode):
        if mode in ("clone", "reflink"):
            raise NotImplementedError(f"pijul adapter has no {mode} mode; every workspace is a pijul clone")
        self.exe = executable()
        if not self.exe:
            raise NotImplementedError(f"pijul is not installed: {INSTALL_URL}")
        self.root, self.mode = root, mode
        self.main, self.store = root / "main", root / "store"
        self.env = identity(self.exe)
        # A Pijul state is a set of changes and has no parent, so the adapter records the
        # state each revision was built on. `at` is that state for each checkout, and `left`
        # is the state the adapter last left the checkout in.
        self.at, self.left, self.parents = {}, {}, root / "parents"
        self.parents.mkdir(exist_ok=True)
        self.version = (self.pijul(root, "--version").strip() +
                        " (clone per refresh; publication by cooperative lock, not compare-and-swap)")

    def pijul(self, cwd, *args):
        return _call([self.exe, *args], cwd, self.env)

    @contextmanager
    def lock(self):
        """Exclusive across instances, threads and processes that use this adapter."""
        import fcntl  # POSIX only; imported here so other backends load without it.
        with open(self.root / "publish.lock", "a") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield

    def channel(self, repo):
        return re.search(r"^\* (\S+)", self.pijul(repo, "channel"), re.M)[1]

    def state(self, repo, channel=None):
        out = self.pijul(repo, "log", "--state", "--limit", "1",
                         "--channel", channel or self.channel(repo))
        found = re.search(r"^State: (\w+)", out, re.M)
        if not found:
            raise RuntimeError(f"no state in: {out!r}")
        return found[1]

    def hashes(self, channel):
        """Changes in a store channel, oldest first."""
        return self.pijul(self.store, "log", "--hash-only", "--channel", channel).split()[::-1]

    def _clone(self, revision, destination):
        shutil.rmtree(destination, ignore_errors=True)
        with self.lock():
            self.pijul(self.root, "clone", "--channel", revision, str(self.store), str(destination))
        (destination / ".ignore").unlink(missing_ok=True)
        self.at[destination] = self.left[destination] = revision

    def init_repo(self):
        self.pijul(self.root, "init", str(self.main))
        (self.main / ".ignore").unlink(missing_ok=True)

    def snapshot(self):
        for path in sorted(self.main.iterdir()):
            if path.name != ".pijul":
                self.pijul(self.main, "add", path.name)
        self.pijul(self.main, "record", "-a", "-m", "base")
        self.base = self.state(self.main)
        self.pijul(self.root, "clone", str(self.main), str(self.store))
        (self.store / ".ignore").unlink(missing_ok=True)
        self.pijul(self.store, "fork", self.base)
        self.at[self.main] = self.left[self.main] = self.base
        return self.base

    def create_workspace(self, wid):
        ws = self.root / f"w{wid}"
        self._clone(self.base, ws)
        return ws

    def refresh(self, ws, rev):
        # `reset` keeps untracked files and recorded changes, so start again from the store.
        self._clone(rev, ws)

    def commit(self, ws, message):
        # A change recorded or pulled by someone else would be published under the wrong parent.
        if self.state(ws) != self.left[ws]:
            raise RuntimeError("checkout changed outside the adapter")
        self.pijul(ws, "record", "-a", "-m", message)
        current = self.channel(ws)
        revision = self.state(ws, current)
        with self.lock():
            self.pijul(self.store, "pull", str(ws), "--from-channel", current,
                       "--to-channel", revision, "-a", "--no-notify")
            if self.state(self.store, revision) != revision:
                raise RuntimeError("store channel differs from the recorded state")
            if revision != self.at[ws]:
                with open(self.parents / revision, "a") as handle:
                    handle.write(self.at[ws] + "\n")
                self.at[ws] = revision
        self.left[ws] = revision
        return revision

    def assemble(self, parent, changes):
        self.refresh(self.main, parent)
        for _, rev in changes:
            with self.lock():
                out = self.pijul(self.main, "pull", str(self.store), "--from-channel", rev,
                                 "-a", "--no-notify", "--json")
            # A conflicting pull exits 0, so only the report shows it. Fail on anything else.
            report = json.loads(out)
            if report["conflicts"]:
                self.refresh(self.main, parent)
                return False
        self.left[self.main] = self.state(self.main)
        return True

    def tree(self, ws):
        """The state identifier of a checkout with nothing unrecorded and no conflict markers."""
        tracked = set(self.pijul(ws, "list").split("\n"))
        for path in ws.rglob("*"):
            name = path.relative_to(ws)
            # A link is an entry of its own, whether it points at a file, a folder or nothing.
            if name.parts[0] == ".pijul" or (path.is_dir() and not path.is_symlink()):
                continue
            if name.as_posix() not in tracked:
                raise RuntimeError(f"unrecorded file: {name}")
            if path.is_file() and re.search(rb"^(>>>>>>>|<<<<<<<) \d", path.read_bytes(), re.M):
                raise RuntimeError(f"unresolved conflict: {name}")
        if self.pijul(ws, "diff").strip():
            raise RuntimeError("dirty verification checkout")
        return self.state(ws)

    def _head(self):
        return self.state(self.store, "main")

    def publish(self, ws, revision, expected, tree):
        if revision != tree:
            raise RuntimeError("unverified tree")
        built_on = self.parents / revision
        if not built_on.exists() or expected not in built_on.read_text().split():
            raise RuntimeError("wrong parent: the revision was not built on the expected state")
        with self.lock():
            if self._head() != expected:
                return False
            have, want = self.hashes("main"), self.hashes(revision)
            missing = [h for h in want if h not in set(have)]
            self.pijul(self.store, "apply", "--channel", "main", *missing)
            if self._head() != revision:
                raise RuntimeError("main moved during publication; it now holds an unverified state")
        return True

    def audit(self, head, tree):
        self.refresh(self.main, head)
        with self.lock():
            actual = self._head()
        if actual != head or self.tree(self.main) != tree:
            raise RuntimeError("unverified canonical main")
