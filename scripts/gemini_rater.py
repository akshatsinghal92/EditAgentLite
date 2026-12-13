#!/usr/bin/env python3
"""Stage E automated rater: a Gemini model on Vertex AI rates blind cards.

The card is the same image the human raters saw (prepare_final_ratings.card: SOURCE |
CANDIDATE, instruction on top, case id only), and the prompt is the same Section 4
rubric. Each card is rated in RUNS independent requests; the per-question majority is
the rating. These ratings are model ratings: they are written only to
gemini_ratings_<tag>.csv and must never be presented as human ratings.

  # Validation V: rate the 71 human-rated Stage C cards and score agreement
  python3 scripts/gemini_rater.py --validate --model gemini-3.1-pro-preview

  # Rate any card list (CSV with case_id, task_id, instruction, source, candidate)
  python3 scripts/gemini_rater.py --cards outputs/stage_e_artifacts/cards_dev.csv --tag dev

Auth: Vertex AI with Application Default Credentials; project from GOOGLE_CLOUD_PROJECT (see stage_e_common.gemini_client).
EDITAGENTLITE_FAKE_MODELS=1 answers locally without calling Vertex (plumbing tests only).
"""

import argparse
import csv
import json
import os
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import Timer, append_jsonl, now_iso  # noqa: E402
from prepare_final_ratings import RUBRIC, card  # noqa: E402
from stage_e_common import (ART, FIELDS, OUT, balanced_accuracy, cohen_kappa, dump,  # noqa: E402
                            labelled_candidates, write_csv)

FAKE = os.environ.get("EDITAGENTLITE_FAKE_MODELS") == "1"
PROJECT = os.environ.get("GOOGLE_CLOUD_PROJECT", "cs771-513220")
LOCATION = os.environ.get("GOOGLE_CLOUD_LOCATION", "global")
RUNS = 3
PROMPT_VERSION = os.environ.get("GEMINI_RATER_PROMPT", "g2")

INSTRUCTIONS = """You are rating one card from a blind image-editing study. The card shows the
SOURCE image on the left, one edited CANDIDATE on the right, and the edit instruction on top.
You do not know how the candidate was made. Rate this card on its own, using exactly the
rubric human raters used:

""" + RUBRIC.split("Put 1 (yes) or 0 (no) in each column:", 1)[1].split("Return the completed CSV", 1)[0] + """
Look closely at both images, region by region, before answering. Answer with one JSON object:
requested_change, preservation and usability are each 1 (yes) or 0 (no); note is one short phrase."""

# g2: the single revision allowed by the plan after g1 failed validation V (g1 accepted 7
# brightened images that all three humans rated unusable). Tuned on the 71 validation cards;
# disclosed in rater_validation_g2.md and the report.
G2_ADDENDUM = """

Usability check for lighting edits, done before answering: compare the brightest regions of the
SOURCE and the CANDIDATE (sky, white walls or fabric, lamps, windows, skin). If any of them became
flat white or lost texture that the SOURCE shows, or the whole image looks washed out or flat,
usability is 0, even if the brightening itself looks correct. For a darkened image, do the same
for the darkest regions (crushed to flat black). Answer usability 1 only if you would accept the
image as a final photo without any further correction."""
if PROMPT_VERSION == "g2":
    INSTRUCTIONS += G2_ADDENDUM

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "requested_change": {"type": "INTEGER"},
        "preservation": {"type": "INTEGER"},
        "usability": {"type": "INTEGER"},
        "note": {"type": "STRING"},
    },
    "required": ["requested_change", "preservation", "usability", "note"],
}


def valid(answer):
    return isinstance(answer, dict) and all(answer.get(f) in (0, 1) for f in FIELDS)


class Rater:
    def __init__(self, model, calls_path):
        self.model = model
        self.calls_path = calls_path
        self.lock = threading.Lock()
        self.client = None
        self.backend = "fake"
        if not FAKE:
            from google.genai import types
            from stage_e_common import gemini_client
            self.types = types
            self.client, self.backend = gemini_client()

    def ask(self, jpeg, case_id, run):
        row = {"case_id": case_id, "run": run, "model": self.model, "prompt_version": PROMPT_VERSION,
               "fake": FAKE, "location": LOCATION, "backend": self.backend}
        answer, raw, usage, error = None, None, None, None
        with Timer() as timer:
            for attempt in range(6):
                try:
                    if FAKE:
                        rng = random.Random(f"{case_id}-{run}")
                        raw = json.dumps({f: int(rng.random() < 0.5) for f in FIELDS} | {"note": "fake"})
                    else:
                        types = self.types
                        response = self.client.models.generate_content(
                            model=self.model,
                            contents=[types.Part.from_bytes(data=jpeg, mime_type="image/jpeg"), INSTRUCTIONS],
                            config=types.GenerateContentConfig(response_mime_type="application/json",
                                                               response_schema=SCHEMA))
                        raw = response.text
                        meta = response.usage_metadata
                        usage = None if meta is None else {
                            "prompt_tokens": meta.prompt_token_count,
                            "output_tokens": meta.candidates_token_count,
                            "thinking_tokens": getattr(meta, "thoughts_token_count", None),
                            "total_tokens": meta.total_token_count}
                    answer = json.loads(raw)
                    if valid(answer):
                        error = None
                        break
                    error = "invalid answer"
                except Exception as exc:  # retry quota / transient errors with backoff
                    error = f"{type(exc).__name__}: {str(exc)[:300]}"
                    answer = None
                time.sleep(min(60, 2 ** attempt + random.random()))
            row["attempts"] = attempt + 1
        row.update(timer.fields())
        row.update({"status": "ok" if valid(answer) else "failed", "raw": raw, "usage": usage, "error": error,
                    **{f: (answer or {}).get(f) for f in FIELDS}, "note": (answer or {}).get("note")})
        with self.lock:
            append_jsonl(self.calls_path, row)
        return row


def rate(cards, model, tag, workers):
    """cards: list of dicts with case_id, instruction, source, candidate. Resumable per (case, run)."""
    calls_path = ART / f"gemini_calls_{tag}.jsonl"
    done = {}
    if calls_path.exists():
        for line in calls_path.read_text().splitlines():
            row = json.loads(line)
            if row["status"] == "ok" and row["model"] == model:
                done[(row["case_id"], row["run"])] = row
    rater = Rater(model, calls_path)
    card_dir = OUT / "cards" / tag
    card_dir.mkdir(parents=True, exist_ok=True)

    def one(item):
        spec, run = item
        if (spec["case_id"], run) in done:
            return done[(spec["case_id"], run)]
        path = card_dir / f"{spec['case_id']}.jpg"
        if not path.exists():
            card(spec["source"], spec["candidate"], spec["instruction"], spec["case_id"], path)
        return rater.ask(path.read_bytes(), spec["case_id"], run)

    jobs = [(spec, run) for spec in cards for run in range(1, RUNS + 1)]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(one, jobs))
    by_case = {}
    for row in results:
        by_case.setdefault(row["case_id"], []).append(row)
    out = []
    for spec in cards:
        runs = [r for r in by_case[spec["case_id"]] if r["status"] == "ok"]
        rated = {"case_id": spec["case_id"], "model": model, "prompt_version": PROMPT_VERSION,
                 "runs_ok": len(runs)}
        for field in FIELDS:
            votes = [r[field] for r in runs]
            rated[f"{field}_votes"] = "".join(str(v) for v in votes)
            rated[field] = int(sum(votes) * 2 > len(votes)) if runs else ""
        rated["full_success"] = int(all(rated[f] == 1 for f in FIELDS)) if runs else ""
        rated["notes"] = " | ".join(r["note"] or "" for r in runs)
        for key in ("task_id", "category", "stage"):
            if key in spec:
                rated[key] = spec[key]
        out.append(rated)
    target = ART / f"gemini_ratings_{tag}.csv"
    write_csv(target, out)
    failed = sum(1 for r in out if r["runs_ok"] < RUNS)
    print(f"wrote {target}: {len(out)} cards, {failed} with fewer than {RUNS} valid runs")
    return out, results


def validate(model, workers):
    labelled = labelled_candidates()
    rated, calls = rate(labelled, model, f"validation_{PROMPT_VERSION}", workers)
    by_case = {r["case_id"]: r for r in rated}
    pairs = [(c, by_case[c["case_id"]]) for c in labelled if by_case[c["case_id"]]["runs_ok"] > 0]
    report = {"model": model, "prompt_version": PROMPT_VERSION, "cards": len(labelled), "rated": len(pairs),
              "label": "automated model ratings, scored against Stage C human consensus"}
    lines = [f"# Validation V: {model}, rater prompt {PROMPT_VERSION}, vs human consensus (71 Stage C cards)", "",
             "Automated ratings, not human ratings. Gate thresholds are fixed in "
             "`final/stage_e/STAGE_E_PLAN.md` (Automated rater).", "",
             "| Question | Agreement | Cohen's kappa | Human 1 / model 1 | Human 1 / model 0 | Human 0 / model 1 | Human 0 / model 0 |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for field in (*FIELDS, "full_success"):
        human_key = "human_pass" if field == "full_success" else f"human_{field}"
        h = [c[human_key] for c, _ in pairs]
        m = [int(r[field]) for _, r in pairs]
        cells = [sum(1 for x, y in zip(h, m) if (x, y) == pair) for pair in ((1, 1), (1, 0), (0, 1), (0, 0))]
        agree = sum(x == y for x, y in zip(h, m))
        report[field] = {"agree": agree, "n": len(h), "kappa": round(cohen_kappa(h, m), 3),
                         "balanced_accuracy": round(balanced_accuracy(m, h), 3),
                         "tp": cells[0], "fn": cells[1], "fp": cells[2], "tn": cells[3]}
        lines.append(f"| {field} | {agree}/{len(h)} | {report[field]['kappa']:.3f} | " + " | ".join(map(str, cells)) + " |")
    for category in ("removal", "lighting"):
        sub = [(c, r) for c, r in pairs if c["category"] == category]
        report[f"full_success_{category}"] = {
            "agree": sum(c["human_pass"] == int(r["full_success"]) for c, r in sub), "n": len(sub)}
    fs, pres = report["full_success"], report["preservation"]
    gate = {"full_success_agreement>=64": fs["agree"] >= 64, "kappa>=0.6": fs["kappa"] >= 0.6,
            "preservation_agreement>=90%": pres["agree"] >= 0.9 * pres["n"], "false_accepts<=3": fs["fp"] <= 3,
            "all_cards_rated": len(pairs) == len(labelled)}
    report["gate"] = gate
    report["gate_passed"] = all(gate.values())
    unanimity = [sum(len(set(r[f"{f}_votes"])) == 1 for f in FIELDS) for _, r in pairs]
    report["self_consistency_unanimous_questions"] = f"{sum(unanimity)}/{3 * len(pairs)}"
    ok_calls = [c for c in calls if c["status"] == "ok"]
    report["calls"] = {"ok": len(ok_calls), "failed": len(calls) - len(ok_calls),
                       "mean_seconds": round(sum(c["elapsed_seconds"] for c in ok_calls) / max(1, len(ok_calls)), 2),
                       "prompt_tokens": sum((c.get("usage") or {}).get("prompt_tokens") or 0 for c in ok_calls),
                       "output_tokens": sum(((c.get("usage") or {}).get("output_tokens") or 0)
                                            + ((c.get("usage") or {}).get("thinking_tokens") or 0) for c in ok_calls)}
    lines += ["", f"Per category, full-success agreement: removal {report['full_success_removal']['agree']}/"
              f"{report['full_success_removal']['n']}, lighting {report['full_success_lighting']['agree']}/"
              f"{report['full_success_lighting']['n']}.",
              f"Self-consistency (3 runs agree on a question): {report['self_consistency_unanimous_questions']}.",
              f"Calls: {report['calls']}.", "",
              "| Gate check | Result |", "| --- | --- |"]
    lines += [f"| {k} | {'pass' if v else 'FAIL'} |" for k, v in gate.items()]
    lines += ["", f"**Gate V: {'PASSED' if report['gate_passed'] else 'FAILED'}** (run finished {now_iso()})."]
    dump(ART / f"rater_validation_{PROMPT_VERSION}.json", report)
    (ART / f"rater_validation_{PROMPT_VERSION}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default="gemini-3.1-pro-preview")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--cards", help="CSV: case_id, instruction, source, candidate [, task_id, category, stage]")
    parser.add_argument("--tag")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--probe", action="store_true", help="one request on one validation card, then exit")
    args = parser.parse_args()
    if FAKE and "fake" not in (args.tag or "fake"):
        parser.error("EDITAGENTLITE_FAKE_MODELS=1 requires a --tag containing 'fake'")
    if args.probe:
        spec = labelled_candidates()[0]
        path = OUT / "cards/probe.jpg"
        path.parent.mkdir(parents=True, exist_ok=True)
        card(spec["source"], spec["candidate"], spec["instruction"], spec["case_id"], path)
        print(json.dumps(Rater(args.model, ART / "gemini_calls_probe.jsonl").ask(path.read_bytes(), spec["case_id"], 0),
                         indent=2))
        return
    if args.validate:
        if FAKE:
            parser.error("validation never runs on fake answers")
        validate(args.model, args.workers)
        return
    if not (args.cards and args.tag):
        parser.error("--cards and --tag are required unless --validate or --probe")
    with open(args.cards, newline="") as stream:
        cards = list(csv.DictReader(stream))
    rate(cards, args.model, args.tag, args.workers)


if __name__ == "__main__":
    main()
