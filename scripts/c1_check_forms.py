#!/usr/bin/env python3
"""Stage C1: check returned rating forms without opening the key or any outputs.

For each form, reports the number of rows, the cards still missing a 0/1 value, and
(with --zip) whether the form still matches its blank original: same rows, same order,
same rater_id, and nothing changed except the three rating columns and notes.
It prints only card IDs (R###), never ratings, so it is safe to run on other raters'
forms before your own is finished.

  python3 scripts/c1_check_forms.py --zip ~/editagentlite_handoff/rating_packet.zip returned/rater_*.csv
  python3 scripts/c1_check_forms.py          # the three forms in outputs/final_artifacts/rating_packet/
"""

import argparse
import csv
import io
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "outputs/final_artifacts/rating_packet"
FIELDS = ("requested_change", "preservation", "usability")
EDITABLE = set(FIELDS) | {"notes"}


def read_rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def blank_forms(zip_path):
    """rater_N.csv -> rows, read straight from the packet zip (never extracted)."""
    blanks = {}
    with zipfile.ZipFile(zip_path) as archive:
        for member in archive.namelist():
            match = re.search(r"(rater_\d+)\.csv$", member)
            if match:
                blanks[match.group(1)] = read_rows(archive.read(member).decode("utf-8-sig"))
    return blanks


def check(path, blanks):
    rows = read_rows(Path(path).read_text(encoding="utf-8-sig"))
    name = Path(path).stem
    problems = []
    ids = [row.get("case_id", "") for row in rows]
    if len(set(ids)) != len(ids):
        problems.append("duplicate case_id rows")
    missing = [row.get("case_id") for row in rows
               if any((row.get(field) or "").strip() not in ("0", "1") for field in FIELDS)]
    if blanks is not None:
        blank = blanks.get(name)
        if blank is None:
            problems.append(f"no blank {name}.csv in the zip (is the file named rater_N.csv?)")
        elif [row["case_id"] for row in blank] != ids:
            problems.append("rows or row order differ from the blank form")
        else:
            changed = sorted({key for before, after in zip(blank, rows) for key in before
                              if key not in EDITABLE and before.get(key) != after.get(key)})
            if changed:
                problems.append(f"non-rating columns changed: {changed}")
    return name, len(rows), set(ids), missing, problems


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("forms", nargs="*", help="rater_N.csv files (default: the three in the rating packet)")
    parser.add_argument("--zip", help="rating_packet.zip, to compare each form with its blank original")
    args = parser.parse_args()
    forms = args.forms or [DEFAULT_DIR / f"rater_{n}.csv" for n in (1, 2, 3)]
    blanks = blank_forms(args.zip) if args.zip else None
    ok, card_sets = True, []
    for path in forms:
        if not Path(path).exists():
            print(f"{Path(path).name}: MISSING"); ok = False; continue
        name, count, ids, missing, problems = check(path, blanks)
        card_sets.append(ids)
        status = "complete" if not missing and not problems else "NOT READY"
        ok &= status == "complete"
        print(f"{name}: {count} rows, {len(missing)} incomplete -> {status}")
        if missing:
            shown = sorted(missing)
            print(f"    incomplete cards: {', '.join(shown[:15])}{f' ... (+{len(shown) - 15} more)' if len(shown) > 15 else ''}")
        for problem in problems:
            print(f"    problem: {problem}")
    if len(card_sets) > 1 and any(ids != card_sets[0] for ids in card_sets):
        print("forms do not cover the same set of cards"); ok = False
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
