#!/usr/bin/env python3
"""Stage C1 step 5: case gallery (fig_case_gallery.png) from chosen test tasks.

Run after scripts/analyze_final.py. Each --case is TASK_ID:STAGE:TITLE, where STAGE is
the candidate to show next to the first edit (repair or second), or "first" to show the
first edit alone. Each row shows source | first | STAGE, captioned with the instruction,
Qwen's check label and the human consensus (requested change / preservation / usability,
majority of 3) for every candidate shown.

  python3 scripts/make_case_gallery.py \\
      --case removal_XXXX_1:first:"Clear success" \\
      --case lighting_XXXX_2:repair:"Repair helped" \\
      --case removal_XXXX_0:first:"Qwen false acceptance"
"""

import argparse
import csv
import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import ROOT, active_prompt_version, load_manifest, out_dirs  # noqa: E402

FIELDS = ("requested_change", "preservation", "usability")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--case", action="append", required=True, metavar="TASK_ID:STAGE:TITLE")
    parser.add_argument("--name", default="final")
    parser.add_argument("--out", help="output PNG (default outputs/<name>_artifacts/fig_case_gallery.png)")
    args = parser.parse_args()

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image

    images, artifacts = out_dirs(args.name)
    version = active_prompt_version()
    tasks = {task["task_id"]: task for task in load_manifest()}
    with (artifacts / "final_ratings_consensus.csv").open(newline="") as stream:
        rated = {(row["task_id"], row["stage"]): row for row in csv.DictReader(stream)}

    cases = []
    for spec in args.case:
        task_id, stage, title = (spec.split(":", 2) + [""])[:3]
        if task_id not in tasks or tasks[task_id]["split"] != "test":
            parser.error(f"{task_id} is not a test task")
        if stage not in ("first", "second", "repair"):
            parser.error(f"{spec}: STAGE must be first, second or repair")
        cases.append((tasks[task_id], stage, title))

    def path_for(task_id, stage):
        if stage == "repair":
            return images / task_id / version / "repair/edited.png"
        return images / task_id / stage / "edited.png"

    def verdict(task_id, stage):
        row = rated.get((task_id, stage))
        if row is None:
            return "not rated"
        parts = "/".join(row[f] for f in FIELDS)
        return f"{'SUCCESS' if row['full_success'] == '1' else 'fail'} ({parts})"

    plt.rcParams.update({"font.size": 8})
    # Each case is a caption strip above a row of three images.
    fig = plt.figure(figsize=(7.2, 3.0 * len(cases) + 0.6), dpi=200)
    grid = fig.add_gridspec(2 * len(cases), 3, height_ratios=[0.34, 2.3] * len(cases),
                            left=0.02, right=0.98, top=0.99, bottom=0.6 / (3.0 * len(cases) + 0.6),
                            hspace=0.32, wspace=0.06)
    for index, (task, stage, title) in enumerate(cases):
        text_ax = fig.add_subplot(grid[2 * index, :])
        text_ax.axis("off")
        row_axes = [fig.add_subplot(grid[2 * index + 1, col]) for col in range(3)]
        task_id = task["task_id"]
        check_path = images / task_id / version / "qwen/check.json"
        check = json.loads(check_path.read_text()) if check_path.exists() else {}
        label = (check.get("decision") or {}).get("label") or check.get("status", "no check")
        panels = [("Source", ROOT / task["source_path"], None), ("First edit", path_for(task_id, "first"), "first")]
        if stage != "first":
            panels.append((stage.capitalize(), path_for(task_id, stage), stage))
        for ax in row_axes:
            ax.axis("off")
        for ax, (name, path, rated_stage) in zip(row_axes, panels):
            if not Path(path).exists():
                raise SystemExit(f"missing image {path} (run scripts/c1_preflight.py --download for sources)")
            ax.imshow(Image.open(path).convert("RGB"))
            caption = name if rated_stage is None else f"{name}\nhumans: {verdict(task_id, rated_stage)}"
            ax.text(0.5, -0.03, caption, fontsize=7.5, ha="center", va="top", transform=ax.transAxes)
        heading = f"{title + ': ' if title else ''}{task_id}  |  Qwen check: {label}"
        instruction = textwrap.fill(f"“{task['instruction']}”", 110)
        text_ax.text(0, 0.0, heading, fontsize=8.5, fontweight="bold", va="bottom", ha="left",
                     transform=text_ax.transAxes)
        text_ax.text(0, -0.08, instruction, fontsize=8, va="top", ha="left", transform=text_ax.transAxes)
    fig.text(0.02, 0.004, "humans: majority of 3 raters, requested change / preservation / usability (1 = yes); "
             "SUCCESS = all three.", fontsize=6.5, color="#555555")
    out = Path(args.out) if args.out else artifacts / "fig_case_gallery.png"
    fig.savefig(out, bbox_inches="tight")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
