#!/usr/bin/env python3
"""Stage E orchestrator for E2 (dev tools, gate G2, freeze) and E3 (fresh held-out run).

E2, on the old 40 tasks (Stage E's development set):
  dev-ground     Florence-2-base boxes for the 20 removal sources
  dev-repairs    BAGEL crop edits (2 margins) + pasted variants (2 feathers); gamma variants
  dev-cards      cards_dev.csv (first edits + every variant), then:
                 gemini_rater.py --cards outputs/stage_e_artifacts/cards_dev.csv --tag dev
  dev-gate       gate G2, chosen settings, J* thresholds -> final/stage_e/config.json

E3, on fresh tasks (seed 2027):
  draw           sampled candidates -> final/stage_e/screening_worksheet.csv (+ source downloads)
  screen         source-only screen by the Gemini rater model -> screening_decisions.csv, manifest.csv
  test --stage edits|ground|repair|judge|assemble|cards|analyze|spotcheck|all

Everything follows final/stage_e/STAGE_E_PLAN.md; frozen settings come only from config.json.
"""

import argparse
import csv
import json
import math
import os
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import (FIRST_SEED, ROOT, SECOND_SEED, TOOL_FACTORS, Timer, append_jsonl,  # noqa: E402
                          load_manifest, now_iso, read_jsonl, rel, source_path)
from stage_e_common import (ART, FIELDS, OUT, STAGE_E, dump, labelled_candidates, removal_object,  # noqa: E402
                            sign_test, write_csv)
import stage_e_tools as tools  # noqa: E402

FAKE = os.environ.get("EDITAGENTLITE_FAKE_MODELS") == "1"
PY = sys.executable
BAGEL_PY = os.environ.get("EDITAGENTLITE_BAGEL_PY", str(ROOT / ".venv-bagel/bin/python"))
TAG = "_fake" if FAKE else ""
CONFIG = STAGE_E / f"config{TAG}.json"
DEV = OUT / ("dev_fake" if FAKE else "dev")
TEST_NAME = "stage_e_test_fake" if FAKE else "stage_e_test"
MARGINS = {"m50": 0.5, "m100": 1.0}
FEATHERS = {"f05": 0.05, "f15": 0.15}
GAMMAS = {"up": (1.15, 1.30), "down": (0.87, 0.77)}
PER_CATEGORY = 30
TEST_SEED = 2027
CALLS = ART / ("stage_e_fake_calls.jsonl" if FAKE else "stage_e_calls.jsonl")


def config():
    return json.loads(CONFIG.read_text())


def run_bagel(jobs, tag):
    jobs = [j for j in jobs if not (ROOT / j["output"]).exists()]
    if not jobs:
        return
    path = ART / "jobs" / f"bagel_{tag}_{now_iso().replace(':', '')}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(j) + "\n" for j in jobs))
    python = BAGEL_PY if Path(BAGEL_PY).exists() else PY
    subprocess.run([python, str(ROOT / "scripts/final_bagel_worker.py"), "--jobs", str(path),
                    "--calls", str(CALLS)], cwd=ROOT, check=False)


def run_small(model, jobs, tag):
    jobs = [j for j in jobs if not (ROOT / j["output"]).exists()]
    if not jobs:
        return
    path = ART / "jobs" / f"{model}_{tag}_{now_iso().replace(':', '')}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(j) + "\n" for j in jobs))
    subprocess.run([PY, str(ROOT / "scripts/small_vlm_worker.py"), "--model", model, "--jobs", str(path),
                    "--calls", str(CALLS)], cwd=ROOT, check=True)


def ground_jobs(tasks, folder):
    return [{"job_id": f"{t['task_id']}:ground", "task_id": t["task_id"], "stage": "ground", "role": "ground",
             "attempt": 1, "source": rel(source_path(t)), "phrase": removal_object(t["instruction"]),
             "output": rel(folder(t) / "ground.json")} for t in tasks if t["category"] == "removal"]


def box_for(folder, task):
    path = folder(task) / "ground.json"
    if not path.exists():
        return None, "not grounded"
    record = json.loads(path.read_text())
    source = Image.open(source_path(task))
    ok, reason = tools.box_ok(record.get("box"), source.size)
    return (record["box"], None) if ok else (None, reason or record.get("error"))


def crop_jobs(tasks, folder, margins):
    jobs = []
    for task in tasks:
        if task["category"] != "removal":
            continue
        box, _ = box_for(folder, task)
        if box is None:
            continue
        source = Image.open(source_path(task)).convert("RGB")
        for key in margins:
            crop = tools.crop_for_edit(source, box, MARGINS[key])
            target = folder(task) / f"crop_{key}"
            target.mkdir(parents=True, exist_ok=True)
            source_crop = target / "source_crop.png"
            if not source_crop.exists():
                source.crop(tuple(crop)).save(source_crop)
                (target / "crop.json").write_text(json.dumps({"crop": crop, "box": box, "margin": MARGINS[key]}))
            jobs.append({"job_id": f"{task['task_id']}:e2:crop_{key}", "task_id": task["task_id"],
                         "stage": "repair", "role": f"crop_{key}", "instruction": task["instruction"],
                         "seed": SECOND_SEED, "source": rel(source_crop), "output": rel(target / "edited.png"),
                         "attempt": 1})
    return jobs


def paste_variant(task, folder, margin_key, feather_key, output):
    target = folder(task) / f"crop_{margin_key}"
    if output.exists() or not (target / "edited.png").exists():
        return output.exists()
    meta = json.loads((target / "crop.json").read_text())
    source = Image.open(source_path(task)).convert("RGB")
    with Timer() as timer:
        result = tools.paste(source, Image.open(target / "edited.png"), meta["crop"], meta["box"],
                             FEATHERS[feather_key])
        output.parent.mkdir(parents=True, exist_ok=True)
        result.save(output)
    append_jsonl(CALLS, {"job_id": f"{task['task_id']}:paste_{margin_key}_{feather_key}", "task_id": task["task_id"],
                         "stage": "repair", "tool_or_model": "crop-paste", "status": "ok",
                         "output_image": rel(output), **timer.fields()})
    return True


def gamma_variant(task, value, output):
    if output.exists():
        return
    with Timer() as timer:
        output.parent.mkdir(parents=True, exist_ok=True)
        tools.gamma(Image.open(source_path(task)), value).save(output)
    append_jsonl(CALLS, {"job_id": f"{task['task_id']}:gamma_{value}", "task_id": task["task_id"],
                         "stage": "repair", "tool_or_model": "gamma", "gamma": value, "status": "ok",
                         "output_image": rel(output), **timer.fields()})


# ------------------------------------------------------------------ E2 (dev)

def dev_folder(task):
    return DEV / task["task_id"]


def dev_tasks():
    return load_manifest()  # the old 40 tasks are Stage E's development set


def dev_variants(task):
    """(variant name, image path) for every E2 candidate of a dev task."""
    if task["category"] == "removal":
        return [(f"{m}_{f}", dev_folder(task) / f"repair_{m}_{f}" / "edited.png") for m in MARGINS for f in FEATHERS]
    return [(f"gamma_{g}", dev_folder(task) / f"gamma_{g}" / "edited.png") for g in GAMMAS[task["direction"]]]


def dev_ground():
    run_small("Florence-2-base", ground_jobs(dev_tasks(), dev_folder), "dev_ground")
    for task in dev_tasks():
        if task["category"] == "removal":
            box, reason = box_for(dev_folder, task)
            print(task["task_id"], removal_object(task["instruction"]), box or reason)


def dev_repairs():
    tasks = dev_tasks()
    run_bagel(crop_jobs(tasks, dev_folder, MARGINS), "dev_crops")
    for task in tasks:
        if task["category"] == "removal":
            for m in MARGINS:
                for f in FEATHERS:
                    paste_variant(task, dev_folder, m, f, dev_folder(task) / f"repair_{m}_{f}" / "edited.png")
        else:
            for g in GAMMAS[task["direction"]]:
                gamma_variant(task, g, dev_folder(task) / f"gamma_{g}" / "edited.png")


def dev_cards():
    rows = []
    for task in dev_tasks():
        first = ROOT / "outputs/final" / task["task_id"] / "first/edited.png"
        for name, path in [("first", first)] + dev_variants(task):
            if path.exists():
                rows.append({"task_id": task["task_id"], "category": task["category"], "stage": name,
                             "instruction": task["instruction"], "source": str(source_path(task)),
                             "candidate": str(path)})
    random.Random(TEST_SEED).shuffle(rows)
    for index, row in enumerate(rows, 1):
        row["case_id"] = f"D{index:03d}"
    write_csv(ART / f"cards_dev{TAG}.csv", rows, ["case_id", "task_id", "category", "stage", "instruction", "source",
                                             "candidate"])
    print(f"{len(rows)} dev cards -> {rel(ART / f'cards_dev{TAG}.csv')}")


_FEATURES = {}


def judge_rows(j_star, items):
    """Feature rows for (case-like dict with source/candidate/category/direction/instruction, label) items."""
    from judge_study import Features
    if j_star not in _FEATURES:
        _FEATURES[j_star] = Features(j_star)
    features = _FEATURES[j_star]
    rows = []
    for case, label in items:
        f = features(case)
        sign = 1 if case.get("direction") == "up" else -1
        rows.append({"case": case, "y": label, "s": sign * math.log(max(f["lum_ratio"], 1e-6)),
                     "e": f["clip_high_delta"] if sign > 0 else f["crush_low_delta"],
                     "sim": f.get("sim", 0.0), "drop": f.get("text_drop", 0.0)})
    return rows


def dev_gate():
    from judge_study import JUDGES, fit_lighting, fit_removal
    tasks = {t["task_id"]: t for t in dev_tasks()}
    with (ART / f"gemini_ratings_dev{TAG}.csv").open(newline="") as stream:
        rated = list(csv.DictReader(stream))
    with (ART / f"cards_dev{TAG}.csv").open(newline="") as stream:
        cards = {r["case_id"]: r for r in csv.DictReader(stream)}
    success = {}
    for row in rated:
        card = cards[row["case_id"]]
        success[(card["task_id"], card["stage"])] = int(row["full_success"] or 0)
    removal = [t for t in tasks.values() if t["category"] == "removal"]
    lighting = [t for t in tasks.values() if t["category"] == "lighting"]
    first_removal = sum(success.get((t["task_id"], "first"), 0) for t in removal)
    removal_counts = {f"{m}_{f}": sum(success.get((t["task_id"], f"{m}_{f}"), 0) for t in removal)
                      for m in MARGINS for f in FEATHERS}
    removal_choice = max(removal_counts, key=lambda k: (removal_counts[k], -list(removal_counts).index(k)))
    gamma_choice, light_counts = {}, {}
    for direction, values in GAMMAS.items():
        subset = [t for t in lighting if t["direction"] == direction]
        counts = {g: sum(success.get((t["task_id"], f"gamma_{g}"), 0) for t in subset) for g in values}
        light_counts[direction] = counts
        gamma_choice[direction] = max(counts, key=lambda g: (counts[g], -values.index(g)))
    first_light = sum(success.get((t["task_id"], "first"), 0) for t in lighting)
    chosen_light = sum(success.get((t["task_id"], f"gamma_{gamma_choice[t['direction']]}"), 0) for t in lighting)
    gate = {"removal_repair_successes": removal_counts[removal_choice], "removal_first_successes": first_removal,
            "lighting_repair_successes": chosen_light, "lighting_first_successes": first_light,
            "removal_rule": removal_counts[removal_choice] >= 6,
            "lighting_rule": chosen_light - first_light >= 3}
    gate["passed"] = gate["removal_rule"] or gate["lighting_rule"]

    # J*: chosen in E1; thresholds refit on the 71 human labels + the dev Gemini labels (dev data only).
    j_star = json.loads((ART / f"judge_study{TAG}.json").read_text())["j_star"]
    thresholds = None
    if JUDGES[j_star][0] == "feature":
        items = [(c, c["human_pass"]) for c in labelled_candidates()]
        for row in rated:
            card = cards[row["case_id"]]
            task = tasks[card["task_id"]]
            items.append(({**card, "direction": task["direction"]}, int(row["full_success"] or 0)))
        rows = judge_rows(j_star, items)
        light = [r for r in rows if r["case"]["category"] == "lighting"]
        rem = [r for r in rows if r["case"]["category"] == "removal"]
        t1, t2 = fit_lighting(light)
        t, d = fit_removal(rem, j_star in ("J1b-clip-b32", "J1b-siglip-base"))
        thresholds = {"lighting_min_signed_log_ratio": t1, "lighting_max_clip_increase": t2,
                      "removal_min_similarity": t, "removal_max_text_drop": d,
                      "fit_on": f"{len(items)} candidates: 71 human-rated + {len(rated)} Gemini-rated dev"}
    cfg = {"frozen_at": now_iso(), "j_star": j_star, "j_star_thresholds": thresholds,
           "removal_setting": {"name": removal_choice, "margin": MARGINS[removal_choice.split('_')[0]],
                               "feather": FEATHERS[removal_choice.split('_')[1]]},
           "gamma": gamma_choice, "grounding": "Florence-2-base", "per_category": PER_CATEGORY,
           "rater_model": rated[0]["model"] if rated else None, "gate_g2": gate,
           "dev_counts": {"removal": removal_counts, "lighting": light_counts}}
    dump(CONFIG, cfg)
    print(json.dumps(cfg, indent=2, default=str))


# ------------------------------------------------------------------ E3 (fresh tasks)

def draw():
    import prepare_final
    prepare_final.SEED = TEST_SEED
    seen = set()
    for name in ("screening_decisions.csv", "screening_log.csv"):
        with (ROOT / "final" / name).open(newline="") as stream:
            seen |= {r["task_id"] for r in csv.DictReader(stream)}
    used_sources = {t["source_id"] for t in load_manifest()}
    rows = []
    for category, ordered in prepare_final.sampled_candidates().items():
        used, kept = set(used_sources), 0
        for row in ordered:
            if row["task_id"] in seen:
                continue
            reason = prepare_final.automatic_exclusion(row, used)
            if reason is None:
                used.add(row["source_id"])
                prepare_final.download(row["file_name"], prepare_final.DATA / row["file_name"])
                kept += 1
            rows.append({**row, "auto_exclusion": reason or ""})
            if kept >= {"removal": 60, "lighting": 50}[category]:
                break
    write_csv(STAGE_E / "screening_worksheet.csv", rows,
              ["rank", "task_id", "source_id", "instruction_index", "category", "direction", "instruction",
               "file_name", "auto_exclusion"])
    print(f"{len(rows)} worksheet rows")


SCREEN_PROMPT = """You are screening tasks for an image-editing study, looking at the SOURCE image only.
Instruction: "{instruction}" (category: {category}).
Reject the task if any of these hold:
- removal: the named object is absent, ambiguous (cannot tell which object is meant) or duplicated
  (several equally matching objects); or removing it would require generating a large unseen region.
- lighting: the request is local or targeted (e.g. a lamp, one area, "focusing on"), or is really a
  colour or mood change rather than a global brightness change.
Otherwise accept. Answer with one JSON object: {{"decision": "accept" or "reject", "reason": "short phrase"}}."""


def screen(model):
    from google import genai
    from google.genai import types
    client = genai.Client(vertexai=True, project=os.environ.get("GOOGLE_CLOUD_PROJECT", "cs771-513220"),
                          location=os.environ.get("GOOGLE_CLOUD_LOCATION", "global"))
    with (STAGE_E / "screening_worksheet.csv").open(newline="") as stream:
        worksheet = list(csv.DictReader(stream))
    decisions = []
    path = STAGE_E / "screening_decisions.csv"
    done = {}
    if path.exists():
        with path.open(newline="") as stream:
            done = {r["task_id"]: r for r in csv.DictReader(stream)}
    accepted = {"removal": 0, "lighting": 0}
    for row in worksheet:
        if row["auto_exclusion"] or accepted[row["category"]] >= PER_CATEGORY:
            continue
        if row["task_id"] in done:
            decision = done[row["task_id"]]
        else:
            image = (ROOT / "data/complex_edit/real" / row["file_name"]).read_bytes()
            answer = None
            for _ in range(4):
                try:
                    response = client.models.generate_content(
                        model=model, contents=[types.Part.from_bytes(data=image, mime_type="image/png"),
                                               SCREEN_PROMPT.format(**row)],
                        config=types.GenerateContentConfig(response_mime_type="application/json"))
                    answer = json.loads(response.text)
                    if answer.get("decision") in ("accept", "reject"):
                        break
                except Exception as exc:
                    answer = {"decision": None, "reason": str(exc)[:200]}
            decision = {"task_id": row["task_id"], "decision": answer.get("decision"), "reason": answer.get("reason"),
                        "screener": f"{model} (automated, source image only, before any model output)"}
        decisions.append(decision)
        if decision["decision"] == "accept":
            accepted[row["category"]] += 1
        print(row["task_id"], decision["decision"], decision["reason"], flush=True)
    write_csv(path, decisions, ["task_id", "decision", "reason", "screener"])
    tasks, log = [], []
    for row in worksheet:
        d = next((x for x in decisions if x["task_id"] == row["task_id"]), None)
        if row["auto_exclusion"]:
            log.append({"task_id": row["task_id"], "stage": "automatic", "reason": row["auto_exclusion"]})
        elif d and d["decision"] == "accept":
            tasks.append({"task_id": row["task_id"], "source_id": row["source_id"],
                          "instruction_index": row["instruction_index"], "category": row["category"],
                          "direction": row["direction"], "split": "test", "instruction": row["instruction"],
                          "source_path": f"data/complex_edit/real/{row['file_name']}", "selection_seed": TEST_SEED})
        elif d:
            log.append({"task_id": row["task_id"], "stage": "screen", "reason": d["reason"]})
    write_csv(STAGE_E / "manifest.csv", tasks)
    write_csv(STAGE_E / "screening_log.csv", log, ["task_id", "stage", "reason"])
    print(f"manifest: {sum(t['category'] == 'removal' for t in tasks)} removal, "
          f"{sum(t['category'] == 'lighting' for t in tasks)} lighting")


def test_tasks():
    with (STAGE_E / f"manifest{TAG}.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def test_dir(task):
    return ROOT / "outputs" / TEST_NAME / task["task_id"]


def test_image(task, role):
    return test_dir(task) / ("e2/repair" if role == "repair" else role) / "edited.png"


def test_edits():
    from final_run import Run
    Run(TEST_NAME, test_tasks()).edits()  # frozen Stage A first edit + second sample protocol


def test_ground():
    run_small("Florence-2-base", ground_jobs(test_tasks(), lambda t: test_dir(t) / "e2"), "test_ground")


def test_repair():
    cfg = config()
    tasks = test_tasks()
    folder = lambda t: test_dir(t) / "e2"  # noqa: E731
    margin_key = cfg["removal_setting"]["name"].split("_")[0]
    feather_key = cfg["removal_setting"]["name"].split("_")[1]
    run_bagel(crop_jobs(tasks, folder, [margin_key]), "test_crops")
    for task in tasks:
        if task["category"] == "removal":
            paste_variant(task, folder, margin_key, feather_key, test_image(task, "repair"))
        else:
            gamma_variant(task, cfg["gamma"][task["direction"]], test_image(task, "repair"))


def feature_decide(cfg, row, category):
    th = cfg["j_star_thresholds"]
    if category == "lighting":
        t1, t2 = th["lighting_min_signed_log_ratio"], th["lighting_max_clip_increase"]
        ok_s, ok_e = row["s"] >= t1, row["e"] <= t2
        label = "pass" if ok_s and ok_e else ("incomplete_edit" if not ok_s else "wrong_strength")
        score = min(row["s"] - (t1 if math.isfinite(t1) else 0.0), (t2 if math.isfinite(t2) else 0.0) - row["e"])
    else:
        t, d = th["removal_min_similarity"], th["removal_max_text_drop"]
        ok_sim, ok_drop = row["sim"] >= t, row["drop"] <= d
        label = "pass" if ok_sim and ok_drop else ("unwanted_change" if not ok_sim else "incomplete_edit")
        score = row["sim"] - (row["drop"] if math.isfinite(d) else 0.0)
    return label, score


def test_judge():
    """J* check of every first edit; J* compares first-vs-second and first-vs-repair."""
    cfg = config()
    j_star = cfg["j_star"]
    from judge_study import JUDGES
    kind = JUDGES[j_star][0]
    out = {}
    for task in test_tasks():
        roles = [r for r in ("first", "second", "repair") if test_image(task, r).exists()]
        entry = {"task_id": task["task_id"], "judge": j_star, "roles": {}}
        if kind == "constant":
            for role in roles:
                entry["roles"][role] = {"label": "pass" if j_star.startswith("J0a") else "uncertain", "score": 0.0,
                                        "seconds": 0.0}
        elif kind == "feature":
            for role in roles:
                case = {"source": str(source_path(task)), "candidate": str(test_image(task, role)),
                        "category": task["category"], "direction": task["direction"],
                        "instruction": task["instruction"]}
                with Timer() as timer:
                    row = judge_rows(j_star, [(case, None)])[0]
                    label, score = feature_decide(cfg, row, task["category"])
                entry["roles"][role] = {"label": label, "score": score, "seconds": timer.elapsed,
                                        "features": {k: row[k] for k in ("s", "e", "sim", "drop")}}
        out[task["task_id"]] = entry
    if kind == "small_vlm":
        model = JUDGES[j_star][1]
        jobs = []
        for task in test_tasks():
            first = test_image(task, "first")
            jobs.append({"job_id": f"{task['task_id']}:jstar:check", "task_id": task["task_id"], "stage": "check",
                         "role": "check", "category": task["category"], "direction": task["direction"],
                         "instruction": task["instruction"],
                         "first_factor": TOOL_FACTORS[task["direction"]]["first"] if task["direction"] else None,
                         "source": rel(source_path(task)), "edited": rel(first),
                         "output": rel(test_dir(task) / "e2/jstar_check.json")})
            for name, other in (("compare_two_sample", "second"), ("compare_agent", "repair")):
                if not test_image(task, other).exists():
                    continue
                coin = random.Random(f"{TEST_SEED}:{task['task_id']}:{name}").random() < 0.5
                stages = {"A": "first", "B": other} if coin else {"A": other, "B": "first"}
                jobs.append({"job_id": f"{task['task_id']}:jstar:{name}", "task_id": task["task_id"],
                             "stage": "compare", "role": name, "instruction": task["instruction"],
                             "source": rel(source_path(task)),
                             "candidates": {s: rel(test_image(task, r)) for s, r in stages.items()},
                             "stages": stages, "output": rel(test_dir(task) / f"e2/jstar_{name}.json")})
        run_small(model, jobs, "test_jstar")
    dump(ART / ("judge_test_fake.json" if FAKE else "judge_test.json"), out)


def pick(cfg, judge_entry, task, other):
    """J* compare between first and `other`: returns (stage, judge_calls)."""
    from judge_study import JUDGES
    kind = JUDGES[cfg["j_star"]][0]
    if kind == "small_vlm":
        name = "compare_two_sample" if other == "second" else "compare_agent"
        path = test_dir(task) / f"e2/jstar_{name}.json"
        record = json.loads(path.read_text()) if path.exists() else {}
        return (record.get("selected_stage") or "first"), 1
    roles = judge_entry["roles"]
    if other not in roles:
        return "first", 0
    return (other if roles[other]["score"] > roles["first"]["score"] else "first"), 1


def check_label(cfg, judge_entry, task):
    from judge_study import JUDGES
    if JUDGES[cfg["j_star"]][0] == "small_vlm":
        path = test_dir(task) / "e2/jstar_check.json"
        record = json.loads(path.read_text()) if path.exists() else {}
        return (record.get("decision") or {}).get("label") or record.get("status", "missing")
    return judge_entry["roles"]["first"]["label"]


def test_assemble():
    cfg = config()
    judged = json.loads((ART / ("judge_test_fake.json" if FAKE else "judge_test.json")).read_text())
    rows = []
    for task in test_tasks():
        entry = judged[task["task_id"]]
        has_repair = test_image(task, "repair").exists()
        two, _ = pick(cfg, entry, task, "second")
        label = check_label(cfg, entry, task)
        flagged = label not in ("pass", "parse_failed")
        if not flagged:
            agent, agent_actions, note = "first", 1, f"stop_{label}"
        elif not has_repair:
            agent, agent_actions, note = "first", 1, "unsupported_repair"
        else:
            agent, _ = pick(cfg, entry, task, "repair")
            agent_actions, note = 2, f"repaired; picked {agent}"
        selected = {"one_shot": ("first", 1, ""), "two_sample": (two, 2, ""),
                    "repair_always": ("repair" if has_repair else "first", 2 if has_repair else 1,
                                      "" if has_repair else "unsupported_repair"),
                    "editagentlite_v2": (agent, agent_actions, note)}
        for condition, (stage, actions, note_text) in selected.items():
            rows.append({"task_id": task["task_id"], "category": task["category"], "condition": condition,
                         "selected_stage": stage, "edit_actions": actions, "note": note_text,
                         "check_label": label if condition == "editagentlite_v2" else ""})
    write_csv(ART / ("conditions_test_fake.csv" if FAKE else "conditions_test.csv"), rows)
    print(f"{len(rows)} condition rows")


def test_cards():
    rows = []
    for task in test_tasks():
        for role in ("first", "second", "repair"):
            if test_image(task, role).exists():
                rows.append({"task_id": task["task_id"], "category": task["category"], "stage": role,
                             "instruction": task["instruction"], "source": str(source_path(task)),
                             "candidate": str(test_image(task, role))})
    random.Random(TEST_SEED + 1).shuffle(rows)
    for index, row in enumerate(rows, 1):
        row["case_id"] = f"T{index:03d}"
    write_csv(ART / ("cards_test_fake.csv" if FAKE else "cards_test.csv"), rows,
              ["case_id", "task_id", "category", "stage", "instruction", "source", "candidate"])
    print(f"{len(rows)} test cards")


def test_spotcheck(n=36):
    """Blind human spot-check packet: the same random n test cards for all three raters."""
    from prepare_final_ratings import RUBRIC, card
    with (ART / f"cards_test{TAG}.csv").open(newline="") as stream:
        cards = list(csv.DictReader(stream))
    chosen = random.Random(TEST_SEED + 2).sample(cards, min(n, len(cards)))
    packet = ART / f"spotcheck_packet{TAG}"
    packet.mkdir(parents=True, exist_ok=True)
    for c in chosen:
        card(c["source"], c["candidate"], c["instruction"], c["case_id"], packet / f"{c['case_id']}.jpg")
    for rater in (1, 2, 3):
        order = [c["case_id"] for c in chosen]
        random.Random(TEST_SEED + 10 + rater).shuffle(order)
        write_csv(packet / f"rater_{rater}.csv", [{"rater_id": f"rater_{rater}", "case_id": cid,
                                                   "requested_change": "", "preservation": "", "usability": "",
                                                   "notes": ""} for cid in order])
    (packet / "README.md").write_text(RUBRIC.replace("EditAgentLite final experiment",
                                                     "EditAgentLite Stage E spot check (36 cards)"))
    print(f"spot-check packet: {len(chosen)} cards in {rel(packet)}")


def test_analyze():
    tag = "_fake" if FAKE else ""
    with (ART / f"cards_test{tag}.csv").open(newline="") as stream:
        cards = {r["case_id"]: r for r in csv.DictReader(stream)}
    with (ART / f"gemini_ratings_test{tag}.csv").open(newline="") as stream:
        ratings = list(csv.DictReader(stream))
    rater_model = ratings[0]["model"] if ratings else None
    success = {(cards[r["case_id"]]["task_id"], cards[r["case_id"]]["stage"]): int(r["full_success"] or 0)
               for r in ratings}
    with (ART / f"conditions_test{tag}.csv").open(newline="") as stream:
        conditions = list(csv.DictReader(stream))
    by = {}
    for row in conditions:
        by.setdefault(row["condition"], {})[row["task_id"]] = row
    tasks = test_tasks()
    result = {"rated_by": f"{rater_model} (automated rater; see rater_validation.md)", "tasks": len(tasks),
              "conditions": {}, "paired": {}}
    for condition, rows in by.items():
        counts = {"removal": 0, "lighting": 0}
        for task in tasks:
            counts[task["category"]] += success.get((task["task_id"], rows[task["task_id"]]["selected_stage"]), 0)
        result["conditions"][condition] = {**counts, "all": counts["removal"] + counts["lighting"],
                                           "mean_actions": round(sum(int(r["edit_actions"]) for r in rows.values())
                                                                 / len(rows), 2)}
    oracle = {"removal": 0, "lighting": 0}
    for task in tasks:
        best = max(success.get((task["task_id"], s), 0) for s in ("first", "second", "repair"))
        oracle[task["category"]] += best
    result["oracle_any_candidate"] = {**oracle, "all": sum(oracle.values())}

    def paired(a, b):
        wins = losses = ties = 0
        for task in tasks:
            x = success.get((task["task_id"], by[a][task["task_id"]]["selected_stage"]), 0)
            y = success.get((task["task_id"], by[b][task["task_id"]]["selected_stage"]), 0)
            wins += x > y
            losses += x < y
            ties += x == y
        return {"win": wins, "loss": losses, "tie": ties, "p_sign_test": round(sign_test(wins, losses), 4)}
    result["paired"]["H1_eal_v2_vs_one_shot"] = paired("editagentlite_v2", "one_shot")
    secondary = {"H2_eal_v2_vs_two_sample": paired("editagentlite_v2", "two_sample"),
                 "H3_eal_v2_vs_repair_always": paired("editagentlite_v2", "repair_always")}
    ordered = sorted(secondary.items(), key=lambda kv: kv[1]["p_sign_test"])
    for rank, (name, value) in enumerate(ordered):  # Holm
        value["p_holm"] = round(min(1.0, value["p_sign_test"] * (len(ordered) - rank)), 4)
        result["paired"][name] = value
    result["paired"]["repair_always_vs_one_shot"] = paired("repair_always", "one_shot")
    result["H1_significant"] = result["paired"]["H1_eal_v2_vs_one_shot"]["p_sign_test"] < 0.05 and \
        result["paired"]["H1_eal_v2_vs_one_shot"]["win"] > result["paired"]["H1_eal_v2_vs_one_shot"]["loss"]
    dump(ART / f"results_stage_e{tag}.json", result)
    lines = [f"# E3 results (rated by {rater_model}, automated; not human ratings)", "",
             "| Condition | Removal | Lighting | All | Mean actions |", "| --- | --- | --- | --- | --- |"]
    n_r = sum(t["category"] == "removal" for t in tasks)
    n_l = len(tasks) - n_r
    for condition, c in result["conditions"].items():
        lines.append(f"| {condition} | {c['removal']}/{n_r} | {c['lighting']}/{n_l} | {c['all']}/{len(tasks)} | "
                     f"{c['mean_actions']} |")
    o = result["oracle_any_candidate"]
    lines += [f"| oracle (best of first/second/repair) | {o['removal']}/{n_r} | {o['lighting']}/{n_l} | "
              f"{o['all']}/{len(tasks)} | — |", "", "| Comparison | Win | Loss | Tie | p (sign) | p (Holm) |",
              "| --- | --- | --- | --- | --- | --- |"]
    for name, v in result["paired"].items():
        lines.append(f"| {name} | {v['win']} | {v['loss']} | {v['tie']} | {v['p_sign_test']} | {v.get('p_holm', '—')} |")
    lines += ["", f"H1 significant at 0.05: **{result['H1_significant']}**"]
    (ART / f"results_stage_e{tag}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["dev-ground", "dev-repairs", "dev-cards", "dev-gate", "draw", "screen",
                                           "test"])
    parser.add_argument("--stage", choices=["edits", "ground", "repair", "judge", "assemble", "cards", "analyze",
                                            "spotcheck", "all"])
    parser.add_argument("--model", default="gemini-3.1-pro-preview", help="screening model (screen action)")
    args = parser.parse_args()
    actions = {"dev-ground": dev_ground, "dev-repairs": dev_repairs, "dev-cards": dev_cards, "dev-gate": dev_gate,
               "draw": draw}
    if args.action in actions:
        actions[args.action]()
    elif args.action == "screen":
        screen(args.model)
    else:
        stages = {"edits": test_edits, "ground": test_ground, "repair": test_repair, "judge": test_judge,
                  "assemble": test_assemble, "cards": test_cards, "analyze": test_analyze,
                  "spotcheck": test_spotcheck}
        order = ["edits", "ground", "repair", "judge", "assemble", "cards"]
        for stage in (order if args.stage == "all" else [args.stage]):
            stages[stage]()


if __name__ == "__main__":
    main()
