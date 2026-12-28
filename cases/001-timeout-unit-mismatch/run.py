"""Case 001: two changes that pass alone and fail together. Uses real git in a temp directory."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = {
    "config.py": "TIMEOUT = 5  # seconds\n",
    "check.py": "from config import TIMEOUT\n\nassert TIMEOUT > 0\n",
}
# A: store the timeout in milliseconds and update what exists.
A = {
    "config.py": "TIMEOUT = 5000  # milliseconds\n",
}
# B: add a caller that assumes seconds, with its own test.
B = {
    "wait.py": "from config import TIMEOUT\n\n\ndef wait_seconds():\n    return TIMEOUT\n",
    "check_wait.py": "from wait import wait_seconds\n\nassert wait_seconds() == 5, wait_seconds()\n",
}


def states():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="case", GIT_AUTHOR_EMAIL="case@example.invalid",
               GIT_COMMITTER_NAME="case", GIT_COMMITTER_EMAIL="case@example.invalid")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)

        def git(*args):
            return subprocess.run(["git", *args], cwd=repo, env=env, check=True,
                                  capture_output=True, text=True).stdout.strip()

        def commit(files):
            for name, text in files.items():
                (repo / name).write_text(text)
            git("add", "-A")
            git("commit", "-qm", "change")
            return git("rev-parse", "HEAD")

        def checks():
            return all(subprocess.run([sys.executable, "-B", str(path)], cwd=repo,
                                      capture_output=True).returncode == 0
                       for path in sorted(repo.glob("check*.py")))

        git("init", "-q")
        base = commit(BASE)
        results = {"base": checks()}
        heads = {}
        for label, files in (("A", A), ("B", B)):
            git("checkout", "-q", "--detach", base)
            heads[label] = commit(files)
            results[f"{label} only"] = checks()
        for first, second in (("A", "B"), ("B", "A")):
            git("checkout", "-q", "--detach", heads[first])
            git("cherry-pick", heads[second])  # raises if Git reports a conflict
            results[f"{first} then {second}"] = checks()
        return results


if __name__ == "__main__":
    for state, passed in states().items():
        print(f"{state:<10}{'pass' if passed else 'FAIL'}")
