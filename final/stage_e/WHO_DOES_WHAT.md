# Stage E: who does what (through submission on Thu 2026-12-10)

**For:** Akshat, Ashvin, Shubhangi. **Full plan:** [`STAGE_E_PLAN.md`](STAGE_E_PLAN.md); its run log at the end records every decision and deviation.

## Why there is a Stage E

The final study (Stages A–C) found no benefit: one-shot 7/30, two-sample 6/30, EditAgentLite 6/30. The oracle bound was also 7/30, so no repair or second sample ever rescued a failed edit. Two weaknesses follow from that:

1. **The repair actions could not fix the failures that actually happened.** BAGEL regenerates the whole frame during removal, and brightening clips highlights.
2. **The 4B "small" judge was never compared with anything smaller,** and it was the slowest part of the run.

Stage E is a follow-up that tests both. **The Stage A–C human-rated result stays the primary result, unchanged.**

| Experiment | Question | Status |
| --- | --- | --- |
| **E1** Judge-size study | How do judges from 0 parameters to 8B compare against our 71 human ratings, and at what cost? | Running on the VM |
| **V** Rater validation | Can Gemini (Vertex AI) stand in for human raters? | **Failed** both attempts (4 false accepts vs a limit of 3) |
| **E2** New repair tools (dev) | Crop-edit-paste for removal and gamma for lighting, tuned on the old 40 tasks | Queued behind E1 |
| **E3** Fresh 60-task run | Does the agent loop with small judges and the new tools beat one-shot? | 12-07/12-08; **exploratory only** (Gemini-rated) |

## Akshat (owner; the runs are done by Claude from Akshat's account, as in Stage B)

- [x] 12-06: Stage E plan, code, GCP Vertex AI setup, fake-model test on the VM.
- [x] 12-06: Validation V (Gemini 3.1 Pro vs the 71 human ratings): failed with g1, then failed with g2 by one card.
- [x] 12-06: Decision: Gemini rates E3 as **exploratory only**. The failed validation is stated first, and there are no significance claims and no human spot check.
- [ ] Overnight 12-06/07: E1 judge study on the L4; E2 dev tools with Gemini tuning notes and gate G2.
- [ ] 12-07: Review the E1 table and the G2 gate; commit the freeze (`final/stage_e/config.json`); draw and screen 60 fresh tasks.
- [ ] 12-07/08: E3 run, Gemini ratings, analysis (`results_stage_e.md`).
- [ ] 12-08: Draft the **Stage E follow-up section** for the report and README, and hand it to Shubhangi by 18:00.
- [ ] 12-10: Stop the VM; upload `stage_e_outputs.tgz` to the shared drive.

## Ashvin

- [ ] **12-08 evening – 12-09 noon: check the Stage E numbers,** as in C1. Recompute the E1 table (`outputs/stage_e_artifacts/judge_study.csv`) and the E3 condition counts (`gemini_ratings_test.csv` + `conditions_test.csv`) independently, and confirm they match `judge_study.md` and `results_stage_e.md`. The files are on the shared drive in `stage_e_outputs.tgz`, plus small copies in Git.
- [ ] Check that every E3 number in the report is labelled **"rated by Gemini (automated), exploratory"** and that no sentence calls it a human rating.
- [ ] 12-09: Stage D review of the whole report.

## Shubhangi

- [ ] **12-09: merge the Stage E section into the report** (`final/report/report.tex`) and the README:
  - The "small" claim: replace "small judge" with the measured numbers from the E1 table (parameters, seconds per call, GPU memory). State that the 4B judge dominated wall-clock time in the original run, so "Lite" means the **action budget**, not compute.
  - Lead the results with the **oracle ceiling (7/30)** as the explanation of the null result.
  - Add E1 (table + `fig_judge_accuracy_vs_cost.png`) and E3 (exploratory, Gemini-rated, failed validation stated first).
  - Keep within the page limit. If it is tight, E3 can go to one paragraph and one table.
- [ ] Update the Contributions paragraph: Stage E was run by Claude from Akshat's account.
- [ ] 12-09 23:59: report frozen.

## Everyone

- [ ] 12-09: Stage D review: read the final PDF and check that your own sections are right.
- [ ] 12-10: Submit.
- **No rating work is needed from anyone in Stage E.**

## Where things are

| What | Where |
| --- | --- |
| Plan, run log, decisions | `final/stage_e/STAGE_E_PLAN.md` |
| Rater validation reports | `outputs/stage_e_artifacts/rater_validation_g1.md`, `rater_validation_g2.md` |
| E1 / E3 results (when done) | `outputs/stage_e_artifacts/judge_study.md`, `results_stage_e.md` |
| Code | `scripts/judge_study.py`, `stage_e_run.py`, `gemini_rater.py`, `small_vlm_worker.py`, `stage_e_tools.py`, `stage_e_common.py` |
| Images and full outputs | GCP VM `editagentlite-final`; uploaded to the [shared drive](https://drive.google.com/drive/folders/1o3Nx9yBoqheQLsNDmtq3IFJe0s_BiIkg?usp=sharing) on 12-10 |
