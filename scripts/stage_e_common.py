"""Shared paths and helpers for Stage E (final/stage_e/STAGE_E_PLAN.md).

Stage E never writes into Stage A-C files. Its outputs live in
outputs/stage_e/ (images, per-call records) and outputs/stage_e_artifacts/ (logs, tables).
"""

import csv
import json
import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import ROOT, load_manifest, source_path  # noqa: E402,F401

STAGE_E = ROOT / "final/stage_e"
OUT = ROOT / "outputs/stage_e"
ART = ROOT / "outputs/stage_e_artifacts"
HUMAN_CONSENSUS = ROOT / "outputs/final_artifacts/final_ratings_consensus.csv"
FIELDS = ("requested_change", "preservation", "usability")


def labelled_candidates():
    """The 71 human-rated test candidates (Stage C), with task metadata and consensus labels."""
    tasks = {task["task_id"]: task for task in load_manifest()}
    rows = []
    with HUMAN_CONSENSUS.open(newline="") as stream:
        for row in csv.DictReader(stream):
            task = tasks[row["task_id"]]
            rows.append({
                "case_id": row["case_id"], "task_id": row["task_id"], "category": row["category"],
                "direction": task["direction"], "instruction": task["instruction"], "stage": row["stage"],
                "source": str(source_path(task)), "candidate": str(ROOT / row["candidate_path"]),
                "human_pass": int(row["full_success"]),
                **{f"human_{f}": int(row[f]) for f in FIELDS},
            })
    return sorted(rows, key=lambda r: r["case_id"])


def removal_object(instruction):
    """'Remove the red chair from the left.' -> 'red chair' (best effort, for CLIP/grounding)."""
    text = instruction.strip().rstrip(".")
    lower = text.lower()
    for prefix in ("remove the ", "remove a ", "remove an ", "remove ", "erase the ", "delete the "):
        if lower.startswith(prefix):
            text = text[len(prefix):]
            break
    for cut in (" from ", " on ", " in ", " at ", " near ", " beside ", " next to ", " that ", " which ", ","):
        index = text.lower().find(cut)
        if index > 0:
            text = text[:index]
    return text.strip()


def gemini_client():
    """(client, backend). Vertex AI with Application Default Credentials, as on the VM.

    Added 12-10 after the GCP billing loss: GOOGLE_CLOUD_PROJECT (e.g. from chtc/.env) selects
    the Vertex project, so the same model runs under another billing account. Only when no
    project is set and GEMINI_API_KEY is, the Gemini API is used instead. The model ID is
    unchanged, and the backend (with the project) is logged with every call."""
    from google import genai
    project = os.environ.get("GOOGLE_CLOUD_PROJECT")
    location = os.environ.get("GOOGLE_CLOUD_LOCATION", "global")
    if not project and os.environ.get("GEMINI_API_KEY"):
        return genai.Client(api_key=os.environ["GEMINI_API_KEY"]), "gemini-api"
    project = project or "cs771-513220"
    return genai.Client(vertexai=True, project=project, location=location), f"vertex:{project}"


def write_csv(path, rows, fields=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or list(rows[0])
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def cohen_kappa(a, b):
    n = len(a)
    if n == 0:
        return float("nan")
    observed = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    return float("nan") if expected == 1 else (observed - expected) / (1 - expected)


def balanced_accuracy(pred, truth):
    pos = [p for p, t in zip(pred, truth) if t == 1]
    neg = [p for p, t in zip(pred, truth) if t == 0]
    parts = []
    if pos:
        parts.append(sum(pos) / len(pos))
    if neg:
        parts.append(sum(1 - p for p in neg) / len(neg))
    return sum(parts) / len(parts) if parts else float("nan")


def sign_test(wins, losses):
    """Exact two-sided sign test on discordant pairs."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")
