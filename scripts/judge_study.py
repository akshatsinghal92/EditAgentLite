#!/usr/bin/env python3
"""Stage E, experiment E1: judge-size study on the 71 human-rated Stage C candidates.

Every judge checks every candidate (source vs candidate). Generative judges use the frozen
v2 check prompt unchanged; feature judges compute image statistics and decide with
thresholds chosen by leave-one-task-out cross-validation (only CV decisions are reported).

  python3 scripts/judge_study.py run --judge J1-pixel          # one judge (resumable)
  python3 scripts/judge_study.py run --all                     # every judge, smallest first
  python3 scripts/judge_study.py download                      # fetch the extra checkpoints
  python3 scripts/judge_study.py summarize                     # tables + figure

Outputs: outputs/stage_e/judge_study/<judge>/<case>.json (one record per call),
outputs/stage_e_artifacts/judge_study_calls.jsonl, judge_study.csv, judge_study.md,
judge_study.json, fig_judge_accuracy_vs_cost.png. Everything runs on the GPU host.
"""

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import ROOT, TOOL_FACTORS, Timer, append_jsonl, now_iso, read_jsonl, rel  # noqa: E402
from stage_e_common import (ART, OUT, balanced_accuracy, dump, labelled_candidates,  # noqa: E402
                            removal_object, write_csv)

FAKE = os.environ.get("EDITAGENTLITE_FAKE_MODELS") == "1"
STUDY = OUT / ("judge_study_fake" if FAKE else "judge_study")
CALLS = ART / ("judge_study_fake_calls.jsonl" if FAKE else "judge_study_calls.jsonl")
PY = sys.executable

# name -> (kind, model, approximate params for the table if not measured)
JUDGES = {
    "J0a-always-pass": ("constant", None, 0),
    "J0b-always-flag": ("constant", None, 0),
    "J1-pixel": ("feature", None, 0),
    "J1b-lpips-alex": ("feature", "lpips", None),
    "J1b-dinov2-small": ("feature", "facebook/dinov2-small", None),
    "J1b-clip-b32": ("feature", "openai/clip-vit-base-patch32", None),
    "J1b-siglip-base": ("feature", "google/siglip-base-patch16-224", None),
    "J1c-smolvlm-256m": ("small_vlm", "SmolVLM-256M-Instruct", None),
    "J1c-smolvlm-500m": ("small_vlm", "SmolVLM-500M-Instruct", None),
    "J2-qwen3vl-2b-instruct": ("qwen", "Qwen3-VL-2B-Instruct", None),
    "J3-qwen3vl-2b-thinking": ("qwen", "Qwen3-VL-2B-Thinking", None),
    "J4-qwen3vl-4b-instruct": ("qwen", "Qwen3-VL-4B-Instruct", None),
    "J5-qwen3vl-4b-thinking": ("qwen", "Qwen3-VL-4B-Thinking", None),
    "J6-qwen3vl-8b-instruct": ("qwen", "Qwen3-VL-8B-Instruct", None),
    "J7-qwen3vl-8b-thinking": ("qwen", "Qwen3-VL-8B-Thinking", None),
}
SMALL_TIER = [name for name, (kind, _, _) in JUDGES.items() if kind in ("constant", "feature", "small_vlm")]
DOWNLOADS = {f"Qwen3-VL-{s}-{v}": f"Qwen/Qwen3-VL-{s}-{v}" for s in ("2B", "4B", "8B") for v in ("Instruct", "Thinking")}
DOWNLOADS.update({"SmolVLM-256M-Instruct": "HuggingFaceTB/SmolVLM-256M-Instruct",
                  "SmolVLM-500M-Instruct": "HuggingFaceTB/SmolVLM-500M-Instruct",
                  "Florence-2-base": "florence-community/Florence-2-base"})


def candidate_factor(case):
    """Brightness factor that produced a lighting candidate (for the check prompt's slot)."""
    if case["stage"] in ("first", "second"):
        return TOOL_FACTORS[case["direction"]][case["stage"]]
    decisions = json.loads((ROOT / "outputs/final_artifacts/repair_decisions_v2.json").read_text())
    return decisions[case["task_id"]]["spec"]["brightness_factor"]


# ---------------------------------------------------------------- feature judges (GPU)

class Features:
    def __init__(self, judge):
        import torch
        self.torch = torch
        self.judge = judge
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = self.processor = None
        self.parameters = 0
        _, name, _ = JUDGES[judge]
        if FAKE or name is None:
            return
        if name == "lpips":
            import lpips
            self.model = lpips.LPIPS(net="alex", verbose=False).to(self.device).eval()
        else:
            from transformers import AutoModel, AutoProcessor
            self.model = AutoModel.from_pretrained(name).to(self.device).eval()
            self.processor = AutoProcessor.from_pretrained(name)
        self.parameters = sum(p.numel() for p in self.model.parameters())

    def tensor(self, path, size=None):
        import numpy as np
        from PIL import Image
        image = Image.open(path).convert("RGB")
        if size and image.size != size:
            image = image.resize(size, Image.LANCZOS)
        array = np.asarray(image, dtype="float32") / 255.0
        return self.torch.from_numpy(array).permute(2, 0, 1).unsqueeze(0).to(self.device), image

    def ssim(self, a, b):
        torch = self.torch
        weights = torch.tensor([0.299, 0.587, 0.114], device=a.device).view(1, 3, 1, 1)
        x, y = (a * weights).sum(1, keepdim=True), (b * weights).sum(1, keepdim=True)
        coords = torch.arange(11, device=a.device, dtype=torch.float32) - 5
        g = torch.exp(-(coords ** 2) / (2 * 1.5 ** 2))
        window = (g[:, None] * g[None, :]) / g.sum() ** 2
        window = window.view(1, 1, 11, 11)
        conv = lambda t: torch.nn.functional.conv2d(t, window, padding=5)  # noqa: E731
        mx, my = conv(x), conv(y)
        vx, vy, cxy = conv(x * x) - mx ** 2, conv(y * y) - my ** 2, conv(x * y) - mx * my
        c1, c2 = 0.01 ** 2, 0.03 ** 2
        value = ((2 * mx * my + c1) * (2 * cxy + c2)) / ((mx ** 2 + my ** 2 + c1) * (vx + vy + c2))
        return float(value.mean())

    def pixel_stats(self, a, b):
        luma = lambda t: (0.299 * t[:, 0] + 0.587 * t[:, 1] + 0.114 * t[:, 2])  # noqa: E731
        la, lb = float(luma(a).mean()), float(luma(b).mean())
        high = lambda t: float((t.max(1).values >= 250 / 255).float().mean())  # noqa: E731
        low = lambda t: float((t.max(1).values <= 5 / 255).float().mean())  # noqa: E731
        return {"lum_ratio": lb / max(la, 1e-6), "clip_high_delta": high(b) - high(a),
                "crush_low_delta": low(b) - low(a)}

    def embed(self, images, text=None):
        torch = self.torch
        with torch.inference_mode():
            inputs = self.processor(images=images, return_tensors="pt").to(self.device)
            out = self.model.get_image_features(**inputs)
            image_emb = out if torch.is_tensor(out) else out.pooler_output
            image_emb = torch.nn.functional.normalize(image_emb, dim=-1)
            text_emb = None
            if text:
                kwargs = {"padding": "max_length"} if "siglip" in self.judge else {"padding": True}
                tokens = self.processor(text=[text], return_tensors="pt", **kwargs).to(self.device)
                out = self.model.get_text_features(**tokens)
                text_emb = torch.nn.functional.normalize(out if torch.is_tensor(out) else out.pooler_output, dim=-1)
        return image_emb, text_emb

    def __call__(self, case):
        if FAKE:
            return {"lum_ratio": 1.2, "clip_high_delta": 0.01, "crush_low_delta": 0.0, "sim": 0.5, "text_drop": 0.0}
        torch = self.torch
        a, image_a = self.tensor(case["source"])
        b, image_b = self.tensor(case["candidate"], image_a.size)
        features = self.pixel_stats(a, b)
        if case["category"] != "removal":
            return features
        if self.judge == "J1-pixel":
            features["sim"] = self.ssim(a, b)
        elif self.judge == "J1b-lpips-alex":
            scale = 512 / max(a.shape[-2:])
            if scale < 1:
                a = torch.nn.functional.interpolate(a, scale_factor=scale, mode="bilinear", antialias=True)
                b = torch.nn.functional.interpolate(b, scale_factor=scale, mode="bilinear", antialias=True)
            with torch.inference_mode():
                features["sim"] = -float(self.model(a * 2 - 1, b * 2 - 1).mean())
        elif self.judge == "J1b-dinov2-small":
            with torch.inference_mode():
                inputs = self.processor(images=[image_a, image_b], return_tensors="pt").to(self.device)
                tokens = self.model(**inputs).last_hidden_state[:, 1:]
                features["sim"] = float(torch.nn.functional.cosine_similarity(tokens[0], tokens[1], dim=-1).mean())
        else:  # CLIP / SigLIP: image-image similarity + drop in the named object's text score
            phrase = f"a photo of a {removal_object(case['instruction'])}"
            image_emb, text_emb = self.embed([image_a, image_b], phrase)
            features["sim"] = float(image_emb[0] @ image_emb[1])
            features["text_drop"] = float(image_emb[1] @ text_emb[0] - image_emb[0] @ text_emb[0])
        return features


def run_feature(judge, cases):
    out_dir = STUDY / judge
    out_dir.mkdir(parents=True, exist_ok=True)
    pending = [c for c in cases if not (out_dir / f"{c['case_id']}.json").exists()]
    if not pending:
        return
    start = time.monotonic()
    started = now_iso()
    features = Features(judge)
    append_jsonl(CALLS, {"stage": "process", "judge": judge, "tool_or_model": JUDGES[judge][1], "fake": FAKE,
                         "parameters": features.parameters, "load_started_at": started,
                         "load_seconds": round(time.monotonic() - start, 3), "load_ended_at": now_iso()})
    torch = features.torch
    for case in pending:
        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()
        with Timer() as timer:
            values = features(case)
        row = {"judge": judge, "case_id": case["case_id"], "task_id": case["task_id"], "stage": "check",
               "role": case["stage"], "status": "ok", "features": values, "fake": FAKE,
               "device": features.device, **timer.fields(),
               "peak_gpu_bytes": torch.cuda.max_memory_allocated() if torch.cuda.is_available() else None}
        (out_dir / f"{case['case_id']}.json").write_text(json.dumps(row, indent=2) + "\n")
        append_jsonl(CALLS, row)
    print(f"{judge}: {len(pending)} candidates", flush=True)


def run_generative(judge, cases):
    kind, model, _ = JUDGES[judge]
    out_dir = STUDY / judge
    jobs = []
    for case in cases:
        jobs.append({"job_id": f"{judge}:{case['case_id']}", "case_id": case["case_id"], "task_id": case["task_id"],
                     "stage": "check", "role": case["stage"], "category": case["category"],
                     "direction": case["direction"], "instruction": case["instruction"],
                     "first_factor": candidate_factor(case) if case["category"] == "lighting" else None,
                     "source": case["source"], "edited": case["candidate"],
                     "output": rel(out_dir / f"{case['case_id']}.json"), "attempt": 1})
    jobs_path = STUDY / f"{judge}_jobs.jsonl"
    jobs_path.parent.mkdir(parents=True, exist_ok=True)
    jobs_path.write_text("".join(json.dumps(j) + "\n" for j in jobs))
    script = "final_qwen_worker.py" if kind == "qwen" else "small_vlm_worker.py"
    command = [PY, str(ROOT / "scripts" / script), "--model", model, "--jobs", str(jobs_path),
               "--calls", str(CALLS), "--prompt-version", "v2"]
    print("running", " ".join(command[1:]), flush=True)
    subprocess.run(command, check=True)


def run(judge):
    cases = labelled_candidates()
    kind = JUDGES[judge][0]
    if kind == "constant":
        return
    if kind == "feature":
        run_feature(judge, cases)
    else:
        if FAKE and kind == "qwen" and judge != "J5-qwen3vl-4b-thinking":
            return
        run_generative(judge, cases)


# ---------------------------------------------------------------- decisions and metrics

def fit_lighting(train):
    """pass iff signed log brightness change >= t1 and signed clipping increase <= t2."""
    s_values = sorted({x["s"] for x in train}) + [math.inf]
    e_values = sorted({x["e"] for x in train}) + [math.inf]
    best = None
    for t1 in [-math.inf] + s_values:
        for t2 in e_values:
            pred = [int(x["s"] >= t1 and x["e"] <= t2) for x in train]
            score = balanced_accuracy(pred, [x["y"] for x in train])
            if best is None or score > best[0] + 1e-12:
                best = (score, t1, t2)
    return best[1], best[2]


def fit_removal(train, use_drop):
    """pass iff similarity >= t (and, for CLIP/SigLIP, text-score drop <= t_drop)."""
    sims = [math.inf] + sorted({x["sim"] for x in train})
    drops = sorted({x["drop"] for x in train}) + [math.inf] if use_drop else [math.inf]
    best = None
    for t in sims:
        for d in drops:
            pred = [int(x["sim"] >= t and x["drop"] <= d) for x in train]
            score = balanced_accuracy(pred, [x["y"] for x in train])
            if best is None or score > best[0] + 1e-12:
                best = (score, t, d)
    return best[1], best[2]


def feature_decisions(judge, cases, records):
    """Leave-one-task-out decisions: thresholds fit on the other tasks of the same category."""
    rows = []
    for case in cases:
        f = records[case["case_id"]]["features"]
        sign = 1 if case["direction"] == "up" else -1
        rows.append({"case": case, "y": case["human_pass"],
                     "s": sign * math.log(max(f["lum_ratio"], 1e-6)),
                     "e": f["clip_high_delta"] if sign > 0 else f["crush_low_delta"],
                     "sim": f.get("sim", 0.0), "drop": f.get("text_drop", 0.0)})
    decisions = {}
    use_drop = judge in ("J1b-clip-b32", "J1b-siglip-base")
    for row in rows:
        case = row["case"]
        train = [r for r in rows if r["case"]["category"] == case["category"]
                 and r["case"]["task_id"] != case["task_id"]]
        if case["category"] == "lighting":
            t1, t2 = fit_lighting(train)
            ok_strength, ok_clip = row["s"] >= t1, row["e"] <= t2
            label = "pass" if ok_strength and ok_clip else ("incomplete_edit" if not ok_strength else "wrong_strength")
        else:
            t, d = fit_removal(train, use_drop)
            ok_sim, ok_drop = row["sim"] >= t, row["drop"] <= d
            label = "pass" if ok_sim and ok_drop else ("unwanted_change" if not ok_sim else "incomplete_edit")
        decisions[case["case_id"]] = label
    return decisions


def summarize():
    cases = labelled_candidates()
    calls = read_jsonl(CALLS)
    process = {}
    for row in calls:
        if row.get("stage") == "process":
            key = row.get("judge") or next((j for j, v in JUDGES.items() if v[1] == row.get("tool_or_model")), None)
            process[key] = row
    table, per_candidate = [], []
    for judge, (kind, model, _) in JUDGES.items():
        out_dir = STUDY / judge
        if kind == "constant":
            labels = {c["case_id"]: ("pass" if judge.startswith("J0a") else "uncertain") for c in cases}
            records = {}
        else:
            records = {}
            for case in cases:
                path = out_dir / f"{case['case_id']}.json"
                if path.exists():
                    records[case["case_id"]] = json.loads(path.read_text())
            if len(records) < len(cases):
                print(f"{judge}: {len(records)}/{len(cases)} records, skipped")
                continue
            if kind == "feature":
                labels = feature_decisions(judge, cases, records)
            else:
                labels = {cid: (r.get("decision") or {}).get("label") or r["status"] for cid, r in records.items()}
        stats = {"judge": judge, "kind": kind, "model": model or ""}
        preds = {cid: int(label in ("pass", "parse_failed")) for cid, label in labels.items()}
        for subset_name, subset in (("all", cases), ("first", [c for c in cases if c["stage"] == "first"])):
            pred = [preds[c["case_id"]] for c in subset]
            truth = [c["human_pass"] for c in subset]
            stats[f"bal_acc_{subset_name}"] = round(balanced_accuracy(pred, truth), 3)
            for key, cond in (("TA", (1, 1)), ("FA", (1, 0)), ("TR", (0, 0)), ("FR", (0, 1))):
                stats[f"{key}_{subset_name}"] = sum(1 for p, t in zip(pred, truth) if (p, t) == cond)
        light = [c for c in cases if c["category"] == "lighting"]
        stats["bal_acc_lighting"] = round(balanced_accuracy([preds[c["case_id"]] for c in light],
                                                            [c["human_pass"] for c in light]), 3)
        removal = [c for c in cases if c["category"] == "removal"]
        stats["removal_false_accepts"] = f"{sum(preds[c['case_id']] for c in removal)}/{len(removal)}"
        stats["parse_failed"] = sum(1 for l in labels.values() if l == "parse_failed")
        stats["execution_failed"] = sum(1 for l in labels.values() if l == "execution_failed")
        seconds = [r["elapsed_seconds"] for r in records.values() if r.get("elapsed_seconds") is not None]
        stats["mean_seconds"] = round(sum(seconds) / len(seconds), 3) if seconds else 0.0
        stats["max_seconds"] = round(max(seconds), 3) if seconds else 0.0
        peaks = [r.get("peak_gpu_bytes") or 0 for r in records.values()]
        stats["peak_gpu_gb"] = round(max(peaks) / 1e9, 2) if peaks else 0.0
        proc = process.get(judge, {})
        stats["parameters"] = proc.get("parameters", 0 if kind in ("constant",) or judge == "J1-pixel" else "")
        stats["load_seconds"] = proc.get("load_seconds", "")
        table.append(stats)
        for case in cases:
            per_candidate.append({"judge": judge, "case_id": case["case_id"], "task_id": case["task_id"],
                                  "category": case["category"], "stage": case["stage"],
                                  "human_pass": case["human_pass"], "label": labels[case["case_id"]],
                                  "judge_pass": preds[case["case_id"]],
                                  "seconds": (records.get(case["case_id"]) or {}).get("elapsed_seconds", 0.0)})
    if not table:
        raise SystemExit("no complete judges yet")
    tag = "_fake" if FAKE else ""
    write_csv(ART / f"judge_study{tag}.csv", per_candidate)
    eligible = [t for t in table if t["judge"] in SMALL_TIER and t["parse_failed"] <= 0.1 * len(cases)]
    choice = max(eligible, key=lambda t: (t["bal_acc_first"], -(t["parameters"] or 0), -t["mean_seconds"]))
    dump(ART / f"judge_study{tag}.json", {"judges": table, "j_star": choice["judge"],
                                          "rule": "small tier (<=0.5B or model-free), <=10% parse failures, "
                                                  "highest balanced accuracy on first edits; tie -> smaller"})
    def params(value):
        if value in ("", None):
            return "?"
        return "0" if value == 0 else (f"{value / 1e9:.2f}B" if value >= 1e9 else f"{value / 1e6:.1f}M")
    lines = ["# E1: judge-size study (71 human-rated Stage C candidates)", "",
             "Human label: consensus full success (13 pass, all lighting; 58 fail). Judge \"pass\" includes "
             "`parse_failed`, as in the pipeline. Feature judges: leave-one-task-out thresholds. "
             "Removal has no human passes, so a judge that flags every removal scores perfectly there.", "",
             "| Judge | Params | Bal. acc. (first, n=30) | Bal. acc. (all 71) | Bal. acc. (lighting) | "
             "Removal false accepts | TA/FA/TR/FR (all) | Parse failed | Mean s/call | Max s | Peak GPU GB |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for t in table:
        lines.append(f"| {t['judge']} | {params(t['parameters'])} | {t['bal_acc_first']:.3f} | {t['bal_acc_all']:.3f} | "
                     f"{t['bal_acc_lighting']:.3f} | {t['removal_false_accepts']} | {t['TA_all']}/{t['FA_all']}/"
                     f"{t['TR_all']}/{t['FR_all']} | {t['parse_failed']} | {t['mean_seconds']:.3f} | "
                     f"{t['max_seconds']:.1f} | {t['peak_gpu_gb']:.2f} |")
    lines += ["", f"**J\\* (small tier, rule fixed in the plan): `{choice['judge']}`**"]
    (ART / f"judge_study{tag}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    figure(table, ART / f"fig_judge_accuracy_vs_cost{tag}.png")


def figure(table, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=200)
    for t in table:
        x = max(t["mean_seconds"], 1e-3)
        p = t["parameters"] if isinstance(t["parameters"], (int, float)) else 0
        size = 20 + 120 * math.log10(1 + p / 1e6) if p else 20
        color = "#2a6f97" if t["judge"] in SMALL_TIER else "#9c6644"
        ax.scatter([x], [t["bal_acc_all"]], s=size, color=color, edgecolor="white", linewidth=1.5, zorder=3)
        ax.annotate(t["judge"].split("-", 1)[0], (x, t["bal_acc_all"]), xytext=(5, 4),
                    textcoords="offset points", fontsize=7, color="#333333")
    ax.set_xscale("log")
    ax.set_xlabel("Mean seconds per check on one L4 (log scale)")
    ax.set_ylabel("Balanced accuracy vs humans (71 candidates)")
    ax.set_ylim(0.3, 1.0)
    ax.axhline(0.5, color="#bbbbbb", linewidth=1, zorder=1)
    ax.grid(axis="y", color="#eeeeee", zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.set_title("Judge accuracy vs cost (blue: ≤0.5B or model-free; brown: Qwen3-VL 2B–8B)", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(path)
    print(f"wrote {path}")


def download():
    from huggingface_hub import snapshot_download
    for name, repo in DOWNLOADS.items():
        target = ROOT / "models" / name
        if (target / "config.json").exists():
            continue
        print(f"downloading {repo}", flush=True)
        snapshot_download(repo_id=repo, local_dir=target, max_workers=8)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["run", "summarize", "download"])
    parser.add_argument("--judge", choices=sorted(JUDGES))
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    if args.action == "download":
        download()
    elif args.action == "summarize":
        summarize()
    elif args.all:
        for judge in JUDGES:
            try:
                run(judge)
            except Exception as exc:  # keep going; the summary skips incomplete judges
                print(f"{judge} failed: {type(exc).__name__}: {exc}", flush=True)
    elif args.judge:
        run(args.judge)
    else:
        parser.error("run needs --judge or --all")


if __name__ == "__main__":
    main()
