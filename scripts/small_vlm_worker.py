#!/usr/bin/env python3
"""Stage E worker for million-parameter models.

  check / compare jobs  SmolVLM-256M/500M-Instruct with the frozen prompts, same job and
                        record format as final_qwen_worker.py (greedy; one retry at 2x tokens)
  ground jobs           Florence-2-base phrase grounding: {"job_id","source","phrase","output"}
                        -> {"box": [x0, y0, x1, y1] in source pixels, or null}

  python3 scripts/small_vlm_worker.py --model SmolVLM-256M-Instruct --jobs J.jsonl --calls C.jsonl
  python3 scripts/small_vlm_worker.py --model Florence-2-base --jobs G.jsonl --calls C.jsonl
"""

import argparse
import json
import os
import sys
import time
import traceback
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import ROOT, Timer, append_jsonl, load_prompts, model_revision, now_iso, read_jsonl, rel  # noqa: E402
from final_qwen_worker import build, extract_json, fake_answer, valid  # noqa: E402

FAKE = os.environ.get("EDITAGENTLITE_FAKE_MODELS") == "1"
SMOL_MAX_NEW_TOKENS = 256  # answers are one short JSON object; no thinking trace
HF_IDS = {"SmolVLM-256M-Instruct": "HuggingFaceTB/SmolVLM-256M-Instruct",
          "SmolVLM-500M-Instruct": "HuggingFaceTB/SmolVLM-500M-Instruct",
          "Florence-2-base": "florence-community/Florence-2-base"}


def load(name):
    import torch
    from transformers import AutoModelForImageTextToText, AutoProcessor
    model_dir = ROOT / "models" / name
    source = model_dir if model_dir.exists() else HF_IDS[name]
    if name.startswith("Florence"):
        from transformers import Florence2ForConditionalGeneration
        model = Florence2ForConditionalGeneration.from_pretrained(source, dtype=torch.bfloat16).to("cuda").eval()
    else:
        model = AutoModelForImageTextToText.from_pretrained(source, dtype=torch.bfloat16).to("cuda").eval()
    processor = AutoProcessor.from_pretrained(source)
    return torch, model, processor, model_revision(model_dir) if model_dir.exists() else HF_IDS[name]


def smol_generate(torch, model, processor, content, images, budget):
    chat = [{"role": "user", "content": [{"type": "image"} if part["type"] == "image" else part
                                         for part in content]}]
    prompt = processor.apply_chat_template(chat, add_generation_prompt=True)
    inputs = processor(text=prompt, images=images, return_tensors="pt").to(model.device, torch.bfloat16)
    with torch.inference_mode():
        generated = model.generate(**inputs, max_new_tokens=budget, do_sample=False)
    return processor.batch_decode(generated[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)[0]


def ground(torch, model, processor, job):
    image = Image.open(ROOT / job["source"]).convert("RGB")
    task = "<CAPTION_TO_PHRASE_GROUNDING>"
    inputs = processor(text=task + job["phrase"], images=image, return_tensors="pt").to(model.device, torch.bfloat16)
    with torch.inference_mode():
        generated = model.generate(input_ids=inputs["input_ids"], pixel_values=inputs["pixel_values"],
                                   max_new_tokens=256, num_beams=3, do_sample=False)
    text = processor.batch_decode(generated, skip_special_tokens=False)[0]
    parsed = processor.post_process_generation(text, task=task, image_size=(image.width, image.height))
    boxes = (parsed.get(task) or {}).get("bboxes") or []
    if not boxes:
        return None, text
    # Union of all boxes for the phrase (plural objects such as "pins and badges").
    x0 = min(b[0] for b in boxes); y0 = min(b[1] for b in boxes)
    x1 = max(b[2] for b in boxes); y1 = max(b[3] for b in boxes)
    return [round(float(v), 1) for v in (x0, y0, x1, y1)], text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True, choices=sorted(HF_IDS))
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--calls", required=True)
    parser.add_argument("--prompt-version", default="v2")
    args = parser.parse_args()
    jobs = read_jsonl(args.jobs)
    version, prompts = load_prompts(args.prompt_version)
    process = {"stage": "process", "tool_or_model": args.model, "prompt_version": version, "fake": FAKE,
               "jobs": len(jobs), "load_started_at": now_iso()}
    start = time.monotonic()
    torch = model = processor = None
    revision = "FAKE"
    if not FAKE:
        torch, model, processor, revision = load(args.model)
        process["parameters"] = sum(p.numel() for p in model.parameters())
    process.update({"model_revision": revision, "load_seconds": round(time.monotonic() - start, 3),
                    "load_ended_at": now_iso()})
    append_jsonl(args.calls, process)
    print(json.dumps(process), flush=True)

    for job in jobs:
        output = ROOT / job["output"]
        if output.exists():
            continue
        output.parent.mkdir(parents=True, exist_ok=True)
        row = {key: job.get(key) for key in ("job_id", "task_id", "stage", "role", "attempt", "case_id")}
        row.update({"tool_or_model": args.model, "model_revision": revision, "prompt_version": version,
                    "fake": FAKE, "input_image": rel(job["source"])})
        record = dict(row)
        record["tries"] = []
        try:
            if not FAKE:
                torch.cuda.reset_peak_memory_stats()
            if job["stage"] == "ground":
                with Timer() as timer:
                    if FAKE:
                        image = Image.open(ROOT / job["source"])
                        box, raw = [image.width * 0.3, image.height * 0.3, image.width * 0.6, image.height * 0.6], "fake"
                    else:
                        box, raw = ground(torch, model, processor, job)
                record["tries"].append({"raw_answer": raw})
                row.update(timer.fields())
                row.update({"phrase": job["phrase"], "box": box, "status": "ok" if box else "no_box",
                            "error": None if box else "no box for phrase"})
            else:
                content, images, key = build(job, prompts)
                decision = None
                with Timer() as timer:
                    for budget in (SMOL_MAX_NEW_TOKENS, 2 * SMOL_MAX_NEW_TOKENS):
                        with Timer() as one:
                            raw = fake_answer(job) if FAKE else smol_generate(torch, model, processor, content,
                                                                              images, budget)
                        decision = extract_json(raw, key)
                        ok = valid(decision, job["stage"])
                        record["tries"].append({"max_new_tokens": budget, "raw_answer": raw, "decision": decision,
                                                "valid": ok, **one.fields()})
                        if ok:
                            break
                row.update(timer.fields())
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
        output.write_text(json.dumps(record, indent=2) + "\n")
        append_jsonl(args.calls, row)
        print(json.dumps({k: row.get(k) for k in ("job_id", "status", "elapsed_seconds")}), flush=True)


if __name__ == "__main__":
    main()
