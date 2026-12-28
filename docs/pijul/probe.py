"""Check what the Pijul mapping note claims, in a disposable directory.

    PIJUL_BIN=/path/to/pijul python3 docs/pijul/probe.py

Pijul signs changes with an SSH key held by an agent. The probe starts its own agent with a
throwaway key and its own HOME, so your keys and configuration are not used.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def conflicts_in(output):
    """Exactly one JSON report. Anything else is a failure, never "no conflicts"."""
    lines = output.strip().splitlines()
    report = json.loads(lines[0]) if len(lines) == 1 else None
    if not isinstance(report, dict) or not isinstance(report.get("conflicts"), list):
        raise RuntimeError(f"unrecognised pull output: {output!r}")
    return report["conflicts"]


def main():
    pijul = shutil.which(os.environ.get("PIJUL_BIN") or "pijul")
    if not pijul:
        raise SystemExit("pijul is not installed; set PIJUL_BIN")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        env = dict(os.environ, HOME=str(root / "home"), XDG_CONFIG_HOME=str(root / "home" / ".config"))
        (root / "home").mkdir()

        def run(*args, cwd=root, check=True):
            p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=90)
            if check and p.returncode:
                raise RuntimeError(f"{args}: {p.stderr} {p.stdout}")
            return p

        # A short socket path: the default under HOME is too long for a Unix socket.
        agent = run("ssh-agent", "-s", "-a", str(root / "agent")).stdout
        env.update(re.findall(r"(SSH_AUTH_SOCK|SSH_AGENT_PID)=([^;]+);", agent))
        try:
            probe(root, run, pijul)
        finally:
            run("ssh-agent", "-k", check=False)


def probe(root, run, pijul):
    run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(root / "key"))
    run("ssh-add", "-q", str(root / "key"))
    run(pijul, "identity", "new", "probe", "--no-link", "--display-name", "Probe",
        "--email", "probe@example.invalid")

    def p(repo, *args, **kwargs):
        return run(pijul, *args, cwd=root / repo, **kwargs)

    def state(repo):
        return re.search(r"State: (\w+)", p(repo, "log", "--state", "--limit", "1").stdout)[1]

    def pull(into, source):
        out = p(into, "pull", str(root / source), "-a", "--no-notify", "--json")
        return conflicts_in(out.stdout)

    def read(repo, name="file"):
        return (root / repo / name).read_text()

    def show(claim, holds):
        print(f"{'ok' if holds else 'NOT OBSERVED':<13}{claim}")
        if not holds:
            raise SystemExit(1)

    run(pijul, "init", "main")
    for name in ("file", "other"):
        (root / "main" / name).write_text("base\n")
    p("main", "add", "file", "other")
    p("main", "record", "-a", "-m", "base")
    base = state("main")
    print(run(pijul, "--version").stdout.strip())

    for name, path, line in (("left", "file", "left"), ("right", "file", "right"),
                             ("apart", "other", "apart")):
        run(pijul, "clone", "main", name)
        with (root / name / path).open("a") as handle:
            handle.write(line + "\n")
        p(name, "record", "-a", "-m", name)
    show("a clone isolates a worker: main is unchanged", state("main") == base and read("main") == "base\n")

    for order, sources in (("one", ("left", "apart")), ("two", ("apart", "left"))):
        run(pijul, "clone", "main", order)
        for source in sources:
            pull(order, source)
    show("disjoint changes reach the same state in either order", state("one") == state("two"))

    pull("main", "apart")
    moved = state("main")
    show("a change made against an older state still applies, with nothing to compare against",
         pull("main", "left") == [] and state("main") not in (base, moved)
         and read("main") == "base\nleft\n" and read("main", "other") == "base\napart\n")

    conflicts = pull("main", "right")
    show("a conflicting pull exits 0 and reports the conflict only in its output",
         bool(conflicts) and ">>>>>>>" in read("main"))

    with (root / "apart" / "other").open("a") as handle:
        handle.write("scratch\n")
    (root / "apart" / "extra").write_text("scratch\n")
    p("apart", "reset")
    show("reset discards an unrecorded edit", "scratch" not in read("apart", "other"))
    show("reset leaves an untracked file behind", (root / "apart" / "extra").exists())
    show("reset keeps recorded local changes", read("apart", "other") == "base\napart\n")


if __name__ == "__main__":
    main()
