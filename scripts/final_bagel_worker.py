#!/usr/bin/env python3
"""Persistent BAGEL worker: load BAGEL-7B-MoT NF4 once, run a JSONL job list.

Each job is {"job_id", "task_id", "stage", "role", "instruction", "seed",
"source", "output", "attempt"}. Results append to the calls log given by
--calls. Existing outputs are never overwritten. A failed job is logged and the
worker moves on; the orchestrator decides on the single technical rerun.

EDITAGENTLITE_FAKE_MODELS=1 replaces BAGEL with a CPU blur so the plumbing can
be tested off-GPU. Fake records are labelled and the orchestrator only allows
them in output folders whose name contains "fake".
"""

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import (BAGEL_STEPS, ROOT, Timer, append_jsonl, model_revision,  # noqa: E402
                          now_iso, read_jsonl, rel)

FAKE = os.environ.get("EDITAGENTLITE_FAKE_MODELS") == "1"
MODEL_DIR = ROOT / "models/BAGEL-7B-MoT"


def load_bagel():
    if FAKE:
        return None, None
    sys.path.insert(0, str(ROOT / "external/Bagel"))
    sys.argv = ["app.py", "--mode", "2", "--model_path", str(MODEL_DIR)]
    import app as bagel  # loads weights at import time (NF4, mode 2)
    import torch
    return bagel, torch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--calls", required=True)
    args = parser.parse_args()
    jobs = read_jsonl(args.jobs)
    revision = "FAKE" if FAKE else model_revision(MODEL_DIR)
    process = {"stage": "process", "tool_or_model": "BAGEL-7B-MoT", "model_revision": revision,
               "fake": FAKE, "jobs": len(jobs), "load_started_at": now_iso()}
    start = time.monotonic()
    bagel, torch = load_bagel()
    process["load_seconds"] = round(time.monotonic() - start, 3)
    process["load_ended_at"] = now_iso()
    append_jsonl(args.calls, process)
    print(json.dumps(process), flush=True)
    for job in jobs:
        output = ROOT / job["output"]
        if output.exists():
            print(f"skip existing {job['job_id']}", flush=True)
            continue
        output.parent.mkdir(parents=True, exist_ok=True)
        source = Image.open(ROOT / job["source"]).convert("RGB")
        row = {key: job[key] for key in ("job_id", "task_id", "stage", "role", "seed", "attempt")}
        row.update({"tool_or_model": "BAGEL-7B-MoT", "model_revision": revision, "fake": FAKE,
                    "method": f"BAGEL-7B-MoT NF4, {BAGEL_STEPS} timesteps, app.py default cfg",
                    "instruction": job["instruction"], "input_image": rel(job["source"]),
                    "output_image": None, "load_seconds": 0.0, "peak_gpu_bytes": None,
                    "status": "ok", "error": None})
        try:
            if torch is not None:
                torch.cuda.reset_peak_memory_stats()
            with Timer() as timer:
                if FAKE:
                    edited = source.filter(ImageFilter.GaussianBlur(2))
                else:
                    edited, _ = bagel.edit_image(source, job["instruction"], seed=job["seed"],
                                                 num_timesteps=BAGEL_STEPS)
            row.update(timer.fields())
            row["bagel_output_size"] = list(edited.size)
            if edited.size != source.size:
                edited = edited.resize(source.size, Image.LANCZOS)
            row["saved_size"] = list(edited.size)
            row["resized_to_source"] = row["bagel_output_size"] != row["saved_size"]
            edited.save(output)
            row["output_image"] = rel(output)
            if torch is not None:
                row["peak_gpu_bytes"] = torch.cuda.max_memory_allocated()
        except Exception as exc:  # logged, never hidden
            row.update({"status": "execution_failed",
                        "error": f"{type(exc).__name__}: {exc}\n{traceback.format_exc()[-1500:]}"})
            row.setdefault("started_at", now_iso())
            row.setdefault("ended_at", now_iso())
            row.setdefault("elapsed_seconds", None)
        (output.parent / "run.json").write_text(json.dumps(row, indent=2) + "\n")
        append_jsonl(args.calls, row)
        print(json.dumps({k: row[k] for k in ("job_id", "status", "elapsed_seconds")}), flush=True)


if __name__ == "__main__":
    main()
