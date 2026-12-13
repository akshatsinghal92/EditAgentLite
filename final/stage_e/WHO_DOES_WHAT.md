# Stage E: who does what (updated Sun 2026-12-13)

**For:** Akshat, Ashvin, Shubhangi. **Full plan and run log:** [`STAGE_E_PLAN.md`](STAGE_E_PLAN.md).

## Where things stand (read this first)

**Stage E is complete.** The first attempt stopped on about 12-07, when the education billing account behind project `cs771-513220` closed. That left the VM `editagentlite-final` unreachable, along with its outputs. After the 12-10 submission, Stage E was rerun on a new VM (`editagentlite-e`, in Ashvin's GCP project `qna-asehgal9`):
- **12-10/11:** E1 and E2 ran, and gate G2 was checked.
- **12-11:** the freeze commit.
- **12-12:** the E3 draw and screen, then the E3 run.

The team allowed report updates until **12-17**.

**The Stage A–C human-rated result is unchanged** (one-shot 7/30, two-sample 6/30, EditAgentLite 6/30, oracle 7/30). It remains the primary result. Stage E is a follow-up.

| Experiment | Outcome | Files |
| --- | --- | --- |
| **V** Gemini rater validation | **Failed** with both prompts. With g2: 64/71 full-success agreement and κ 0.680, but 4 false accepts against a limit of 3. | `outputs/stage_e_artifacts/rater_validation_g1.md`, `rater_validation_g2.md` |
| **E1** Judge-size study | **Complete:** all 13 judges ran on 71/71 candidates. The model-free check J1-pixel scored 0.792. No Qwen3-VL judge (2B–8B) beat it; the best was 8B-Thinking at 0.696. Thinking judges were 7–40× slower than Instruct ones of the same size. | `judge_study.md` / `.csv` / `.json`, `fig_judge_accuracy_vs_cost.png` |
| **E2** Repair tools (dev) + gate G2 | **Complete.** G2 passed on the lighting rule (gamma 16 vs first edit 10). It failed on the removal rule (crop edit 2 vs 0; the rule needs ≥6). The freeze is in `config.json`. | `final/stage_e/config.json`, `cards_dev.csv`, `gemini_ratings_dev.csv` |
| **E3** Fresh 60-task run | **Complete; Gemini-rated, so exploratory only.** v2 23/60, always-repair 24/60, two-sample 13/60, one-shot 12/60. H1 (v2 vs one-shot): 11 wins, 0 losses, 49 ties, p = 0.001. H3 (v2 vs always-repair): p = 1.0. | `results_stage_e.md` / `.json`, `conditions_test.csv`, `cards_test.csv`, `gemini_ratings_test.csv` |

**Every E3 number was rated by Gemini, which failed validation V.** Always label it that way. Never call it a human rating or a confirmed result.

Dropped, as the plan's scope cuts allow:
- the J5 secondary run (never implemented);
- the human spot check (12-06 decision: Gemini ratings are exploratory only).

## What is left, by person

### Everyone

- [ ] Merge the `stage-e-e3` PR (freeze, E3 draw/screen, E3 results, this update, README § 5.5).
- [ ] Before 12-17: agree that the report's Stage E text follows the wording rules below.

### Akshat: report and GCP records

- [ ] Report wording check (Akshat has already updated the report on Overleaf):
  - E3 numbers are labelled "rated by Gemini 3.1 Pro, which failed our validation; exploratory".
  - "Small" always comes with a number, from `judge_study.md` (parameters, s/call or peak GB).
  - The Stage A–C result stays the headline. Stage E is called a follow-up.
  - Contributions uses the updated sentence [below](#contributions-sentence).
- [ ] Old project `cs771-513220`:
  - Check **Billing → Credits** and **Billing → Reports** for what used the $40.
  - The old VM `editagentlite-final` is no longer needed for recovery, because E1 was rerun in full. Delete it or leave it as you prefer.

### Ashvin: outputs tarball

- [ ] Build a checksummed `stage_e_outputs.tgz` from the edited images on `editagentlite-e`. These are under `outputs/stage_e_test/` and the dev output folders, which are not in Git. Upload it to the [shared drive](https://drive.google.com/drive/folders/1o3Nx9yBoqheQLsNDmtq3IFJe0s_BiIkg?usp=sharing). This is plan reporting rule 5.

### Shubhangi

- Nothing new. Optionally, proofread README § 5.5.

## Wording rules (from the plan)

- Never call Gemini ratings human ratings. Gemini failed validation V, so anything it rated is exploratory.
- "Small" always comes with a number.
- Report everything that was run, including the failed gate rule (removal) and the failed validation V.

## Contributions sentence

> *A follow-up study (Stage E) was planned by Akshat Singhal and run by Claude. It began on Akshat Singhal's GCP account and stopped when the cloud credits ran out. It was then rerun to completion, including the fresh E3 test, on Ashvin Sehgal's GCP account.*

## Where things are

| What | Where |
| --- | --- |
| Plan, run log, every decision and deviation | `final/stage_e/STAGE_E_PLAN.md` |
| Frozen E3 settings and gate G2 | `final/stage_e/config.json` |
| E3 task draw and source-only screening | `final/stage_e/screening_*.csv`, `final/stage_e/manifest.csv` |
| Rater validation reports | `outputs/stage_e_artifacts/rater_validation_g1.md`, `rater_validation_g2.md` (+ `.json`) |
| E1 judge study | `outputs/stage_e_artifacts/judge_study.md` (the older `judge_study_partial_recovered.md` is superseded) |
| E3 results | `outputs/stage_e_artifacts/results_stage_e.md` / `.json` |
| Stage E code | `scripts/judge_study.py`, `stage_e_run.py`, `gemini_rater.py`, `small_vlm_worker.py`, `stage_e_tools.py`, `stage_e_common.py` |
| Edited images (not in Git) | VM `editagentlite-e` (stopped); `stage_e_outputs.tgz` on the shared drive once uploaded |
| Public summary | `README.md` § 5.5 |
