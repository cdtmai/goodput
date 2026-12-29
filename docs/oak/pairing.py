"""Which `oak` client and `oak serve` releases can push a branch and merge it onto main?

Usage: python3 docs/oak/pairing.py CLIENT:SERVER [CLIENT:SERVER ...]
Each side is a path to a release binary. Only a loopback server is used.
"""
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def trial(client, server, root):
    env = dict(PATH=os.environ["PATH"], HOME=str(root / "home"), NO_COLOR="1", OAK_NO_UPDATE_CHECK="1")
    for name in ("home", "repo"):
        (root / name).mkdir()

    def oak(*args):
        return subprocess.run([client, *args], cwd=root / "repo", env=env, capture_output=True,
                              text=True, timeout=90)

    def version(program):
        return subprocess.run([program, "--version"], env=env, capture_output=True,
                              text=True, timeout=90).stdout.strip()

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = subprocess.Popen([server, "serve", "-d", str(root / "server"), "-p", str(port)],
                               env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1)
        print(f"client {version(client)}, server {version(server)}")
        (root / "repo" / "file").write_text("base\n")
        for step in (["init"], ["commit"], ["desc", "base"],
                     ["push", "-r", f"http://127.0.0.1:{port}", "--repo", "local/repo"], ["merge"]):
            done = oak(*step)
            if step[0] in ("push", "merge"):
                said = (done.stderr.strip() or done.stdout.strip()).splitlines()
                errors = [line for line in said if line.startswith("error")]
                print(f"  {step[0]}: exit {done.returncode}" + (f" {errors[-1]}" if errors else ""))
            if done.returncode:
                break
    finally:
        process.kill()
        process.wait()


if __name__ == "__main__":
    if len(sys.argv) < 2 or any(":" not in pair for pair in sys.argv[1:]):
        raise SystemExit(__doc__)
    for pair in sys.argv[1:]:
        with tempfile.TemporaryDirectory() as tmp:
            trial(*(str(Path(p).resolve()) for p in pair.split(":", 1)), Path(tmp))
