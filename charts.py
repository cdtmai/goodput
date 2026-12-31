"""Rebuild the PNG charts in results/charts/ from the committed records.

    uv run --no-project --with matplotlib==3.10.7 python charts.py

Only this script needs matplotlib. The runner and tests do not.
"""
import json
import lzma
from collections import defaultdict
from pathlib import Path
from statistics import median

import vcs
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


SYSTEMS = {"git": "Git worktrees", "jj": "Jujutsu", "pijul": "Pijul",
           "gitbutler": "GitButler", "sapling": "Sapling", "oak": "Oak"}
# How a matched backend's measured cells are marked: "hybrid" publishes through Git,
# "weaker" publishes under a cooperative lock instead of a compare-and-swap.
LABELS = {"jj": "hybrid", "sapling": "hybrid", "gitbutler": "hybrid",
          "pijul": "weaker", "oak": "weaker"}
# Record fields that show a dimension was measured, per kind of evidence.
QUEUE_FIELDS = [("active_tasks_s",), ("land_p99_s", "events"), ("attempts_per_task", "stale_rejections"),
                ("verified", "valid"), ("setup_s", "setup_delta_bytes")]
BURST_FIELDS = [("goodput_per_s",), ("p99_s", "events"), ("events",), ("verified", "valid"), ("extra_bytes",)]


def evidence():
    """Valid records that can fill a matrix cell, selected by content, not by hand.

    Returns (sprint, pilot, others): queue_run records on worktree slots from the archived
    sprint runs, early bench.py records that created worktrees, and each other backend's
    runs from the matched batches.
    """
    sprint = []
    for run in records("capacity-dcfd.jsonl.xz"):
        if run["exit_code"] == 0 and len(run["records"]) == 1 and run["records"][0].get("valid"):
            record = run["records"][0]
            if record["mode"] in ("pooled", "cold"):
                sprint.append(record)
    pilot = [r for name in ("bursts.jsonl", "control.jsonl") for r in records(name)
             if r.get("valid") and r.get("mode") in ("worktree", "serial-setup")]
    others = {name: [] for name in LABELS}
    # Stop rather than draw a stale matrix if unclassified results are committed.
    for path in sorted(RESULTS.glob("*.jsonl*")):
        # This one archive has its own chart; the matrix does not count it.
        if path.name == "scaling-5ca1.jsonl.xz":
            continue
        for row in records(path.name):
            for r in row.get("records", [row]):
                backend = r.get("engine") or r.get("backend") or "git"
                if backend == "git":
                    continue
                if not (backend in LABELS and path.name.startswith("matched-")):
                    raise SystemExit(f"{path.name}: results for '{backend}'; add its criteria to coverage()")
                if r.get("valid"):
                    others[backend].append(r)
    return sprint, pilot, others


def cell(rows, fields, dimension, complete):
    """'none' without evidence; fail if selected evidence lacks what the dimension needs."""
    if not rows:
        return "none"
    for row in rows:
        missing = [f for f in fields[dimension] if row.get(f) is None]
        if missing:
            raise SystemExit(f"selected record lacks {missing}")
    return complete


def git_cells(sprint, pilot, low, high):
    """Sprint records make a cell 'yes'; otherwise pilot records make it 'pilot'."""
    out = []
    for dimension in range(5):
        chosen = [r for r in sprint if low <= r["workers"] <= high]
        if chosen:
            # Workspace cost is incomplete until RAM is recorded.
            partial = dimension == 4 and any(r.get("ram_bytes") is None for r in chosen)
            out.append(cell(chosen, QUEUE_FIELDS, dimension, "part" if partial else "yes"))
        else:
            early = [r for r in pilot if low <= r["workers"] <= high]
            value = cell(early, BURST_FIELDS, dimension, "pilot")
            if value == "pilot" and dimension == 3:
                value = "old"
            elif value == "pilot" and dimension == 4 and any(r.get("ram_bytes") is None for r in early):
                value = "bare"
            out.append(value)
    return out


def coverage():
    """Every cell is computed from the selected records. Systems without records have none."""
    sprint, pilot, others = evidence()
    columns = ["Throughput", "Latency", "Contention", "Correctness", "Workspace\ncost"]
    systems = list(SYSTEMS.values())
    git = {title: git_cells(sprint, pilot, low, high) for title, low, high in
           (("10 and 20 workers", 10, 20), ("100 workers", 100, 100), ("1,000 workers", 1000, 1000))}
    # Other backends' cells come only from the matched runs, which cover 10 and 20 workers.
    other = {}
    for name, rows in others.items():
        if rows:
            values = [LABELS[name] if v == "yes" else v for v in git_cells(rows, [], 10, 20)]
            other[SYSTEMS[name]] = {"10 and 20 workers": values}
    for title, values in git.items():
        print(title, values)
    for system, values in other.items():
        print(system, values["10 and 20 workers"])
    style = {"yes": (BLUE, "white", "recorded"), "part": (PALE_BLUE, INK, "no RAM"),
             "pilot": (PALE_BLUE, INK, "pilot"), "old": (PALE_BLUE, INK, "older\ncheck"),
             "bare": (PALE_BLUE, INK, "pilot,\nno RAM"),
             "hybrid": (PALE_BLUE, INK, "hybrid"),
             "weaker": (PALE_BLUE, INK, "weaker\npublish"),
             "none": (PALE_GRAY, MUTED, "-")}

    fig, axes = plt.subplots(1, 3, figsize=(11, 4.2), sharey=True)
    fig.subplots_adjust(left=0.11, right=0.995, top=0.69, bottom=0.1, wspace=0.05)
    heading(fig, "What has been measured so far",
            "Scripted workers on tiny generated repositories. No live agents and no large repositories.")
    for ax, (scale, row_values) in zip(axes, git.items()):
        for row, system in enumerate(systems):
            for col in range(len(columns)):
                values = row_values if system == "Git worktrees" else other.get(system, {}).get(scale)
                fill, ink, label = style[values[col] if values else "none"]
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
    fig.text(0.01, 0.02, "pilot: a few early Linux burst runs, some of which failed during setup. older check: "
             "those runs\n"
             "predate today's stronger final-state checks. hybrid: publishes through Git. weaker publish: a cooperative "
             "lock. -: not measured.",
             fontsize=8.5, color=MUTED)
    save(fig, "benchmark-progress-matrix.png")


def scaling():
    rows = records("scaling-5ca1.jsonl.xz")
    names = {"git": "Git worktrees", "jj": "Jujutsu", "sapling": "Sapling", "pijul": "Pijul"}
    colours = {"git": BLUE, "jj": ORANGE, "sapling": "#2e9e6a", "pijul": "#8a5bd1"}
    workers = sorted({r["workers"] for r in rows})

    fig, axes = plt.subplots(1, 2, figsize=(9, 4.6))
    fig.subplots_adjust(left=0.08, right=0.99, top=0.68, bottom=0.2, wspace=0.22)
    heading(fig, "Past 10 workers, extra workers mostly added waiting",
            "100 independent tasks per run, batched queue. Dot: each run. Line: median of 3 seeds.\n"
            "Log scales. Tested at 5, 10, 20, 50 and 100 workers only.")
    for ax, field, label in ((axes[0], "active_tasks_s", "Verified tasks per second"),
                             (axes[1], "land_p99_s", "p99 seconds to land")):
        for engine, name in names.items():
            mids = []
            for n in workers:
                chosen = [r for r in rows if r["engine"] == engine and r["workers"] == n]
                assert len(chosen) == 3 and all(r["valid"] and r["verified"] == 100 for r in chosen)
                values = [r[field] for r in chosen]
                ax.plot([n] * 3, values, "o", color=colours[engine], markersize=4)
                mids.append(median(values))
            ax.plot(workers, mids, color=colours[engine], linewidth=1.5, label=name)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xticks(workers, workers)
        ax.minorticks_off()
        ax.set_xlabel("Concurrent scripted workers")
        ax.set_title(label, fontsize=10, color=MUTED)
        ax.yaxis.grid(True, color=GRID)
        ax.tick_params(length=0)
    for ax, ticks in zip(axes, ((1, 2, 5, 10, 20), (0.5, 1, 2, 5, 10, 20, 50))):
        ax.set_yticks(ticks, ticks)
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, ncol=4, fontsize=9,
               loc="upper left", bbox_to_anchor=(0.0, 0.825))
    fig.text(0.01, 0.02, "One shared macOS host, tiny generated repositories. Adapters, not the tools. "
             "Setup time is not included.", fontsize=8.5, color=MUTED)
    save(fig, "d2-scaling-curve.png")


MATCHED = {"jj": "matched-b2d0995.jsonl.xz", **{name: f"matched-{name}-f5e49df.jsonl.xz"
                                              for name in ("pijul", "gitbutler", "sapling", "oak")}}


def pair_ratios(rows, name):
    """Git over adapter, verified tasks per second without setup, for each complete pair."""
    cells = defaultdict(dict)
    for r in rows:
        key = r["workers"], r["mode"], r["policy"], r["seed"]
        cells[key][r["engine"]] = r
    vcs.one_venue(rows)
    ratios = [pair["git"]["active_tasks_s"] / pair[name]["active_tasks_s"]
              for pair in cells.values() if pair["git"]["valid"] and pair[name]["valid"]]
    return ratios, len(cells)


def backend_ratios():
    # Only Git's venue class can be set beside Git, so a backend behind a server is left out.
    systems = [name for name in SYSTEMS
               if name in MATCHED and vcs.venue_class(name) == vcs.venue_class("git")]
    fig, ax = plt.subplots(figsize=(8, 4.6))
    fig.subplots_adjust(left=0.19, right=0.98, top=0.76, bottom=0.23)
    heading(fig, "Git beat each adapter in its own batch. This does not rank the adapters",
            "Git ÷ adapter, verified tasks per second without setup. Dot: median ratio. "
            "Line: lowest to highest pair.\nEach adapter ran against Git in its own batch, "
            "so do not compare rows. Git won every complete pair.")
    highest = 0
    for row, name in enumerate(systems):
        ratios, planned = pair_ratios(records(MATCHED[name]), name)
        mid = median(ratios)
        highest = max(highest, *ratios)
        ax.hlines(row, min(ratios), max(ratios), color=BLUE, linewidth=2)
        weaker = LABELS[name] == "weaker"
        ax.plot(mid, row, "o", markersize=8, color="white" if weaker else BLUE,
                markeredgecolor=BLUE, markeredgewidth=2)
        note = f"{mid:.1f}   ({len(ratios)} of {planned} pairs)"
        ax.text(max(ratios) + 0.3, row, note, va="center", fontsize=8.5)
        print(name, f"{mid:.1f} {min(ratios):.1f} {max(ratios):.1f} {len(ratios)}/{planned}")
    ax.axvline(1, color=MUTED, linewidth=1, linestyle="--")
    ax.text(1.15, -0.55, "equal to Git", fontsize=8, color=MUTED, va="center")
    ax.set_yticks(range(len(systems)), [SYSTEMS[n] + " adapter" for n in systems])
    ax.set_ylim(len(systems) - 0.4, -0.8)
    ax.set_xlim(0, highest + 4.5)
    ax.set_xlabel("Times as many verified tasks per second with the Git backend")
    ax.xaxis.grid(True, color=GRID)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    fig.text(0.01, 0.02, "One shared macOS host, one session per batch, 10 and 20 workers, independent edits, "
             "tiny repositories.\nHollow dot: publishes under a cooperative lock, a weaker guarantee than Git's. "
             "Oak runs through a server and is not ranked here.\nJujutsu ran earlier, on a busier host.",
             fontsize=8.5, color=MUTED)
    save(fig, "c6-matched-adapter-ratios.png")


if __name__ == "__main__":
    scaling()
    setup_failures()
    verifier_capacity()
    coverage()
    backend_ratios()
