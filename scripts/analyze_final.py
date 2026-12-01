#!/usr/bin/env python3
"""Stage C steps 3-5: consolidate three blind ratings and compute every reported number.

Inputs (all frozen before this runs):
  outputs/final_artifacts/rating_packet/rater_{1,2,3}.csv, rating_key_PRIVATE.csv
  outputs/final_artifacts/conditions_test_<version>.csv, calls.jsonl
  outputs/final/<task>/<version>/qwen/{check,compare_two_sample,compare_agent}.json

Outputs:
  final_ratings.csv (every vote), final_ratings_consensus.csv, results_final.json,
  results_tables.md, fig_success_by_condition.png, fig_quality_vs_actions.png

Counts only; no significance tests (30 test tasks).
"""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from final_common import ROOT, active_prompt_version, load_manifest, out_dirs, read_jsonl  # noqa: E402

FIELDS = ("requested_change", "preservation", "usability")
CONDITIONS = ("one_shot", "two_sample", "editagentlite")
LABEL = {"one_shot": "One-shot", "two_sample": "Two-sample", "editagentlite": "EditAgentLite"}
COLOR = {"one_shot": "#257de0", "two_sample": "#f47230", "editagentlite": "#00b894"}  # validated slots 1-3


def read_csv(path):
    with Path(path).open(newline="") as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows, fields):
    with Path(path).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def fleiss_kappa(matrix):
    """matrix: list of [n_yes, n_no] per item, constant raters per item."""
    n = sum(matrix[0])
    items = len(matrix)
    p_yes = sum(row[0] for row in matrix) / (items * n)
    p_e = p_yes ** 2 + (1 - p_yes) ** 2
    p_bar = sum((sum(c * c for c in row) - n) / (n * (n - 1)) for row in matrix) / items
    return None if p_e == 1 else round((p_bar - p_e) / (1 - p_e), 3)


def score(row):
    return sum(row[name] for name in FIELDS)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="final")
    args = parser.parse_args()
    images, artifacts = out_dirs(args.name)
    version = active_prompt_version()
    packet = artifacts / "rating_packet"
    key = {row["case_id"]: row for row in read_csv(artifacts / "rating_key_PRIVATE.csv")}

    # ---- ratings: three complete, independent forms ----
    votes, all_rows = defaultdict(list), []
    for rater in (1, 2, 3):
        rows = read_csv(packet / f"rater_{rater}.csv")
        if {row["case_id"] for row in rows} != set(key):
            raise SystemExit(f"rater_{rater}.csv does not cover exactly the {len(key)} cards")
        for row in rows:
            values = [row[name].strip() for name in FIELDS]
            if any(value not in ("0", "1") for value in values):
                raise SystemExit(f"rater_{rater}.csv: incomplete or invalid rating for {row['case_id']}")
            vote = {name: int(value) for name, value in zip(FIELDS, values)}
            votes[row["case_id"]].append(vote)
            all_rows.append({"rater_id": f"rater_{rater}", "case_id": row["case_id"], **vote,
                             "notes": row.get("notes", ""), **key[row["case_id"]]})
    consensus = {}
    for case_id, meta in key.items():
        result = dict(meta)
        for name in FIELDS:
            result[name] = int(sum(vote[name] for vote in votes[case_id]) >= 2)
            result[f"{name}_votes"] = sum(vote[name] for vote in votes[case_id])
        result["full_success"] = int(all(result[name] for name in FIELDS))
        consensus[case_id] = result
    write_csv(artifacts / "final_ratings.csv", all_rows,
              ["rater_id", "case_id", *FIELDS, "notes", "task_id", "category", "stage", "candidate_path"])
    write_csv(artifacts / "final_ratings_consensus.csv", list(consensus.values()),
              ["case_id", "task_id", "category", "stage", *FIELDS, *(f"{n}_votes" for n in FIELDS),
               "full_success", "candidate_path"])
    agreement = {}
    for name in FIELDS + ("full_success",):
        matrix = []
        for case_id in key:
            yes = sum((all(v[f] for f in FIELDS) if name == "full_success" else v[name]) for v in votes[case_id])
            matrix.append([yes, 3 - yes])
        agreement[name] = {"unanimous": sum(row[0] in (0, 3) for row in matrix), "items": len(matrix),
                           "fleiss_kappa": fleiss_kappa(matrix)}
    rated = {(row["task_id"], row["stage"]): row for row in consensus.values()}

    # ---- conditions ----
    tasks = {t["task_id"]: t for t in load_manifest() if t["split"] == "test"}
    cond_rows = read_csv(artifacts / f"conditions_test_{version}.csv")
    outcome = {}  # (task, condition) -> consensus row of selected candidate
    exec_failed = Counter()
    cost = defaultdict(lambda: defaultdict(float))
    for row in cond_rows:
        if row["status"] != "ok":
            exec_failed[row["condition"]] += 1
            continue
        outcome[(row["task_id"], row["condition"])] = rated[(row["task_id"], row["selected_stage"])]
        for field in ("edit_actions", "bagel_calls", "tool_calls", "qwen_calls", "seconds"):
            cost[row["condition"]][field] += float(row[field])
        cost[row["condition"]]["n"] += 1
    primary = {}
    for condition in CONDITIONS:
        entry = {}
        for category in ("removal", "lighting", "all"):
            ids = [t for t in tasks if category in ("all", tasks[t]["category"])]
            done = [outcome[(t, condition)] for t in ids if (t, condition) in outcome]
            entry[category] = {"full_success": sum(r["full_success"] for r in done), "rated": len(done),
                               "tasks": len(ids), **{n: sum(r[n] for r in done) for n in FIELDS}}
        entry["execution_failed"] = exec_failed[condition]
        n = cost[condition]["n"] or 1
        entry["mean_cost"] = {f: round(cost[condition][f] / n, 3) for f in
                              ("edit_actions", "bagel_calls", "tool_calls", "qwen_calls", "seconds")}
        primary[condition] = entry

    def paired(a, b):
        res = Counter()
        for t in tasks:
            if (t, a) in outcome and (t, b) in outcome:
                x, y = outcome[(t, a)], outcome[(t, b)]
                key_a, key_b = (x["full_success"], score(x)), (y["full_success"], score(y))
                res["win" if key_a > key_b else "loss" if key_a < key_b else "tie"] += 1
        return dict(res)

    paired_results = {"editagentlite_vs_one_shot": paired("editagentlite", "one_shot"),
                      "editagentlite_vs_two_sample": paired("editagentlite", "two_sample")}

    # ---- Qwen as judge ----
    judge = {c: Counter() for c in ("removal", "lighting", "all")}
    for t, task in tasks.items():
        path = images / t / version / "qwen/check.json"
        if not path.exists() or (t, "first") not in rated:
            continue
        record = json.loads(path.read_text())
        if record["status"] != "ok":
            judge[task["category"]]["parse_or_exec_failed"] += 1
            judge["all"]["parse_or_exec_failed"] += 1
            continue
        qwen_pass = record["decision"]["label"] == "pass"
        human = rated[(t, "first")]["full_success"] == 1
        cell = ("true_accept" if qwen_pass and human else "false_accept" if qwen_pass else
                "false_reject" if human else "true_reject")
        judge[task["category"]][cell] += 1
        judge["all"][cell] += 1
    selector = Counter()
    for t in tasks:
        for name, other in (("compare_two_sample", "second"), ("compare_agent", "repair")):
            path = images / t / version / f"qwen/{name}.json"
            if not path.exists() or (t, other) not in rated:
                continue
            record = json.loads(path.read_text())
            if record["status"] != "ok":
                selector[f"{name}_failed"] += 1
                continue
            a, b = rated[(t, "first")], rated[(t, other)]
            human_first = (a["full_success"], score(a))
            human_other = (b["full_success"], score(b))
            if human_first == human_other:
                selector[f"{name}_human_tie"] += 1
                continue
            better = "first" if human_first > human_other else other
            selector[f"{name}_{'correct' if record['selected_stage'] == better else 'wrong'}"] += 1

    # ---- repair effect and oracle ----
    repair = Counter()
    for t in tasks:
        if (t, "repair") not in rated:
            continue
        r, f, s = rated[(t, "repair")], rated[(t, "first")], rated.get((t, "second"))
        for label, other in (("vs_first", f), ("vs_second", s)):
            if other is None:
                continue
            x, y = (r["full_success"], score(r)), (other["full_success"], score(other))
            repair[f"{tasks[t]['category']}_{label}_{'better' if x > y else 'worse' if x < y else 'same'}"] += 1
    oracle = {c: sum(max(rated[(t, "first")]["full_success"], rated.get((t, "second"), {"full_success": 0})["full_success"])
                     for t in tasks if c in ("all", tasks[t]["category"]) and (t, "first") in rated)
              for c in ("removal", "lighting", "all")}

    process = [r for r in read_jsonl(artifacts / "calls.jsonl") if r.get("stage") == "process"]
    results = {"prompt_version": version, "test_tasks": len(tasks), "rated_candidates": len(key),
               "rater_agreement": agreement, "primary": primary, "paired": paired_results,
               "qwen_check_vs_humans": {k: dict(v) for k, v in judge.items()},
               "qwen_compare_vs_humans": dict(selector), "repair_effect": dict(repair),
               "two_sample_oracle_full_success": oracle,
               "model_load_seconds_all_worker_processes": {
                   m: round(sum(r["load_seconds"] for r in process if r["tool_or_model"] == m), 2)
                   for m in {r["tool_or_model"] for r in process}}}
    (artifacts / "results_final.json").write_text(json.dumps(results, indent=2) + "\n")

    # ---- tables ----
    lines = [f"# Final results (prompt {version}, {len(tasks)} test tasks, {len(key)} rated candidates)", "",
             "## Full success (majority of 3 raters)", "",
             "| Condition | Removal | Lighting | All | Exec. failed | Edit actions | BAGEL | Tool | Qwen | Seconds |",
             "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for c in CONDITIONS:
        p, m = primary[c], primary[c]["mean_cost"]
        lines.append(f"| {LABEL[c]} | {p['removal']['full_success']}/{p['removal']['rated']} | "
                     f"{p['lighting']['full_success']}/{p['lighting']['rated']} | {p['all']['full_success']}/{p['all']['rated']} | "
                     f"{p['execution_failed']} | {m['edit_actions']:.2f} | {m['bagel_calls']:.2f} | {m['tool_calls']:.2f} | "
                     f"{m['qwen_calls']:.2f} | {m['seconds']:.1f} |")
    lines += ["", "Costs are per-task means; seconds exclude model loading.", "",
              "## Paired per-task comparison (full success, then component score)", ""]
    for k, v in paired_results.items():
        lines.append(f"- {k}: win {v.get('win', 0)} / tie {v.get('tie', 0)} / loss {v.get('loss', 0)}")
    lines += ["", "## Qwen check vs human full success (first edits)", "",
              "| Category | True accept | False accept | True reject | False reject | Failed |",
              "| --- | ---: | ---: | ---: | ---: | ---: |"]
    for c in ("removal", "lighting", "all"):
        j = judge[c]
        lines.append(f"| {c} | {j['true_accept']} | {j['false_accept']} | {j['true_reject']} | "
                     f"{j['false_reject']} | {j['parse_or_exec_failed']} |")
    lines += ["", f"Qwen compare vs humans: {dict(selector)}", f"Repair effect: {dict(repair)}",
              f"Two-sample oracle full success: {oracle}", "",
              "## Rater agreement", "", "| Component | Unanimous | Fleiss kappa |", "| --- | ---: | ---: |"]
    for name, a in agreement.items():
        lines.append(f"| {name} | {a['unanimous']}/{a['items']} | {a['fleiss_kappa']} |")
    (artifacts / "results_tables.md").write_text("\n".join(lines) + "\n")
    figures(primary, artifacts)
    print("\n".join(lines))


def figures(primary, artifacts):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#9c9c9c", "axes.labelcolor": "#333333",
                         "xtick.color": "#555555", "ytick.color": "#555555"})
    cats = ("removal", "lighting", "all")
    fig, ax = plt.subplots(figsize=(6.4, 3.4), dpi=200)
    width = 0.26
    for i, c in enumerate(CONDITIONS):
        xs = [k + (i - 1) * (width + 0.02) for k in range(len(cats))]
        ys = [primary[c][cat]["full_success"] for cat in cats]
        ax.bar(xs, ys, width=width, color=COLOR[c], label=LABEL[c], edgecolor="white", linewidth=1)
        for x, y, cat in zip(xs, ys, cats):
            ax.text(x, y + 0.3, f"{y}/{primary[c][cat]['rated']}", ha="center", va="bottom",
                    fontsize=7.5, color="#333333")
    ax.set_xticks(range(len(cats)), ["Removal", "Lighting", "All test tasks"])
    ax.set_ylabel("Full successes (majority of 3 raters)")
    ax.set_ylim(0, max(primary[c]["all"]["tasks"] for c in CONDITIONS) + 2)
    ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=3, loc="upper left", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(artifacts / "fig_success_by_condition.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(4.6, 3.4), dpi=200)
    for c in CONDITIONS:
        x = primary[c]["mean_cost"]["edit_actions"]
        y = primary[c]["all"]["full_success"]
        ax.scatter([x], [y], s=70, color=COLOR[c], edgecolor="white", linewidth=2, zorder=3, label=LABEL[c])
        ax.annotate(LABEL[c], (x, y), textcoords="offset points", xytext=(8, 4), fontsize=8.5, color="#333333")
    ax.set_xlabel("Mean editing actions per task")
    ax.set_ylabel("Full successes (all test tasks)")
    ax.set_xlim(0.8, 2.3)
    ax.set_ylim(0, primary["one_shot"]["all"]["tasks"] + 1)
    ax.grid(True, color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(artifacts / "fig_quality_vs_actions.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
