#!/usr/bin/env python3
"""Run the final three-condition experiment (FINAL_EXPERIMENT_PLAN.md).

Stages (resumable; existing images are never overwritten):
  edits    first edit + independent second sample for every task
  check    Qwen check of every first edit
  repair   one repair per flagged task with a valid, category-specific proposal
  compare  Qwen compare: first vs second (two-sample), first vs repair (EditAgentLite)
  assemble conditions.csv: selected image and logical cost per task x condition
  freeze   checksums + contact sheet of every image for the selected split
  all      edits, check, repair, compare, assemble

Examples:
  python3 scripts/final_run.py --split dev --stage all
  python3 scripts/final_run.py --split test --stage all
  python3 scripts/final_run.py --tasks removal_0808_1,lighting_1126_7 --name final_smoke --stage all
"""

import argparse
import csv
import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import (FIRST_SEED, ORDER_SEED, REPAIR_FACTOR_RANGE,  # noqa: E402
                          REPAIR_MIN_DELTA, ROOT, SECOND_SEED, TOOL_CONTRAST, TOOL_FACTORS,
                          Timer, active_prompt_version, append_jsonl, load_manifest, out_dirs,
                          read_jsonl, rel, source_path)

FAKE = os.environ.get("EDITAGENTLITE_FAKE_MODELS") == "1"
CONDITIONS = ("one_shot", "two_sample", "editagentlite")


class Run:
    def __init__(self, name, tasks):
        self.name = name
        self.images, self.artifacts = out_dirs(name)
        self.artifacts.mkdir(parents=True, exist_ok=True)
        self.calls = self.artifacts / "calls.jsonl"
        self.tasks = tasks
        # Prompt-dependent outputs (Qwen records, repairs) live under the active prompt
        # version, so Stage B can compare versions on dev without touching first edits.
        self.version = active_prompt_version()

    # ---------- paths ----------
    def image(self, task, role):
        if role == "repair":
            return self.images / task["task_id"] / self.version / "repair" / "edited.png"
        return self.images / task["task_id"] / role / "edited.png"

    def qwen_record(self, task, name):
        return self.images / task["task_id"] / self.version / "qwen" / f"{name}.json"

    def job_id(self, task, step):
        """Prompt-dependent steps carry the prompt version in their job ID."""
        if step in ("first", "second"):
            return f"{task['task_id']}:{step}"
        return f"{task['task_id']}:{self.version}:{step}"

    def record(self, path):
        return json.loads(path.read_text()) if path.exists() else None

    # ---------- job execution with one technical rerun ----------
    def failed_attempts(self, job_id):
        return sum(1 for row in read_jsonl(self.calls)
                   if row.get("job_id") == job_id and row.get("status") == "execution_failed")

    def run_worker(self, kind, jobs):
        python = {"bagel": os.environ.get("EDITAGENTLITE_BAGEL_PY", str(ROOT / ".venv-bagel/bin/python")),
                  "qwen": os.environ.get("EDITAGENTLITE_QWEN_PY", str(ROOT / ".venv-qwen/bin/python"))}[kind]
        if FAKE and not Path(python).exists():
            python = sys.executable
        for _pass in (1, 2):
            pending = []
            for job in jobs:
                if (ROOT / job["output"]).exists():
                    continue
                failures = self.failed_attempts(job["job_id"])
                if failures >= 2:
                    continue  # original + one identical technical rerun already failed
                pending.append({**job, "attempt": failures + 1})
            if not pending:
                return
            job_file = self.artifacts / "jobs" / f"{kind}_{pending[0]['stage']}_{len(read_jsonl(self.calls))}.jsonl"
            job_file.parent.mkdir(parents=True, exist_ok=True)
            job_file.write_text("".join(json.dumps(job) + "\n" for job in pending))
            script = ROOT / f"scripts/final_{kind}_worker.py"
            print(f"[{kind}] pass {_pass}: {len(pending)} job(s)", flush=True)
            subprocess.run([python, str(script), "--jobs", str(job_file), "--calls", str(self.calls)],
                           cwd=ROOT, check=False)

    def run_tool(self, task, role, factor, job_id):
        output = self.image(task, role)
        if output.exists() or self.failed_attempts(job_id) >= 2:
            return
        output.parent.mkdir(parents=True, exist_ok=True)
        src = source_path(task)
        row = {"job_id": job_id, "task_id": task["task_id"], "stage": "repair" if role == "repair" else "edit",
               "role": role, "seed": None, "attempt": self.failed_attempts(job_id) + 1,
               "tool_or_model": "Pillow", "model_revision": f"Pillow {Image.__version__}",
               "method": f"Pillow brightness={factor}, contrast={TOOL_CONTRAST}",
               "brightness_factor": factor, "input_image": rel(src), "output_image": None,
               "load_seconds": 0.0, "peak_gpu_bytes": None, "status": "ok", "error": None, "fake": False}
        try:
            with Timer() as timer:
                image = Image.open(src).convert("RGB")
                image = ImageEnhance.Brightness(image).enhance(factor)
                image = ImageEnhance.Contrast(image).enhance(TOOL_CONTRAST)
                image.save(output)
            row.update(timer.fields())
            row["output_image"] = rel(output)
        except Exception as exc:
            row.update({"status": "execution_failed", "error": f"{type(exc).__name__}: {exc}",
                        "elapsed_seconds": None})
        (output.parent / "run.json").write_text(json.dumps(row, indent=2) + "\n")
        append_jsonl(self.calls, row)

    # ---------- stages ----------
    def edits(self):
        bagel_jobs = []
        for task in self.tasks:
            for role, seed in (("first", FIRST_SEED), ("second", SECOND_SEED)):
                job_id = self.job_id(task, role)
                if task["category"] == "lighting":
                    self.run_tool(task, role, TOOL_FACTORS[task["direction"]][role], job_id)
                else:
                    bagel_jobs.append({"job_id": job_id, "task_id": task["task_id"], "stage": "edit",
                                       "role": role, "instruction": task["instruction"], "seed": seed,
                                       "source": rel(source_path(task)),
                                       "output": rel(self.image(task, role))})
        self.run_worker("bagel", bagel_jobs)

    def check(self):
        jobs = []
        for task in self.tasks:
            first = self.image(task, "first")
            if not first.exists():
                continue
            jobs.append({"job_id": self.job_id(task, "check"), "task_id": task["task_id"],
                         "stage": "check", "role": "check", "category": task["category"],
                         "direction": task["direction"], "instruction": task["instruction"],
                         "first_factor": TOOL_FACTORS[task["direction"]]["first"] if task["direction"] else None,
                         "source": rel(source_path(task)), "edited": rel(first),
                         "output": rel(self.qwen_record(task, "check"))})
        self.run_worker("qwen", jobs)

    def repair_spec(self, task, decision):
        """Return (spec, None) or (None, reason) for a flagged task (Section 2 repair rules)."""
        if task["category"] == "removal":
            text = decision.get("repair_instruction")
            if decision.get("repair_action") != "bagel":
                return None, f"repair_action {decision.get('repair_action')!r} is not 'bagel'"
            if not isinstance(text, str) or not text.strip() or text.strip().lower() == "null":
                return None, "missing repair_instruction"
            return {"route": "bagel", "instruction": text.strip()}, None
        if decision.get("repair_action") != "tool":
            return None, f"repair_action {decision.get('repair_action')!r} is not 'tool'"
        try:
            factor = round(float(decision.get("brightness_factor")), 3)
        except (TypeError, ValueError):
            return None, "brightness_factor is not a number"
        low, high = REPAIR_FACTOR_RANGE
        first = TOOL_FACTORS[task["direction"]]["first"]
        if not low <= factor <= high:
            return None, f"factor {factor} outside [{low}, {high}]"
        if (task["direction"] == "up") != (factor > 1.0):
            return None, f"factor {factor} does not match direction {task['direction']}"
        if abs(factor - first) < REPAIR_MIN_DELTA:
            return None, f"factor {factor} within {REPAIR_MIN_DELTA} of first factor {first}"
        return {"route": "tool", "brightness_factor": factor}, None

    def repair_decisions(self):
        decisions = {}
        for task in self.tasks:
            check = self.record(self.qwen_record(task, "check"))
            if check is None:
                continue
            entry = {"task_id": task["task_id"], "check_status": check["status"],
                     "label": (check.get("decision") or {}).get("label")}
            if check["status"] != "ok":
                entry.update(flagged=False, outcome="check_" + check["status"])
            elif entry["label"] == "pass":
                entry.update(flagged=False, outcome="stop_pass")
            else:
                spec, reason = self.repair_spec(task, check["decision"])
                entry.update(flagged=True, spec=spec, reason=reason,
                             outcome="repair" if spec else "unsupported_repair")
            decisions[task["task_id"]] = entry
        path = self.artifacts / f"repair_decisions_{self.version}.json"
        existing = json.loads(path.read_text()) if path.exists() else {}
        existing.update(decisions)
        path.write_text(json.dumps(existing, indent=2) + "\n")
        return decisions

    def repair(self):
        bagel_jobs = []
        decisions = self.repair_decisions()
        for task in self.tasks:
            entry = decisions.get(task["task_id"])
            if not entry or entry["outcome"] != "repair":
                continue
            spec = entry["spec"]
            job_id = self.job_id(task, "repair")
            if spec["route"] == "tool":
                self.run_tool(task, "repair", spec["brightness_factor"], job_id)
            else:
                bagel_jobs.append({"job_id": job_id, "task_id": task["task_id"], "stage": "repair",
                                   "role": "repair", "instruction": spec["instruction"], "seed": SECOND_SEED,
                                   "source": rel(source_path(task)),
                                   "output": rel(self.image(task, "repair"))})
        self.run_worker("bagel", bagel_jobs)

    def compare(self):
        jobs = []
        for task in self.tasks:
            for name, other in (("compare_two_sample", "second"), ("compare_agent", "repair")):
                first, alt = self.image(task, "first"), self.image(task, other)
                if not (first.exists() and alt.exists()):
                    continue
                coin = random.Random(f"{ORDER_SEED}:{task['task_id']}:{name}").random() < 0.5
                stages = {"A": "first", "B": other} if coin else {"A": other, "B": "first"}
                paths = {slot: rel(self.image(task, stage)) for slot, stage in stages.items()}
                jobs.append({"job_id": self.job_id(task, name), "task_id": task["task_id"],
                             "stage": "compare", "role": name.replace("compare_", ""),
                             "instruction": task["instruction"], "source": rel(source_path(task)),
                             "candidates": paths, "stages": stages,
                             "output": rel(self.qwen_record(task, name))})
        self.run_worker("qwen", jobs)

    def assemble(self):
        calls = {}
        for row in read_jsonl(self.calls):
            if row.get("job_id") and row.get("status") == "ok":
                calls[row["job_id"]] = row
        decisions = self.repair_decisions()
        rows = []
        for task in self.tasks:
            tid = task["task_id"]
            removal = task["category"] == "removal"

            def edit_cost(role):
                call = calls.get(self.job_id(task, role))
                return {"bagel": int(removal), "tool": int(not removal), "seconds": (call or {}).get("elapsed_seconds") or 0.0}

            first_ok = self.image(task, "first").exists()
            base = {"task_id": tid, "category": task["category"], "split": task["split"]}
            if not first_ok:
                for condition in CONDITIONS:
                    rows.append({**base, "condition": condition, "status": "execution_failed",
                                 "selected_stage": "", "selected_image": ""})
                continue
            first = edit_cost("first")
            # one-shot
            rows.append({**base, "condition": "one_shot", "status": "ok", "selected_stage": "first",
                         "edit_actions": 1, "bagel_calls": first["bagel"], "tool_calls": first["tool"],
                         "qwen_calls": 0, "seconds": round(first["seconds"], 3), "note": ""})
            # two-sample
            second = edit_cost("second")
            cmp_two = self.record(self.qwen_record(task, "compare_two_sample"))
            note = ""
            if not self.image(task, "second").exists():
                selected, note = "first", "second sample execution_failed; first kept"
            elif cmp_two and cmp_two["status"] == "ok":
                selected = cmp_two["selected_stage"]
            else:
                selected, note = "first", "compare failed; first kept"
            rows.append({**base, "condition": "two_sample", "status": "ok", "selected_stage": selected,
                         "edit_actions": 2, "bagel_calls": first["bagel"] + second["bagel"],
                         "tool_calls": first["tool"] + second["tool"],
                         "qwen_calls": 1 if cmp_two else 0,
                         "seconds": round(first["seconds"] + second["seconds"] +
                                          ((cmp_two or {}).get("elapsed_seconds") or 0.0), 3), "note": note})
            # EditAgentLite
            check = self.record(self.qwen_record(task, "check"))
            entry = decisions.get(tid, {})
            seconds = first["seconds"] + ((check or {}).get("elapsed_seconds") or 0.0)
            actions, bagel, tool, qwen = 1, first["bagel"], first["tool"], 1 if check else 0
            selected, note = "first", entry.get("outcome", "no_check")
            if entry.get("outcome") == "repair":
                actions += 1
                route = entry["spec"]["route"]
                bagel += int(route == "bagel")
                tool += int(route == "tool")
                repair_call = calls.get(self.job_id(task, "repair"))
                seconds += (repair_call or {}).get("elapsed_seconds") or 0.0
                cmp_agent = self.record(self.qwen_record(task, "compare_agent"))
                if not self.image(task, "repair").exists():
                    note = "repair execution_failed; first kept"
                elif cmp_agent and cmp_agent["status"] == "ok":
                    qwen += 1
                    seconds += cmp_agent.get("elapsed_seconds") or 0.0
                    selected = cmp_agent["selected_stage"]
                    note = "repaired; compare picked " + selected
                else:
                    qwen += 1 if cmp_agent else 0
                    note = "compare failed; first kept"
            rows.append({**base, "condition": "editagentlite", "status": "ok", "selected_stage": selected,
                         "edit_actions": actions, "bagel_calls": bagel, "tool_calls": tool,
                         "qwen_calls": qwen, "seconds": round(seconds, 3), "note": note})
        for row in rows:
            row["prompt_version"] = self.version
            if row.get("selected_stage"):
                row["selected_image"] = rel(self.image({"task_id": row["task_id"]}, row["selected_stage"]))
        fields = ["task_id", "category", "split", "prompt_version", "condition", "status", "selected_stage", "selected_image",
                  "edit_actions", "bagel_calls", "tool_calls", "qwen_calls", "seconds", "note"]
        path = self.artifacts / f"conditions_{self.split_label()}_{self.version}.csv"
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        print(f"Wrote {len(rows)} rows to {rel(path)}")

    def freeze(self):
        lines, cells = [], []
        for task in self.tasks:
            src = source_path(task)
            row = [("source", src)]
            for role in ("first", "second", "repair"):
                path = self.image(task, role)
                if path.exists():
                    lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {rel(path)}")
                    row.append((role, path))
            for name in ("check", "compare_two_sample", "compare_agent"):
                path = self.qwen_record(task, name)
                if path.exists():
                    lines.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {rel(path)}")
            cells.append((task["task_id"], row))
        label = f"{self.split_label()}_{self.version}"
        (self.artifacts / f"checksums_{label}.sha256").write_text("\n".join(lines) + "\n")
        size, pad = 200, 18
        sheet = Image.new("RGB", (size * 4, (size + pad) * len(cells)), "white")
        draw = ImageDraw.Draw(sheet)
        for r, (tid, row) in enumerate(cells):
            for c, (role, path) in enumerate(row):
                image = Image.open(path).convert("RGB")
                image.thumbnail((size, size))
                sheet.paste(image, (c * size, r * (size + pad)))
                draw.text((c * size + 3, r * (size + pad) + size + 2), f"{tid} {role}", fill="black")
        sheet.save(self.artifacts / f"contact_sheet_{label}.jpg", quality=85)
        print(f"Froze {len(lines)} files for {label}")

    def split_label(self):
        splits = sorted({task["split"] for task in self.tasks})
        return splits[0] if len(splits) == 1 else "mixed"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--split", choices=["dev", "test"])
    parser.add_argument("--tasks", help="Comma-separated task IDs (smoke tests)")
    parser.add_argument("--stage", required=True,
                        choices=["edits", "check", "repair", "compare", "assemble", "freeze", "all"])
    parser.add_argument("--name", default="final", help="Output folder name under outputs/")
    args = parser.parse_args()
    if FAKE and "fake" not in args.name:
        parser.error("EDITAGENTLITE_FAKE_MODELS=1 requires an output --name containing 'fake'")
    tasks = load_manifest()
    if args.split:
        tasks = [task for task in tasks if task["split"] == args.split]
    if args.tasks:
        wanted = args.tasks.split(",")
        missing = set(wanted) - {task["task_id"] for task in tasks}
        if missing:
            parser.error(f"Not in manifest/split: {sorted(missing)}")
        tasks = [task for task in tasks if task["task_id"] in wanted]
    if not args.split and not args.tasks:
        parser.error("give --split or --tasks")
    run = Run(args.name, tasks)
    stages = ["edits", "check", "repair", "compare", "assemble"] if args.stage == "all" else [args.stage]
    for stage in stages:
        print(f"== {stage} ({len(tasks)} tasks, outputs/{args.name})", flush=True)
        getattr(run, stage)()


if __name__ == "__main__":
    main()
