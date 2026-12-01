#!/usr/bin/env python3
"""Select and freeze the 40-task final set (FINAL_EXPERIMENT_PLAN.md, Section 2).

Two phases, both before any model runs:

  --list    Apply the pilot regex filters, drop the eight pilot source images,
            sample each category with seed 2026, download source images in
            sampled order, and write final/screening_worksheet.csv.
  --freeze  Read final/screening_decisions.csv (manual, source-only screen),
            take the first 20 accepted tasks per category in sampled order,
            split 5 dev / 15 test, and write final/manifest.csv plus
            final/screening_log.csv.
"""

import argparse
import csv
import importlib.util
import json
import random
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/complex_edit/real"
FINAL = ROOT / "final"
BASE = "https://huggingface.co/datasets/UCSC-VLAA/Complex-Edit/resolve/main/test/real/"
SEED = 2026
PER_CATEGORY = 20
DEV_PER_CATEGORY = 5
SCREEN_AHEAD = 40  # candidates per category downloaded for screening
PILOT_IMAGES = {"0088", "0093", "0095", "0204", "0309", "0607", "0627", "0675"}
UP = re.compile(r"^(brighten|increase|enhance)\b", re.I)
DOWN = re.compile(r"^(dim|decrease)\b", re.I)


def pilot_filters():
    spec = importlib.util.spec_from_file_location("prepare_pilot", ROOT / "scripts/prepare_pilot.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def download(name, target):
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(BASE + name, target)


def sampled_candidates():
    """Eligible candidates per category, in seed-2026 sampled order."""
    pilot = pilot_filters()
    metadata = DATA / "metadata.jsonl"
    download("metadata.jsonl", metadata)
    pools = {"removal": [], "lighting": []}
    for line in metadata.read_text().splitlines():
        row = json.loads(line)
        image_id = Path(row["file_name"]).stem
        for index, edit in enumerate(row["edit"]["sequence"]):
            text = edit["instruction"]
            if (edit["name"] == "Remove an Object" and pilot.REMOVAL.fullmatch(text)
                    and not pilot.REMOVAL_EXCLUDE.search(text)):
                pools["removal"].append((row["file_name"], index, text))
            elif (edit["name"] == "Adjust Lighting" and pilot.LIGHTING.fullmatch(text)
                    and not pilot.LIGHTING_EXCLUDE.search(text)):
                pools["lighting"].append((row["file_name"], index, text))
    ordered = {}
    for category, pool in pools.items():
        rows = []
        for rank, (file_name, index, text) in enumerate(random.Random(SEED).sample(sorted(pool), len(pool))):
            image_id = Path(file_name).stem
            direction = ("up" if UP.match(text) else "down" if DOWN.match(text) else "") if category == "lighting" else ""
            rows.append({"rank": rank, "task_id": f"{category}_{image_id}_{index}", "source_id": image_id,
                         "instruction_index": index, "category": category, "direction": direction,
                         "instruction": text, "file_name": file_name})
        ordered[category] = rows
    return ordered


def automatic_exclusion(row, used_sources):
    if row["source_id"] in PILOT_IMAGES:
        return "Pilot source image (prompts were informed by pilot outputs)."
    if row["source_id"] in used_sources:
        return "Source image already used by an earlier same-category task in sampled order."
    if row["category"] == "lighting" and not row["direction"]:
        return "Lighting direction could not be determined from the instruction."
    return None


def list_phase():
    FINAL.mkdir(exist_ok=True)
    rows = []
    for category, ordered in sampled_candidates().items():
        used = set()  # one task per source image within a category
        kept = 0
        for row in ordered:
            reason = automatic_exclusion(row, used)
            if reason is None:
                used.add(row["source_id"])
                download(row["file_name"], DATA / row["file_name"])
                kept += 1
            rows.append({**row, "auto_exclusion": reason or ""})
            if kept >= SCREEN_AHEAD:
                break
    fields = ["rank", "task_id", "source_id", "instruction_index", "category", "direction",
              "instruction", "file_name", "auto_exclusion"]
    with (FINAL / "screening_worksheet.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} worksheet rows; screen sources with no auto_exclusion.")


def freeze_phase():
    manifest = FINAL / "manifest.csv"
    if manifest.exists():
        raise SystemExit(f"{manifest} exists; the final task set is frozen")
    with (FINAL / "screening_worksheet.csv").open(newline="") as stream:
        worksheet = list(csv.DictReader(stream))
    with (FINAL / "screening_decisions.csv").open(newline="") as stream:
        decisions = {row["task_id"]: row for row in csv.DictReader(stream)}
    tasks, exclusions = [], []
    for category in ("removal", "lighting"):
        accepted = 0
        for row in (r for r in worksheet if r["category"] == category):
            if accepted == PER_CATEGORY:
                break
            if row["auto_exclusion"]:
                exclusions.append({"task_id": row["task_id"], "stage": "automatic",
                                   "reason": row["auto_exclusion"]})
                continue
            decision = decisions.get(row["task_id"])
            if decision is None:
                raise SystemExit(f"No screening decision for {row['task_id']}")
            if decision["decision"] != "accept":
                exclusions.append({"task_id": row["task_id"], "stage": "manual",
                                   "reason": decision["reason"]})
                continue
            tasks.append({"task_id": row["task_id"], "source_id": row["source_id"],
                          "instruction_index": row["instruction_index"], "category": category,
                          "direction": row["direction"],
                          "split": "dev" if accepted < DEV_PER_CATEGORY else "test",
                          "instruction": row["instruction"],
                          "source_path": f"data/complex_edit/real/{row['file_name']}",
                          "selection_seed": SEED})
            accepted += 1
        if accepted < PER_CATEGORY:
            print(f"WARNING: only {accepted} accepted {category} tasks")
    with manifest.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(tasks[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(tasks)
    with (FINAL / "screening_log.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["task_id", "stage", "reason"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(exclusions)
    counts = {(t["category"], t["split"]): 0 for t in tasks}
    for task in tasks:
        counts[(task["category"], task["split"])] += 1
    print(f"Froze {len(tasks)} tasks {counts}; {len(exclusions)} exclusions logged")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--list", action="store_true")
    group.add_argument("--freeze", action="store_true")
    args = parser.parse_args()
    list_phase() if args.list else freeze_phase()


if __name__ == "__main__":
    main()
