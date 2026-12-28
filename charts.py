"""Rebuild the PNG charts in results/charts/ from the committed records.

    uv run --no-project --with matplotlib==3.10.7 python charts.py

Only this script needs matplotlib. The runner and tests do not.
"""
import json
import lzma
from collections import defaultdict
from pathlib import Path
from statistics import median

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

RESULTS = Path(__file__).resolve().parent / "results"
OUT = RESULTS / "charts"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, PALE_BLUE, PALE_GRAY = "#257de0", "#f47230", "#b7d4f5", "#efefef"

plt.rcParams.update({
    "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "axes.edgecolor": GRID,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.spines.left": False,
})


def records(name):
    opener = lzma.open if name.endswith(".xz") else open
    with opener(RESULTS / name, "rt") as f:
        return [json.loads(line) for line in f]


def heading(fig, title, subtitle):
    fig.text(0.01, 0.975, title, fontsize=13, fontweight="bold", va="top")
    fig.text(0.01, 0.905, subtitle, fontsize=9.5, color=MUTED, va="top")


def save(fig, name):
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / name, dpi=180, facecolor="white", metadata={"Software": None})
    plt.close(fig)
    print("results/charts/" + name)


def setup_failures():
    failed, total = defaultdict(int), defaultdict(int)
    for name in ("setup-narrow-dcfd.jsonl", "setup-dcfd.jsonl"):
        for invocation in records(name):
            assert invocation["exit_code"] == 0 and len(invocation["records"]) == 60
            for trial in invocation["records"]:
                key = trial["mode"], trial["edits"], trial["workers"]
                failed[key] += bool(trial["errors"])
                total[key] += 1
    workers = sorted({key[2] for key in total})
    serial = [key for key in total if key[0] == "serial"]
    serial_text = (f"One at a time: {sum(failed[k] for k in serial)} of "
                   f"{sum(total[k] for k in serial)} trials failed.")

    fig, ax = plt.subplots(figsize=(8, 4.6))
    fig.subplots_adjust(left=0.08, right=0.99, top=0.76, bottom=0.2)
    heading(fig, "Adding git worktrees concurrently fails at every worker count tested",
            f"Share of 30 trials with at least one failed git worktree add. {serial_text}")
    for offset, edits, colour, label in ((-0.2, False, BLUE, "Setup only"),
                                         (0.2, True, ORANGE, "Setup, then immediate edit")):
        keys = [("burst", edits, n) for n in workers]
        shares = [100 * failed[k] / total[k] for k in keys]
        xs = [i + offset for i in range(len(workers))]
        ax.bar(xs, shares, 0.38, color=colour, label=label)
        for x, share, k in zip(xs, shares, keys):
            ax.text(x, share + 1, f"{failed[k]}/{total[k]}", ha="center", fontsize=8.5)
    ax.set_xticks(range(len(workers)), workers)
    ax.set_xlabel("Concurrent workers (categories, not to scale)")
    ax.set_ylim(0, 70)
    ax.set_yticks(range(0, 71, 10), [f"{v}%" for v in range(0, 71, 10)])
    ax.yaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.legend(frameon=False, loc="upper left")
    fig.text(0.01, 0.02, "One macOS host (APFS, Git 2.55), shared and under varying load. "
             "Cause not established.", fontsize=8.5, color=MUTED)
    save(fig, "b2-worktree-setup-failures.png")


def verifier_capacity():
    cells = defaultdict(list)
    for run in records("capacity-dcfd.jsonl.xz"):
        record = run["records"][0] if len(run["records"]) == 1 else {}
        if run["exit_code"] != 0 or not record.get("valid"):
            continue
        command = run["command"]
        key = tuple(int(command[command.index(f"--{n}") + 1]) for n in ("rate", "workers", "verify-slots"))
        cells[key].append(record["verified"])
    slots = sorted({k[2] for k in cells})

    fig, axes = plt.subplots(1, 2, figsize=(8, 4.6), sharey=True)
    fig.subplots_adjust(left=0.08, right=0.99, top=0.73, bottom=0.2, wspace=0.08)
    heading(fig, "Verifier slots: these runs are inconclusive",
            "Verified tasks of 200. Dot: median. Line: lowest to highest run. "
            "3 runs where marked *, otherwise 4.")
    for ax, rate in zip(axes, (120, 250)):
        for offset, workers, colour in ((-0.12, 10, BLUE), (0.12, 20, ORANGE)):
            for i, slot in enumerate(slots):
                values = cells[rate, workers, slot]
                x, mid = i + offset, median(values)
                ax.vlines(x, min(values), max(values), color=colour, linewidth=2)
                ax.plot(x, mid, "o", color=colour, markersize=8, markeredgecolor="white",
                        label=f"{workers} workers" if i == 0 else None)
                star = "*" if len(values) < 4 else ""
                ax.text(x, max(values) + 3, f"{mid:.0f}{star}", ha="center", fontsize=8.5)
        ax.set_title(f"Offered rate {rate}/s", fontsize=10, color=MUTED)
        ax.set_xticks(range(len(slots)), slots)
        ax.set_xlabel("Verifier slots")
        ax.set_ylim(0, 150)
        ax.yaxis.grid(True, color=GRID)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
    axes[0].legend(frameon=False, loc="lower left")
    fig.text(0.01, 0.02, "One busy macOS host; checks add no delay. With 10 workers, at most 10 "
             "checks can run at once.", fontsize=8.5, color=MUTED)
    save(fig, "b1-verifier-capacity-goodput.png")


def coverage():
    """Git cells are checked against the records named here; other systems have no adapter."""
    sprint = [r["records"][0] for r in records("capacity-dcfd.jsonl.xz") if r["records"][0].get("valid")]
    burst = [r for r in records("bursts.jsonl") + records("control.jsonl")
             if r.get("valid") and r.get("workers") == 100]
    for name in ("active_tasks_s", "land_p99_s", "attempts_per_task", "verified", "setup_delta_bytes"):
        assert all(name in r for r in sprint), name
    for name in ("goodput_per_s", "p99_s", "events", "verified", "extra_bytes"):
        assert burst and all(name in r for r in burst), name

    columns = ["Throughput", "Latency", "Contention", "Correctness", "Workspace\ncost"]
    systems = ["Git worktrees", "Jujutsu", "Pijul", "GitButler", "Sapling", "Oak"]
    git = {"10 to 20 agents": ["yes", "yes", "yes", "yes", "part"],
           "100 agents": ["pilot"] * 5,
           "1,000 agents": ["none"] * 5}
    style = {"yes": (BLUE, "white", "recorded"), "part": (PALE_BLUE, INK, "no RAM"),
             "pilot": (PALE_BLUE, INK, "pilot"), "none": (PALE_GRAY, MUTED, "-")}

    fig, axes = plt.subplots(1, 3, figsize=(11, 4.2), sharey=True)
    fig.subplots_adjust(left=0.11, right=0.995, top=0.69, bottom=0.1, wspace=0.05)
    heading(fig, "What has been measured so far",
            "Scripted workers on tiny generated repositories. No live agents and no large repositories.")
    for ax, (scale, git_cells) in zip(axes, git.items()):
        for row, system in enumerate(systems):
            for col in range(len(columns)):
                fill, ink, label = style[git_cells[col] if system == "Git worktrees" else "none"]
                ax.add_patch(Rectangle((col + 0.03, row + 0.05), 0.94, 0.9, color=fill, linewidth=0))
                ax.text(col + 0.5, row + 0.5, label, ha="center", va="center", color=ink, fontsize=8)
        ax.set_xlim(0, len(columns))
        ax.set_ylim(len(systems), 0)
        ax.set_title(scale, fontsize=10, pad=30)
        ax.xaxis.tick_top()
        ax.set_xticks([i + 0.5 for i in range(len(columns))], columns, fontsize=7.5)
        ax.set_yticks([i + 0.5 for i in range(len(systems))], systems)
        ax.tick_params(length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
    fig.text(0.01, 0.02, "pilot: a few early Linux burst runs, some of which failed during setup. "
             "-: not measured.", fontsize=8.5, color=MUTED)
    save(fig, "benchmark-progress-matrix.png")


if __name__ == "__main__":
    setup_failures()
    verifier_capacity()
    coverage()
