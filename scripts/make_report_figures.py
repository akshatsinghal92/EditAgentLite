"""Stage C2/D: report-layout figures and demo panels, built only from frozen, committed files.

Reads (never writes):
  outputs/final_artifacts/results_final.json          numbers for the cost/quality figure
  outputs/final_artifacts/fig_case_gallery.png        image panels (cropped, not re-generated)
  outputs/final_artifacts/final_ratings_consensus.csv human verdicts per candidate
  outputs/final_artifacts/calls.jsonl                 Qwen check labels
  final/manifest.csv                                  instructions

Writes:
  final/report/figures/fig_success_by_condition.png  report-size copy of the C1 bar chart
  final/report/figures/fig_quality_cost.png     full successes vs mean editing actions, direct-labelled
  final/report/figures/fig_case_gallery.png     the same five C1 cases, laid out to fit one report page legibly
  final/demo/panels/{source,first,repair}.png   removal_0249_3 panels for the demo

Why crops: the full-resolution images live in final_outputs.tgz on the shared drive. The frozen
gallery already holds every panel we need at ~400 px, which is enough for a printed report and a demo.
If the tarball is extracted, scripts/make_case_gallery.py remains the full-resolution source.

Usage: python3 scripts/make_report_figures.py
"""
import csv
import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "outputs/final_artifacts"
OUT = ROOT / "final/report/figures"
DEMO = ROOT / "final/demo/panels"

COLORS = {"one_shot": "#257de0", "two_sample": "#f47230", "editagentlite": "#00b894"}  # as in the C1 figures
NAMES = {"one_shot": "One-shot", "two_sample": "Two-sample", "editagentlite": "EditAgentLite"}

# Pixel boxes of the photo panels in the frozen fig_case_gallery.png (5 rows x 3 columns).
ROWS = [(152, 554), (761, 1163), (1369, 1771), (1978, 2380), (2587, 2988)]
COLS = [(41, 442), (510, 912), (980, 1382)]
# The five cases, in gallery order, as chosen in Stage C1 (title, task, third panel's stage).
CASES = [
    ("Clear success (Qwen pass, humans agree)", "lighting_0537_0", "second"),
    ("Repair hurt (good first edit flagged, repair over-brightened)", "lighting_0177_3", "repair"),
    ("Qwen false acceptance (object gone, scene not preserved)", "removal_0314_0", "second"),
    ("Qwen false rejection (repair unneeded, same outcome)", "lighting_1447_0", "repair"),
    ("Repair improved usability only, still a failure", "removal_0249_3", "repair"),
]
STAGE_NAMES = {"first": "First edit", "second": "Second sample", "repair": "Repair"}


def load():
    results = json.loads((ART / "results_final.json").read_text())
    rated = {(r["task_id"], r["stage"]): r for r in csv.DictReader(open(ART / "final_ratings_consensus.csv"))}
    manifest = {r["task_id"]: r for r in csv.DictReader(open(ROOT / "final/manifest.csv"))}
    checks = {}
    for line in open(ART / "calls.jsonl"):
        row = json.loads(line)
        if row.get("job_id", "").endswith(":v2:check"):
            checks[row["task_id"]] = (row.get("decision") or {}).get("label") or row.get("status")
    return results, rated, manifest, checks


def verdict(rated, task_id, stage):
    row = rated[(task_id, stage)]
    parts = "/".join(row[f] for f in ("requested_change", "preservation", "usability"))
    return f"{'SUCCESS' if row['full_success'] == '1' else 'fail'} ({parts})"


def success_by_condition(results):
    """Report-size copy of the C1 bar chart (same numbers, same colours, text legible at column width)."""
    plt.rcParams.update({"font.size": 8, "axes.edgecolor": "#888888", "axes.labelcolor": "#333333",
                         "xtick.color": "#555555", "ytick.color": "#555555"})
    fig, ax = plt.subplots(figsize=(3.3, 1.9), dpi=300)
    groups = [("removal", "Removal", 15), ("lighting", "Lighting", 15), ("all", "All tasks", 30)]
    width = 0.26
    for i, cond in enumerate(("one_shot", "two_sample", "editagentlite")):
        for g, (key, _, total) in enumerate(groups):
            value = results["primary"][cond][key]["full_success"]
            x = g + (i - 1) * (width + 0.02)
            ax.bar(x, value, width, color=COLORS[cond], label=NAMES[cond] if g == 0 else None)
            ax.text(x, value + 0.4, f"{value}/{total}", ha="center", va="bottom", fontsize=5.8, color="#333333")
    ax.set_xticks(range(len(groups)), [label for _, label, _ in groups])
    ax.tick_params(axis="x", length=0)
    ax.set_ylim(0, 30)
    ax.set_yticks(range(0, 31, 5))
    ax.set_ylabel("Full successes")
    ax.grid(True, axis="y", color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(loc="upper center", ncol=3, frameon=False, fontsize=7, bbox_to_anchor=(0.5, 1.2),
              handletextpad=0.3, columnspacing=1.0, handlelength=1.0)
    fig.savefig(OUT / "fig_success_by_condition.png", bbox_inches="tight")
    plt.close(fig)


def quality_cost(results):
    """Full successes vs mean editing actions. Seconds are left to the table: two-sample (150.5 s) and
    EditAgentLite (148.3 s) would sit on top of each other on a time axis."""
    plt.rcParams.update({"font.size": 8, "axes.edgecolor": "#888888", "axes.labelcolor": "#333333",
                         "xtick.color": "#555555", "ytick.color": "#555555"})
    fig, ax = plt.subplots(figsize=(3.3, 1.9), dpi=300)
    offsets = {"one_shot": (6, 6, "left"), "two_sample": (-6, 6, "right"), "editagentlite": (0, -13, "center")}
    for cond in ("one_shot", "two_sample", "editagentlite"):
        data = results["primary"][cond]
        x, y = data["mean_cost"]["edit_actions"], data["all"]["full_success"]
        ax.scatter([x], [y], s=36, color=COLORS[cond], edgecolor="white", linewidth=1.2, zorder=3,
                   label=NAMES[cond])
        dx, dy, ha = offsets[cond]
        ax.annotate(f"{NAMES[cond]} {y}/30", (x, y), xytext=(dx, dy), textcoords="offset points",
                    fontsize=6.8, color="#333333", ha=ha)
    ax.set_xlim(0.8, 2.2)
    ax.set_ylim(0, 30)
    ax.set_xlabel("Mean editing actions per task")
    ax.set_ylabel("Full successes (of 30)")
    ax.grid(True, color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(loc="upper center", ncol=3, frameon=False, fontsize=7, bbox_to_anchor=(0.5, 1.2),
              handletextpad=0.2, columnspacing=1.0)
    fig.savefig(OUT / "fig_quality_cost.png", bbox_inches="tight")
    plt.close(fig)


def gallery(rated, manifest, checks):
    frozen = Image.open(ART / "fig_case_gallery.png").convert("RGB")
    plt.rcParams.update({"font.size": 7.5})
    fig = plt.figure(figsize=(6.9, 7.3), dpi=300)
    grid = fig.add_gridspec(len(CASES), 4, width_ratios=[1, 1, 1, 1.35], left=0.005, right=0.995,
                            top=0.995, bottom=0.05, hspace=0.32, wspace=0.05)
    for r, (title, task_id, stage) in enumerate(CASES):
        y0, y1 = ROWS[r]
        panels = [("Source", None), ("First edit", "first"), (STAGE_NAMES[stage], stage)]
        for c, (name, rated_stage) in enumerate(panels):
            x0, x1 = COLS[c]
            ax = fig.add_subplot(grid[r, c])
            ax.imshow(frozen.crop((x0 + 1, y0 + 1, x1 - 1, y1 - 1)))
            ax.set_xticks([]); ax.set_yticks([])
            for spine in ax.spines.values():
                spine.set_visible(False)
            caption = name if rated_stage is None else f"{name}: {verdict(rated, task_id, rated_stage)}"
            ax.set_xlabel(caption, fontsize=6.8, labelpad=2)
        text = fig.add_subplot(grid[r, 3])
        text.axis("off")
        text.text(0.03, 0.97, f"({chr(97 + r)}) " + "\n".join(textwrap.wrap(title, 34)), fontsize=7.6,
                  fontweight="bold", va="top", transform=text.transAxes)
        body = (f"{task_id}\nQwen check: {checks[task_id]}\n\n"
                + "\n".join(textwrap.wrap(f"“{manifest[task_id]['instruction']}”", 38)))
        text.text(0.03, 0.55, body, fontsize=7, va="top", color="#333333", transform=text.transAxes)
    fig.text(0.005, 0.004, "Verdicts: majority of 3 blind raters, requested change / preservation / usability "
             "(1 = yes); SUCCESS = all three.", fontsize=6.5, color="#555555")
    fig.savefig(OUT / "fig_case_gallery.png")
    plt.close(fig)
    return frozen


def demo_panels(frozen):
    DEMO.mkdir(parents=True, exist_ok=True)
    y0, y1 = ROWS[4]
    for (x0, x1), name in zip(COLS, ("source", "first", "repair")):
        frozen.crop((x0 + 1, y0 + 1, x1 - 1, y1 - 1)).save(DEMO / f"{name}.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    results, rated, manifest, checks = load()
    success_by_condition(results)
    quality_cost(results)
    frozen = gallery(rated, manifest, checks)
    demo_panels(frozen)
    print("wrote", OUT / "fig_quality_cost.png", OUT / "fig_case_gallery.png", DEMO)


if __name__ == "__main__":
    main()
