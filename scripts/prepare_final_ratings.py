#!/usr/bin/env python3
"""Stage C step 1: blind rating packet for the unique test candidates.

Collects every first edit, second sample and repair (frozen prompt version) for
the test split, shuffles them with seed 2026, and writes:

  outputs/final_artifacts/rating_packet/
      R###.jpg          source | candidate, instruction on top; no condition/stage/seed
      rater_{1,2,3}.csv one blank form per rater, each in its own seeded order
      README.md         the Section 4 rubric
  outputs/final_artifacts/rating_key_PRIVATE.csv   case -> task/stage/path (do not open while rating)
"""

import argparse
import csv
import random
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import ROOT, active_prompt_version, load_manifest, out_dirs, rel, source_path  # noqa: E402

RUBRIC = """# Blind image ratings: EditAgentLite final experiment

Each `R###.jpg` card shows the SOURCE image on the left, one edited CANDIDATE on the right,
and the edit instruction on top. Cards are shuffled; nothing tells you how a candidate was
made, and several cards may share a source image. Rate every card on its own.

Fill your own `rater_N.csv` only. Do not discuss cards with other raters and do not open
`rating_key_PRIVATE.csv`. Put 1 (yes) or 0 (no) in each column:

- **requested_change**: The instruction is clearly carried out. For removal, no recognisable
  part of the named object remains. For lighting, the overall brightness changed in the
  requested direction by a noticeable amount.
- **preservation**: Nothing else changed beyond what the request needs: no new objects, no
  removed unrelated objects, no changed layout, identity, colour cast or text.
- **usability**: You would accept this image as the final result without further editing.
  Visible smears, blur, warped structure, odd textures, clipped highlights or crushed
  shadows mean 0. Judge usability independently of the other two answers.
- **notes**: optional, one short phrase.

Return the completed CSV unchanged otherwise (same rows, same order).
"""


def font(size):
    for name in ("DejaVuSans.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def card(source, candidate, instruction, case_id, target):
    side, top, gap = 560, 92, 16
    canvas = Image.new("RGB", (side * 2 + gap * 3, side + top + 40), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((gap, 10), case_id, fill="black", font=font(26))
    for i, line in enumerate(textwrap.wrap(instruction, 80)[:2]):
        draw.text((gap + 90, 12 + i * 28), line, fill="black", font=font(22))
    for k, (path, label) in enumerate(((source, "SOURCE"), (candidate, "CANDIDATE"))):
        image = Image.open(path).convert("RGB")
        image.thumbnail((side, side), Image.LANCZOS)
        x = gap + k * (side + gap)
        canvas.paste(image, (x + (side - image.width) // 2, top))
        draw.text((x, top + side + 8), label, fill="black", font=font(20))
    canvas.save(target, quality=92)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="final")
    parser.add_argument("--split", default="test")
    args = parser.parse_args()
    images, artifacts = out_dirs(args.name)
    version = active_prompt_version()
    packet = artifacts / "rating_packet"
    key_path = artifacts / "rating_key_PRIVATE.csv"
    if key_path.exists():
        raise SystemExit(f"{key_path} exists; the rating packet is frozen")
    packet.mkdir(parents=True, exist_ok=True)
    candidates = []
    for task in (t for t in load_manifest() if t["split"] == args.split):
        for stage, path in (("first", images / task["task_id"] / "first/edited.png"),
                            ("second", images / task["task_id"] / "second/edited.png"),
                            ("repair", images / task["task_id"] / version / "repair/edited.png")):
            if path.exists():
                candidates.append((task, stage, path))
    random.Random(2026).shuffle(candidates)
    key = []
    for index, (task, stage, path) in enumerate(candidates, 1):
        case_id = f"R{index:03d}"
        card(source_path(task), path, task["instruction"], case_id, packet / f"{case_id}.jpg")
        key.append({"case_id": case_id, "task_id": task["task_id"], "category": task["category"],
                    "stage": stage, "prompt_version": version, "candidate_path": rel(path)})
    with key_path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(key[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(key)
    fields = ["rater_id", "case_id", "requested_change", "preservation", "usability", "notes"]
    for rater in (1, 2, 3):
        order = [row["case_id"] for row in key]
        random.Random(2026 + rater).shuffle(order)
        with (packet / f"rater_{rater}.csv").open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows({"rater_id": f"rater_{rater}", "case_id": case_id, "requested_change": "",
                              "preservation": "", "usability": "", "notes": ""} for case_id in order)
    (packet / "README.md").write_text(RUBRIC)
    counts = {}
    for row in key:
        counts[row["stage"]] = counts.get(row["stage"], 0) + 1
    print(f"Prepared {len(key)} blind cards {counts} and three rating forms in {rel(packet)}")


if __name__ == "__main__":
    main()
