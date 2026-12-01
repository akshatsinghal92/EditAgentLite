"""Shared constants, paths, and logging for the final experiment.

Every frozen protocol value from FINAL_EXPERIMENT_PLAN.md Section 2 lives here,
so Stage B cannot change behaviour except through final/prompts/.
"""

import csv
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "final/manifest.csv"
PROMPTS = ROOT / "final/prompts"

FIRST_SEED = 2026
SECOND_SEED = 2027  # shared by the second sample and the repair (Section 2)
ORDER_SEED = 2026   # seeded coin flip for compare image order
BAGEL_STEPS = 30
TOOL_FACTORS = {"up": {"first": 1.25, "second": 1.45}, "down": {"first": 0.80, "second": 0.65}}
TOOL_CONTRAST = 1.0
REPAIR_FACTOR_RANGE = (0.5, 2.0)
REPAIR_MIN_DELTA = 0.03
LABELS = ("pass", "incomplete_edit", "wrong_target", "unwanted_change",
          "wrong_strength", "artifact", "uncertain")
QWEN_MAX_NEW_TOKENS = 1536


def out_dirs(name):
    """outputs/<name>/ holds images; outputs/<name>_artifacts/ holds logs."""
    return ROOT / "outputs" / name, ROOT / "outputs" / f"{name}_artifacts"


def load_manifest():
    with MANIFEST.open(newline="") as stream:
        return list(csv.DictReader(stream))


def source_path(task):
    data_root = os.environ.get("EDITAGENTLITE_DATA_ROOT")
    if data_root:
        return Path(data_root) / Path(task["source_path"]).name
    return ROOT / task["source_path"]


def rel(path):
    path = Path(path)
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def read_jsonl(path):
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def append_jsonl(path, row):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as stream:
        stream.write(json.dumps(row) + "\n")


def model_revision(model_dir):
    """Commit hash recorded by huggingface_hub.snapshot_download, if present."""
    meta_dir = Path(model_dir) / ".cache/huggingface/download"
    for meta in sorted(meta_dir.glob("*.metadata")) if meta_dir.exists() else []:
        return meta.read_text().splitlines()[0].strip()
    return "unknown"


def active_prompt_version():
    return (PROMPTS / "ACTIVE").read_text().strip()


def load_prompts(version=None):
    version = version or active_prompt_version()
    return version, json.loads((PROMPTS / f"{version}.json").read_text())


class Timer:
    """Wall-clock timestamps plus a monotonic duration for one call."""

    def __enter__(self):
        self.started_at = now_iso()
        self._start = time.monotonic()
        return self

    def __exit__(self, *exc):
        self.ended_at = now_iso()
        self.elapsed = round(time.monotonic() - self._start, 3)
        return False

    def fields(self):
        return {"started_at": self.started_at, "ended_at": self.ended_at,
                "elapsed_seconds": self.elapsed}
