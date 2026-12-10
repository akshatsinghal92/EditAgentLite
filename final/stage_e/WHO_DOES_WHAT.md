# Stage E: who does what (updated Thu 2026-12-10, submission day)

**For:** Akshat, Ashvin, Shubhangi. **Full plan and run log:** [`STAGE_E_PLAN.md`](STAGE_E_PLAN.md).

## Where things stand (read this first)

**Stage E ended early. The GCP compute is gone.** At some point between 12-07 03:26 UTC (the last successful check) and 12-09, the education billing account behind project `cs771-513220` closed. With billing disabled, the VM `editagentlite-final` stopped and can no longer be reached. All Stage E outputs written after 12-06 are on its disk and couldn't be copied off.

**The submission does not depend on Stage E.** The Stage A–C human-rated result (one-shot 7/30, two-sample 6/30, EditAgentLite 6/30, oracle 7/30) is final, already in the report, and unchanged. The plan protects Stage D: a missed Stage E step is skipped, and the deadline doesn't move.

| Experiment | Outcome | Usable in the report? |
| --- | --- | --- |
| **V** Gemini rater validation | **Failed** with both prompts (g2: 64/71 full-success agreement, κ 0.680, but 4 false accepts against a limit of 3). Files in Git. | **Yes.** Verifiable from `outputs/stage_e_artifacts/rater_validation_g1.md` and `rater_validation_g2.md`. |
| **E1** Judge-size study | Almost finished: every judge except Qwen3-VL-8B-Thinking had run. The result files are stuck on the VM. A partial copy of the terminal output is in Git. | **Only with a caveat.** See `outputs/stage_e_artifacts/judge_study_partial_recovered.md`. Nobody can recompute these numbers from files in Git. |
| **E2** Repair tools (dev) | Started automatically after E1. Unknown whether it finished; nothing was retrieved. | No |
| **E3** Fresh 60-task run | Never started. | No |

There are **no Gemini ratings of any edited output** in Git, and no result may claim any.

## What is left, by person

### Everyone: today, Thu 12-10

- [ ] **Decide (5 minutes, in the group chat): does the report get the optional Stage E paragraph?** Ready-to-paste text is [below](#optional-report-paragraph-ready-to-paste).
  - **Recommended: add it.** It answers the "where is the small model?" question with measured numbers, and it is short.
  - If anyone objects or time is short, submit without it. Nothing else in the report changes.
  - Note: the 12-09 23:59 freeze has passed. Adding the paragraph is a deliberate late change, so all three of you should agree.
- [ ] **Finish the Stage D review**, if not already done (checklist in `final/report/REVIEW_NOTES.md`, "Open items for Stage D"):
  - [ ] Course template and page limit. `report.tex` approximates CVPR; move it into the official template on Overleaf if the course requires that. Cut order if over the limit: the Demo paragraph, then the rater-agreement table (keep one sentence), then Figure 3.
  - [ ] Author line, "University of Wisconsin–Madison" affiliation, and the Contributions paragraph (see Shubhangi's item below).
  - [ ] Each person checks their own sections: Akshat (Setup, Table 1, Reliability, Deviations), Ashvin (Results tables 1–3, the compare sentence), Shubhangi (flow, citations, figures, demo narration).
- [ ] **Submit** the PDF (and the demo/repo link, if the course asks for one) before the course deadline.
- **No rating work is needed from anyone.**

### Shubhangi: report and README (only if the team adds the paragraph)

- [ ] Paste the [paragraph](#optional-report-paragraph-ready-to-paste) at the end of **§ Next steps** in `final/report/report.tex` (after the `itemize`), or on Overleaf if the report now lives there. Rebuild and check the page count.
- [ ] Add one sentence to **Contributions**: *"A follow-up study (Stage E) was planned by Akshat Singhal and run by Claude from Akshat Singhal's account; it ended early when cloud credits ran out."* Also check the existing Stage B sentence still reads correctly next to it.
- [ ] Optional: add the [README note](#optional-readme-note) under the results.
- Wording rules (from the plan; Ashvin checks them):
  - Never call Gemini a rater of the results. It only took part in a validation test, and failed it.
  - "Small" always comes with a number (parameters or seconds per call).
  - The E1 numbers are partial and come from run logs. Say so.

### Ashvin: number check (about 15 minutes, before submitting)

- [ ] Check every Stage E number in the paragraph against its source:
  - Gemini numbers (64/71, κ 0.680, 4 false accepts, limit 3): `outputs/stage_e_artifacts/rater_validation_g2.md`. These are fully verifiable.
  - Judge numbers (0.79, 71/71, 70/71, 17/71, 95 s, 0/71, 2.4 s): `outputs/stage_e_artifacts/judge_study_partial_recovered.md`. You can only check that they were copied correctly, not recompute them. The paragraph has to say that.
- [ ] Check that no sentence says or implies that Gemini rated any result, or that E2/E3 produced results.
- The planned recomputation of the E1 table and the E3 counts is **cancelled**, since the input files can't be reached.

### Akshat: GCP account and records (after submitting; none of it blocks submission)

- [ ] **Do not delete project `cs771-513220`.** The VM disk holds the E1 results and possibly E2. Google keeps resources of a project without billing for a limited time only.
- [ ] Check **Cloud Console → Billing → Credits** (expiry date, amount used) and **Billing → Reports** (project `cs771-513220`, group by SKU, last 14 days) to see what used the $40.
  - Known cause on our side: the plan kept the VM running until 12-10, and the run chain did not stop the VM when it finished. An idle L4 Spot VM costs roughly $0.30/hour plus disk.
  - If the credits simply expired, the account closes whatever the balance.
- [ ] **Optional, only if billing is restored** (new credits or a card), to recover E1 for the repository:
  ```bash
  gcloud compute instances start editagentlite-final --zone us-east1-c --project cs771-513220
  # on the VM: check whether the runs finished
  tail -3 ~/e1.log ~/e2.log
  # if E1 finished but has no summary yet:
  cd ~/EditAgentLite && .venv-qwen/bin/python scripts/judge_study.py summarize
  # copy off, then STOP the VM at once
  gcloud compute scp --recurse editagentlite-final:EditAgentLite/outputs/stage_e_artifacts ./stage_e_recovered --zone us-east1-c --project cs771-513220
  gcloud compute instances stop editagentlite-final --zone us-east1-c --project cs771-513220
  ```
  Then replace `judge_study_partial_recovered.md` with the real `judge_study.md`/`.csv`, and upload `stage_e_outputs.tgz` to the [shared drive](https://drive.google.com/drive/folders/1o3Nx9yBoqheQLsNDmtq3IFJe0s_BiIkg?usp=sharing). Do **not** run E3 after the deadline and present it as part of the submitted project.
- [x] `rater_1.csv` is complete (71/71 cards, committed in Stage C1). No action needed.

## Optional report paragraph (ready to paste)

For the end of § Next steps in `report.tex`. About 150 words. Every number is from the two files named in Ashvin's item.

```latex
\paragraph{A partial follow-up.} We began testing these directions in a follow-up study that ended early when our cloud credits ran out, so we report only what finished. On the 71 human-rated candidates, a model-free check (thresholds on brightness change and highlight clipping, fit leave-one-task-out) reached a balanced accuracy of 0.79 against human full success on first edits; this rests on lighting alone, as no removal candidate succeeded. SmolVLM-256M and -500M returned no readable verdict on 71/71 and 70/71 candidates. With the same prompt, Qwen3-VL-4B-Thinking was unreadable on 17/71 candidates at about 95\,s per call, against 0/71 at 2.4\,s for Qwen3-VL-4B-Instruct; the run stopped before the Qwen accuracies were computed. These figures come from run logs, as the result files could not be retrieved. We also tested Gemini 3.1 Pro as a stand-in rater: it matched the human consensus on 64/71 candidates ($\kappa = 0.68$) but accepted 4 that raters rejected, above our preset limit of 3, so no result here uses model ratings.
```

## Optional README note

> **Follow-up (partial).** A follow-up study (Stage E) tested smaller judges, targeted repair tools and an automated rater. It ended early when the cloud credits ran out. What finished: a model-free brightness/clipping check reached 0.79 balanced accuracy against human verdicts on first edits (lighting only, since no removal succeeded); sub-1B VLMs (SmolVLM) could not produce the required answer format; the "Thinking" Qwen judges were 20–40× slower than "Instruct" ones of the same size and failed to parse far more often; and Gemini 3.1 Pro failed our pre-set validation as a substitute rater. Details: [`final/stage_e/STAGE_E_PLAN.md`](final/stage_e/STAGE_E_PLAN.md) (run log) and [`outputs/stage_e_artifacts/`](outputs/stage_e_artifacts/).

## Where things are

| What | Where |
| --- | --- |
| Plan, run log, every decision and deviation | `final/stage_e/STAGE_E_PLAN.md` |
| Rater validation reports (complete) | `outputs/stage_e_artifacts/rater_validation_g1.md`, `rater_validation_g2.md` (+ `.json`) |
| E1 partial results (from run logs) | `outputs/stage_e_artifacts/judge_study_partial_recovered.md` |
| Stage E code (complete, tested on the VM with fake models) | `scripts/judge_study.py`, `stage_e_run.py`, `gemini_rater.py`, `small_vlm_worker.py`, `stage_e_tools.py`, `stage_e_common.py` |
| Full E1/E2 outputs | VM `editagentlite-final` disk only (unreachable while billing is off) |
| Stage A–C report and review checklist | `final/report/report.tex`, `final/report/REVIEW_NOTES.md` |
