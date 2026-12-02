#!/usr/bin/env python3
"""Stage C1 step 3 check: is everything in place for scripts/analyze_final.py?

Run from anywhere after extracting final_outputs.tgz and copying the three forms and
the key into outputs/final_artifacts/. Prints only pass/fail lines and counts.
--download fetches any missing test source images (needed for the case gallery).

  python3 scripts/c1_preflight.py --download
"""

import argparse
import csv
import hashlib
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = "https://huggingface.co/datasets/UCSC-VLAA/Complex-Edit/resolve/main/test/real/"
PREFIX = "data/complex_edit/real/"


def line(ok, text):
    print(f"[{'OK' if ok else 'FAIL'}] {text}")
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--download", action="store_true", help="download missing test source images")
    parser.add_argument("--name", default="final", help="output folder name under outputs/")
    args = parser.parse_args()
    ARTIFACTS = ROOT / "outputs" / f"{args.name}_artifacts"
    results = []

    active = (ROOT / "final/prompts/ACTIVE").read_text().strip()
    results.append(line(active == "v2", f"final/prompts/ACTIVE is {active} (expected v2)"))

    sums = ARTIFACTS / f"checksums_test_{active}.sha256"
    results.append(line(sums.exists(), f"{sums.relative_to(ROOT)} present"))
    if sums.exists():
        bad = missing = total = 0
        for entry in sums.read_text().splitlines():
            if not entry.strip():
                continue
            digest, path = entry.split(None, 1)
            total += 1
            file = ROOT / path.strip()
            if not file.exists():
                missing += 1
            elif hashlib.sha256(file.read_bytes()).hexdigest() != digest:
                bad += 1
        results.append(line(total > 0 and not bad and not missing,
                            f"test outputs: {total} checksummed files, {missing} missing, {bad} mismatched"))

    key_path = ARTIFACTS / "rating_key_PRIVATE.csv"
    results.append(line(key_path.exists(), "rating_key_PRIVATE.csv present"))
    if key_path.exists():
        with key_path.open(newline="") as stream:
            key_ids = {row["case_id"] for row in csv.DictReader(stream)}
        for n in (1, 2, 3):
            form = ARTIFACTS / f"rating_packet/rater_{n}.csv"
            if not form.exists():
                results.append(line(False, f"rating_packet/rater_{n}.csv present"))
                continue
            with form.open(newline="", encoding="utf-8-sig") as stream:
                ids = {row["case_id"] for row in csv.DictReader(stream)}
            results.append(line(ids == key_ids, f"rater_{n}.csv covers the same {len(key_ids)} cards as the key"))
    forms = [str(ARTIFACTS / f"rating_packet/rater_{n}.csv") for n in (1, 2, 3)]
    checker = subprocess.run([sys.executable, str(ROOT / "scripts/c1_check_forms.py"), *forms],
                             capture_output=True, text=True)
    results.append(line(checker.returncode == 0, "all three forms complete (scripts/c1_check_forms.py)"))
    if checker.returncode:
        print(checker.stdout.rstrip())

    with (ROOT / "final/manifest.csv").open(newline="") as stream:
        tasks = [row for row in csv.DictReader(stream) if row["split"] == "test"]
    absent = [task for task in tasks if not (ROOT / task["source_path"]).exists()]
    if absent and args.download:
        for task in absent:
            target = ROOT / task["source_path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            urllib.request.urlretrieve(DATASET + task["source_path"][len(PREFIX):], target)
        absent = [task for task in tasks if not (ROOT / task["source_path"]).exists()]
    results.append(line(not absent, f"test source images: {len(tasks) - len(absent)}/{len(tasks)} present"
                        + ("" if not absent or args.download else " (rerun with --download)")))

    try:
        import matplotlib  # noqa: F401
        results.append(line(True, "matplotlib importable"))
    except ImportError:
        results.append(line(False, "matplotlib importable (activate .venv or pip install matplotlib)"))

    print("\nReady for: python3 scripts/analyze_final.py" if all(results) else "\nNot ready yet.")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
