#!/usr/bin/env python3
"""Stage B prompt tuning: Qwen check labels vs the Stage B owner's dev verdicts.

  --template  write final/dev_verdicts.csv with one empty row per dev task
  (default)   print agreement for every prompt version that has dev check records

Fill human_pass with 1 if the dev FIRST edit fully satisfies the request
(requested change + preservation + usable), else 0. These are tuning notes
only and are never reported as results (FINAL_EXPERIMENT_PLAN.md, Stage B).
"""

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import ROOT, load_manifest, out_dirs  # noqa: E402

VERDICTS = ROOT / "final/dev_verdicts.csv"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--template", action="store_true")
    parser.add_argument("--name", default="final")
    args = parser.parse_args()
    dev = [task for task in load_manifest() if task["split"] == "dev"]
    if args.template:
        if VERDICTS.exists():
            raise SystemExit(f"{VERDICTS} exists")
        with VERDICTS.open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(["task_id", "instruction", "human_pass", "note"])
            for task in dev:
                writer.writerow([task["task_id"], task["instruction"], "", ""])
        print(f"Wrote {VERDICTS}; fill human_pass after viewing the dev contact sheet")
        return
    with VERDICTS.open(newline="") as stream:
        human = {row["task_id"]: row["human_pass"] for row in csv.DictReader(stream)}
    if any(human.get(task["task_id"]) not in ("0", "1") for task in dev):
        raise SystemExit("Every dev task needs human_pass 0 or 1")
    images, _ = out_dirs(args.name)
    versions = sorted({path.parent.parent.name for path in images.glob("*/*/qwen/check.json")})
    for version in versions:
        agree, rows = 0, []
        for task in dev:
            path = images / task["task_id"] / version / "qwen" / "check.json"
            record = json.loads(path.read_text()) if path.exists() else {}
            label = (record.get("decision") or {}).get("label") or record.get("status", "missing")
            # The pipeline treats an unparseable check as unflagged (stop, no repair),
            # so it counts as "pass" here too.
            qwen_pass = label in ("pass", "parse_failed")
            match = qwen_pass == (human[task["task_id"]] == "1")
            agree += match
            rows.append(f"| {task['task_id']} | {human[task['task_id']]} | {label} | {'yes' if match else 'NO'} |")
        parse_failed = sum("parse_failed" in row for row in rows)
        print(f"\n### Prompt {version}: Qwen agrees with dev verdicts on {agree}/{len(dev)}"
              f" ({parse_failed} parse_failed, scored as pass)\n")
        print("| Task | Human pass | Qwen label | Agree |\n| --- | --- | --- | --- |")
        print("\n".join(rows))


if __name__ == "__main__":
    main()
