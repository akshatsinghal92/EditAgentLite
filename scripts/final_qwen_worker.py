#!/usr/bin/env python3
"""Persistent Qwen3-VL worker for `check` and `compare` jobs (default: Qwen3-VL-4B-Thinking).

Stage E passes --model (any models/<name> Qwen3-VL checkpoint) and --prompt-version; without
them the behaviour is exactly the Stage A-C pipeline.

check job:   {"job_id","task_id","stage":"check","role","category","direction",
              "instruction","first_factor","source","edited","output","attempt"}
compare job: {"job_id","task_id","stage":"compare","role","instruction","source",
              "candidates":{"A":path,"B":path},"stages":{"A":..,"B":..},"output","attempt"}

Decoding is greedy. A parse failure gets exactly one retry with twice the token
budget (a truncated thinking trace is the usual cause); both attempts are kept.
Prompts come only from final/prompts/<ACTIVE>.json.
"""

import argparse
import json
import os
import re
import sys
import time
import traceback
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import (LABELS, QWEN_MAX_NEW_TOKENS, ROOT, Timer, append_jsonl,  # noqa: E402
                          load_prompts, model_revision, now_iso, read_jsonl, rel)

FAKE = os.environ.get("EDITAGENTLITE_FAKE_MODELS") == "1"
DEFAULT_MODEL = "Qwen3-VL-4B-Thinking"


def fill(template, values):
    for key, value in values.items():
        template = template.replace(f"[[{key}]]", str(value))
    return template


def extract_json(text, required_key):
    answer = text.split("</think>")[-1]
    for chunk in (answer, text):
        for match in reversed(list(re.finditer(r"\{[^{}]*\}", chunk))):
            try:
                value = json.loads(match.group())
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and required_key in value:
                return value
    return None


def build(job, prompts):
    source = Image.open(ROOT / job["source"]).convert("RGB")
    if job["stage"] == "check":
        edited = Image.open(ROOT / job["edited"]).convert("RGB")
        rule = prompts["repair_rule_removal"] if job["category"] == "removal" else fill(
            prompts["repair_rule_lighting"],
            {"direction_word": "brighter" if job["direction"] == "up" else "darker",
             "first_factor": job["first_factor"]})
        text = fill(prompts["check"], {"instruction": job["instruction"], "repair_rule": rule})
        content = [{"type": "text", "text": "ORIGINAL image:"}, {"type": "image", "image": source},
                   {"type": "text", "text": "EDITED image:"}, {"type": "image", "image": edited},
                   {"type": "text", "text": text}]
        return content, [source, edited], "label"
    a = Image.open(ROOT / job["candidates"]["A"]).convert("RGB")
    b = Image.open(ROOT / job["candidates"]["B"]).convert("RGB")
    text = fill(prompts["compare"], {"instruction": job["instruction"]})
    content = [{"type": "text", "text": "ORIGINAL image:"}, {"type": "image", "image": source},
               {"type": "text", "text": "Candidate A:"}, {"type": "image", "image": a},
               {"type": "text", "text": "Candidate B:"}, {"type": "image", "image": b},
               {"type": "text", "text": text}]
    return content, [source, a, b], "better"


def valid(decision, stage):
    if not isinstance(decision, dict):
        return False
    if stage == "check":
        return decision.get("label") in LABELS
    return str(decision.get("better", "")).strip().upper() in ("A", "B")


def fake_answer(job):
    if job["stage"] == "check":
        if job["category"] == "removal":
            return '{"label":"pass","observed_error":null,"repair_action":"none"}'
        return ('{"label":"incomplete_edit","observed_error":"fake","repair_action":"tool",'
                '"brightness_factor":%s}' % (1.5 if job["direction"] == "up" else 0.7))
    return '{"better":"A","reason":"fake"}'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--calls", required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL, help="directory name under models/")
    parser.add_argument("--prompt-version", help="default: final/prompts/ACTIVE")
    args = parser.parse_args()
    jobs = read_jsonl(args.jobs)
    version, prompts = load_prompts(args.prompt_version)
    model_name = args.model
    model_dir = ROOT / "models" / model_name
    revision = "FAKE" if FAKE else model_revision(model_dir)
    process = {"stage": "process", "tool_or_model": model_name, "model_revision": revision,
               "prompt_version": version, "fake": FAKE, "jobs": len(jobs), "load_started_at": now_iso()}
    start = time.monotonic()
    torch = model = processor = None
    if not FAKE:
        import torch
        from transformers import AutoProcessor, Qwen3VLForConditionalGeneration
        model = Qwen3VLForConditionalGeneration.from_pretrained(
            model_dir, torch_dtype=torch.bfloat16, device_map="auto").eval()
        processor = AutoProcessor.from_pretrained(model_dir)
        process["parameters"] = sum(p.numel() for p in model.parameters())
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
        row = {key: job.get(key) for key in ("job_id", "task_id", "stage", "role", "attempt")}
        row.update({"tool_or_model": model_name, "model_revision": revision,
                    "prompt_version": version, "fake": FAKE, "seed": None, "load_seconds": 0.0,
                    "input_image": rel(job["source"]),
                    "output_image": rel(job["edited"]) if job["stage"] == "check" else None,
                    "candidates": job.get("candidates"), "stages": job.get("stages")})
        record = dict(row)
        record["tries"] = []
        content = None
        try:
            content, images, key = build(job, prompts)
            if not FAKE:
                messages = [{"role": "user", "content": content}]
                text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                inputs = processor(text=[text], images=images, return_tensors="pt").to(model.device)
                torch.cuda.reset_peak_memory_stats()
            decision = None
            with Timer() as timer:
                for budget in (QWEN_MAX_NEW_TOKENS, 2 * QWEN_MAX_NEW_TOKENS):
                    with Timer() as one:
                        if FAKE:
                            raw = fake_answer(job)
                        else:
                            with torch.inference_mode():
                                generated = model.generate(**inputs, max_new_tokens=budget, do_sample=False)
                            raw = processor.batch_decode(generated[:, inputs.input_ids.shape[1]:],
                                                         skip_special_tokens=True)[0]
                    decision = extract_json(raw, key)
                    ok = valid(decision, job["stage"])
                    record["tries"].append({"max_new_tokens": budget, "raw_answer": raw,
                                            "decision": decision, "valid": ok, **one.fields()})
                    if ok:
                        break
            row.update(timer.fields())
            row["qwen_tries"] = len(record["tries"])
            row["status"] = "ok" if valid(decision, job["stage"]) else "parse_failed"
            row["decision"] = decision if row["status"] == "ok" else None
            row["error"] = None if row["status"] == "ok" else "No valid JSON after one retry"
            if row["status"] == "ok" and job["stage"] == "compare":
                letter = decision["better"].strip().upper()
                row["selected_slot"] = letter
                row["selected_stage"] = job["stages"][letter]
            row["peak_gpu_bytes"] = None if FAKE else torch.cuda.max_memory_allocated()
        except Exception as exc:
            row.update({"status": "execution_failed", "decision": None,
                        "error": f"{type(exc).__name__}: {exc}\n{traceback.format_exc()[-1500:]}"})
            row.setdefault("started_at", now_iso())
            row.setdefault("ended_at", now_iso())
            row.setdefault("elapsed_seconds", None)
        record.update(row)
        record["prompt_text"] = content[-1]["text"] if content else None
        output.write_text(json.dumps(record, indent=2) + "\n")
        append_jsonl(args.calls, row)
        print(json.dumps({k: row.get(k) for k in ("job_id", "status", "elapsed_seconds")}), flush=True)


if __name__ == "__main__":
    main()
