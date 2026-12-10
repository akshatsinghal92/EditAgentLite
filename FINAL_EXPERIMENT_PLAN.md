# EditAgentLite: final-project runbook

**Team:** Akshat Singhal, Ashvin Sehgal, Shubhangi Katariyar
**Starts:** Day 1 is the day Stage A begins. Write the real dates into the table in Section 6 before starting.
**Purpose:** Answer the README research question on a frozen 40-task set. With at most two editing actions, does failure-specific repair beat one-shot editing and two independent attempts, while using fewer than two actions on average?

## Status and reassignment (updated 2026-12-02)

Akshat finished **both Stage A and Stage B**: PRs #5 and #6. Stage B was run by Claude from Akshat's account; see `final/stage_b_record.md`. The remaining work is reassigned so that it still runs as one person after another:

| Stage | Owner | Status |
| --- | --- | --- |
| 0: midterm third rating | **Ashvin** | ✅ done (PR #7) |
| A: environment, tasks, pipeline | Akshat | ✅ done |
| B: dev tuning, prompt freeze, test run | Akshat (originally Ashvin) | ✅ done; prompt v2 frozen, 30/30 test tasks, outputs on the shared drive |
| C1: rating window, consolidation, analysis, figures, results section | **Ashvin** (everyone rates) | ✅ done (`final-stage-c1`); 71 cards × 3 raters, `final/results_section.md` |
| C2: report draft | **Shubhangi** | 📝 draft ready for review: `final/report/report.pdf` (see `final/report/REVIEW_NOTES.md`) |
| D: review, demo, submit | everyone (demo: Shubhangi) | open; demo built (`final/demo/demo.html`); review checklist in `final/report/REVIEW_NOTES.md` |
| **E: follow-up experiments** (judge size; failure-specific repair tools; fresh held-out test) | **Akshat** | ⚠️ **ended early (12-09): GCP billing lost.** Rater validation V failed; E1 partly done (partial results from run logs); E2/E3 produced no results. See [`final/stage_e/WHO_DOES_WHAT.md`](final/stage_e/WHO_DOES_WHAT.md) for what is left. Stage D unaffected. |

**Why Stage E exists.** The final study found no benefit: 7/30, 6/30 and 6/30, with an oracle bound of 7/30. The repair actions could not fix the failures that actually occurred: BAGEL regenerated the whole frame, and lighting brightening clipped highlights. Also, the 4B "small" judge was untested against smaller or model-free judges, and it was the slowest component. Stage E tests a judge-size scale from 0 parameters to 8B, adds repair tools that target those failures, and confirms the result on a fresh held-out set with a pre-registered paired test. The Stage A–C result stays the primary result, unchanged.

Shared drive: https://drive.google.com/drive/folders/1o3Nx9yBoqheQLsNDmtq3IFJe0s_BiIkg?usp=sharing. Ashvin's step-by-step handoff is `final/HANDOFF_ASHVIN.md`.

This runbook replaces the midterm pilot protocol for the final project. The pilot's outputs and ratings remain a separate, earlier result and are never mixed into the final counts.

## 1. What the pilot taught us, and what changes

| Pilot finding | Change in this plan |
| --- | --- |
| Qwen labelled all 4 removals `pass` and all 4 lighting edits `incomplete_edit`. Humans contradict it in both directions: the chair removal failed, and 2 lighting edits fully succeeded. | Stage B revises the review prompt on the 10 development tasks only (at most 3 versions), then freezes it before any test run. Qwen's agreement with humans is reported as a result, not assumed. |
| Usability was rated 1 for all 10 candidates. | A stricter, written usability definition (Section 4). |
| With two raters, 7 of 10 candidates needed a tie-break. | All three members rate every candidate. With three binary votes, a majority always exists, so no tie-break round is needed. |
| Per-call load times added up to more than the supervisor's elapsed time. | Each model loads once per stage in a persistent process. Every call logs wall-clock start/end timestamps and monotonic durations, with model loading logged separately. |
| The VM and its disk were deleted, and only part of the outputs survived locally. | Each stage ends by uploading a checksummed tarball to the shared store (Section 5). The next stage starts only from that tarball. |
| Both repair attempts landed on lighting, so a BAGEL repair was never tested in protocol. | No repair cap per task set. Every flagged task gets its single repair, so removal repairs are exercised whenever Qwen flags them. |
| The inpainting route needs human masks. | Inpainting is dropped from the final study. Removal uses BAGEL only; lighting uses the Pillow tool only. |

## 2. Frozen final protocol

| Item | Rule |
| --- | --- |
| Dataset | Complex-Edit `test/real`, atomic `edit.sequence` instructions only. No compound instructions and no target images. |
| Pool | Candidates must pass the regex filters in `scripts/prepare_pilot.py` (currently 189 removal and 88 lighting candidates) **and** a source-only manual screen. The 8 pilot source images (0088, 0093, 0095, 0204, 0309, 0607, 0627, 0675) are excluded, because the prompts were informed by them. |
| Screening | Exclude: target object absent, ambiguous or duplicated; local or targeted lighting ("on the table", "focusing on", "from the lamp"); colour or mood changes; requests that need generated content. Log every exclusion with a reason **before** any model is run. |
| Size and split | 20 removal + 20 lighting, sampled with seed 2026 from the sorted eligible pool. The first 5 of each category in sampled order are development tasks; the next 15 are test tasks. If fewer than 20 remain after screening, use all of them and report the smaller denominator. |
| Lighting directions | "Brighten / Increase" tasks use brightness factor 1.25 for the first edit and 1.45 for the predeclared second sample. "Dim / Decrease" tasks use 0.80 and 0.65. Contrast stays at 1.0. These four numbers are frozen now. |
| BAGEL | BAGEL-7B-MoT NF4, 30 timesteps, cfg settings as in `external/Bagel` defaults, at the pilot checkpoint revision if it is still available (otherwise record the new revision). The first edit uses seed 2026; the second sample and the repair both use seed 2027. Outputs are resized back to the source resolution (Lanczos), and both the resize and the original BAGEL size are logged. |
| Qwen | Qwen3-VL-4B-Thinking, bfloat16, greedy decoding, at the pilot revision if available. It has three jobs: **check** (label and repair proposal), **compare** (pick the better of two candidates), and nothing else. |
| Labels | `pass`, `incomplete_edit`, `wrong_target`, `unwanted_change`, `wrong_strength`, `artifact`, `uncertain`. Anything other than `pass` counts as flagged. `uncertain` is also flagged. |
| Repairs | Removal: Qwen rewrites the BAGEL instruction, and BAGEL runs from the **original** source. Lighting: Qwen proposes a brightness factor in [0.5, 2.0], in the same direction as the request and at least 0.03 away from the first factor; the tool runs from the original source. If the proposal is invalid, log `unsupported_repair`; that task keeps its first edit. |
| Parse failures | One retry with the same prompt. If it still fails, log `parse_failed` and treat the task as unflagged (the first edit stands). |

**Why the repair and the second sample share seed 2027:** for removal, the BAGEL repair and the two-sample baseline's second attempt then differ **only** in the instruction. Comparing them on flagged tasks isolates the effect of Qwen's rewritten instruction.

### The three conditions (same 40 tasks; the first edit is generated once and shared)

| Condition | Steps | Logical editing actions | Qwen calls |
| --- | --- | --- | --- |
| **One-shot** | First edit | 1 | 0 |
| **Two-sample** | First edit + independent second sample → Qwen `compare` picks one | 2 | 1 |
| **EditAgentLite** | First edit → Qwen `check`. If `pass`, stop. Otherwise one repair → Qwen `compare` (first vs repair) picks one | 1 or 2 | 1 or 2 |

In both `compare` calls, the two images are shown in an order set by a seeded coin flip per task (seed 2026), and that order is logged. Both conditions use the same compare prompt, so the selection procedure is identical.

## 3. Sequential handoffs

Each stage is owned by one person and starts only from the previous stage's frozen handoff package. After a handoff, the earlier owner does not change anything. If something is broken, the next owner logs it and works around it within the fallback rules (Section 7) rather than sending it back. The only step that involves other people is the independent rating window in Stage C, where each person rates alone and no coordination is needed.

### Stage 0: close the midterm (anytime; owner = Ashvin, the member who was neither rater 1 nor rater 2)

This stage is independent of the final experiment and can run in parallel with Stage A.

1. Rate only C001, C002, C003, C006, C007, C009 and C010 in a new `outputs/pilot_artifacts/rating_packet/rater_3.csv`, without opening the other forms or the key.
2. Run `python3 scripts/finalize_ratings.py`. It writes `ratings.csv`, `ratings_consensus.csv` and `results_final.json`.
3. Update [RESULTS_REPORT.md](RESULTS_REPORT.md) sections 1, 5, 7 and 8 with the human numbers, then commit.

The chair removal (C004) already has two agreeing failure votes, so at least 1 of Qwen's 4 passes is a false acceptance whatever the third rating says.

### Stage A: Akshat — environment, frozen tasks, complete pipeline (Days 1–4)

**Goal:** hand over a frozen 40-task manifest and a pipeline that runs all three conditions end to end with one command per stage.

1. **Compute.** Recreate the GPU host. The GCP project still has a 1× L4 Spot quota (`g2-standard-8`, us-east1); a UW instgpu host is an alternative if it has 20+ GB of free GPU memory. Run `scripts/setup_vm.sh` and `scripts/download_models.py`, and record the checkpoint revisions, library versions and GPU type in `final/environment.md`. Before handing over, create a disk snapshot (or an equivalent backup) so a Spot preemption cannot cost the environment again.
2. **Freeze the tasks.** Write `scripts/prepare_final.py`, which reuses the pilot regexes and applies the Section 2 pool, exclusion, seed and split rules. Screen the source images by eye in sampled order until there are 20 eligible tasks per category. Freeze:
   - `final/manifest.csv` with columns `task_id, source_id, instruction_index, category, direction, split, instruction, source_path, selection_seed`
   - `final/screening_log.csv` with every exclusion and its reason

   Commit both before any model output exists.
3. **Persistent runners.** Write one BAGEL worker and one Qwen worker. Each loads its model once and processes a JSONL job list. Every call logs `task_id, stage, condition_role, tool_or_model, model_revision, seed, prompt_version, input_image, output_image, started_at, ended_at, elapsed_seconds, load_seconds (once per process), peak_gpu_bytes, status, error`.
4. **Pipeline stages.** Write `scripts/final_run.py`, whose stages are resumable, never overwrite an existing image, and can be selected with `--split dev|test`:
   - `edits`: first edit and second sample for every task (BAGEL for removal, tool for lighting)
   - `check`: Qwen check of every first edit
   - `repair`: one repair for every flagged task with a valid proposal
   - `compare`: Qwen compare for two-sample (first vs second) and for EditAgentLite (first vs repair)
   - `assemble`: writes `conditions.csv`, with one row per task × condition giving the selected image, logical edit count, Qwen call count and summed time
5. **Prompts as files.** Store the check prompt, the two category repair rules and the compare prompt in one JSON file per version (`final/prompts/v1.json`). `final/prompts/ACTIVE` names the version in use, and every call logs it. Stage B may change only these files.
6. **Smoke test.** Run the full pipeline on 2 development tasks (1 removal, 1 lighting) and confirm that every stage, log and output path exists. Delete those smoke outputs, or move them to `outputs/final_smoke/`, so that Stage B starts from empty output folders.
7. **Push** the code, manifest, screening log, prompts v1, environment notes and a short "how to run" section at the end of this file. Never commit images, model weights or credentials.

**Exit gate (handoff package A):** the commit hash, the frozen manifest, the GPU host (running or stopped) plus its backup, the exact commands, and a passing 2-task smoke log. *(Done: PR #5. Akshat also took Stage B; see the status table at the top.)*

### Stage B: Akshat (reassigned from Ashvin; done) — development tuning, prompt freeze, test experiment (Days 5–8)

**Goal:** frozen test outputs for all three conditions on the 30 test tasks.

1. Pull the Stage A commit and verify its hash. Do not change the manifest, the code, the seeds or the lighting factors. Only the prompt files may change, and only in step 3.
2. **Dev run:** `final_run.py --split dev`, all stages, on the 10 development tasks.
3. **Prompt tuning (dev only, at most 3 prompt versions).** Look at `outputs/final_artifacts/contact_sheet_dev_v1.jpg`. Run `final_dev_agreement.py --template` and fill `final/dev_verdicts.csv` with your own pass/fail verdict on each development first edit. Then run `final_dev_agreement.py` to see how often Qwen agrees with you. If Qwen's labels just follow the edit type, write `final/prompts/v2.json`, set `ACTIVE` to `v2`, and rerun `--split dev --stage all`. Example changes: ask it to describe the visible difference before labelling; for removal, ask whether any part of the named object is still visible. First edits and second samples are shared and never rerun; Qwen records and repairs go under `<task>/<version>/`, so every version stays comparable. Stop after v3 or as soon as Qwen agrees with you on at least 7 of 10. Paste each version's agreement table into `final/prompt_log.md`. Your dev verdicts are tuning notes and are **not** reported as results.
4. **Freeze:** commit the final prompt files and `prompt_log.md`. After this commit, nothing in the pipeline changes.
5. **Test run:** `final_run.py --split test`, all stages, on the 30 test tasks in manifest order. For an execution error, allow one identical technical rerun, logged separately from repairs. If it fails again, mark the task `execution_failed`; never replace it with another task.
6. **Freeze outputs:** write `outputs/final_artifacts/test_checksums.sha256` and a contact sheet, then upload `final_test_outputs.tar.gz` together with its sha256 to the shared store. Commit the JSONL logs and `conditions.csv`, which are small.
7. Stop the GPU host. Delete it once the upload's checksum has been verified.

**Exit gate (handoff package B):** for every test task, either all its condition outputs or explicit failure rows, plus `conditions.csv`, all logs, the tarball and checksums. Nobody needs the GPU from this point on. *(Done: PR #6, `final/stage_b_record.md`.)*

### Stage C: Ashvin (C1: steps 2–5) then Shubhangi (C2: step 6) — blind ratings, analysis, report draft (Days 9–12)

Step 1 was done in Stage B (`scripts/prepare_final_ratings.py`: 71 cards; the key is `rating_key_PRIVATE.csv`, held by Akshat).

**Goal:** every number in the final report can be recomputed from the frozen logs and ratings.

1. **Rating packet.** Collect the **unique** candidate images for the test tasks: every first edit, every second sample and every repair (at most 90). Make blind cards showing the source, the instruction and one candidate, with no condition, stage or seed shown. Make one form per rater, each in its own seeded random order. Keep `final_rating_key.csv` private.
2. **Rating window (all three, independently).** Each member fills in their own form for every card, following the rubric in Section 4, without discussing it and without opening the key. Expect about 1–1.5 hours per person. Each form is returned to Ashvin as-is; no edits after submission.
3. **Consolidate.** Majority of 3 per component; full success = all three components. Keep every individual vote in `final_ratings.csv`, and report the agreement rate between raters.
4. **Analysis** (`scripts/analyze_final.py` writes `results_final.json` and tables):
   - **Primary:** full-success count per condition, by edit type and overall, out of 30 (15 + 15), with execution failures shown separately.
   - **Cost:** mean logical editing actions, BAGEL calls, tool calls, Qwen calls and wall-clock seconds per task for each condition, with model load times separate.
   - **Paired comparisons:** per task, EditAgentLite vs one-shot and EditAgentLite vs two-sample, counted as wins / ties / losses.
   - **Qwen as a judge:** a 2×2 table of the check against human full success on first edits (false acceptances, false rejections), by edit type. Also how often each compare call picked the candidate humans rated better.
   - **Repair effect:** on flagged tasks, repair vs first, and repair vs second sample (for removal these share seed 2027, so the only difference is the instruction).
   - **Oracle bound:** two-sample success if a perfect selector had picked.
   - Counts only. With 30 test tasks, make no significance claims.
5. **Figures:** the results table, a quality-vs-actions plot, and a gallery of 4–6 cases (success, repair helped, repair hurt, Qwen false acceptance).
6. **Draft the final report** in the required course format: method, setup, results, limitations (including that raters were not blind to having run the pipeline), and next steps.

**Exit gate C1 (Ashvin → Shubhangi):** three frozen rating forms, `final_ratings.csv`, `results_final.json`, `results_tables.md`, both figures, the case gallery and a written results section, uploaded to the shared drive and committed (small files).

**Exit gate C2 (Shubhangi → team):** a complete draft report.

### Stage D: whole team — review and submit (Days 13–14)

Each member reads the draft independently and checks the claims they are closest to:

- **Akshat:** setup and cost numbers
- **Akshat:** the run log, execution and parse failures
- **Ashvin:** ratings and analysis
- **Shubhangi:** the report as a whole

Fix the wording, build the demo (one task showing first edit → Qwen diagnosis → repair → final pick), and check page limits, citations, authors and figure legibility. Submit.

## 4. Rating rubric (written on every form)

For each card, answer 1 (yes) or 0 (no):

- **requested_change:** The instruction is clearly carried out. For removal, no recognisable part of the named object remains. For lighting, the overall brightness changed in the requested direction by a noticeable amount.
- **preservation:** Nothing else changed beyond what the request needs: no new objects, no removed unrelated objects, no changed layout, identity, colour cast or text.
- **usability:** You would accept this image as the final result without further editing. Visible smears, blur, warped structure, odd textures, clipped highlights or crushed shadows mean 0. Judge usability **independently** of the other two answers.
- **notes:** Optional; one short phrase.

## 5. Artifacts and handoff storage

```text
final/manifest.csv, screening_*.csv, prompts/, prompt_log.md, environment.md      (Git)
outputs/final/<task_id>/{first,second}/edited.png + run.json                       (not in Git)
outputs/final/<task_id>/<prompt_version>/{qwen/*.json, repair/edited.png}          (not in Git)
outputs/final_artifacts/calls.jsonl, conditions_<split>_<version>.csv,
    repair_decisions_<version>.json, checksums_*.sha256, contact_sheet_*.jpg       (small files committed)
shared store: final_test_outputs.tar.gz + .sha256, dev outputs tarball             (team Drive or GCS bucket)
```

Never commit model weights, dataset images, generated images or credentials. Every handoff names the Git commit hash and the tarball checksum.

## 6. Schedule

| Window | Owner | Required output | Real dates |
| --- | --- | --- | --- |
| Anytime | Non-rater | Midterm third rating and updated pilot report | |
| Days 1–4 | Akshat | Environment, frozen 40-task manifest, full pipeline, 2-task smoke test | |
| Days 5–8 | Akshat (done) | Dev run, frozen prompts, 30-task test outputs for 3 conditions | |
| Days 9–12 | Ashvin: C1 ratings, analysis, figures (everyone rates alone); then Shubhangi: C2 report draft | Ratings, analysis, figures, results section; report draft | |
| Days 13–14 | Whole team | Review, demo, submission | |
| 12-03 → 12-10 (deadline) | Akshat (E1–E3); Gemini rates; everyone does the optional spot check | Stage E follow-up; see `final/stage_e/STAGE_E_PLAN.md` for its own schedule and stop rules | 12-06 → 12-07; ended early (billing lost) |

If a stage slips, the next stage still starts on its day with whatever has been frozen. Shrink the scope by the fallback rules below and never take time from Stage D.

## 7. Compute budget and fallback rules

**Physical calls (estimate):**
- **BAGEL:** 20 first edits + 20 second samples + at most 20 repairs ≈ **≤60** calls on 40 tasks, plus about 4 for smoke and dev reruns.
- **Qwen:** 40 checks + 40 two-sample compares + ≤40 EditAgentLite compares, plus dev reruns for up to 2 more prompt versions (about 60) ≈ **≤180** calls.

**Time:** at the pilot's measured rates (about 55 s per BAGEL edit, 7–30 s per Qwen call, 2–5 min per model load), that is roughly 1 hour of BAGEL generation and 1 hour of Qwen inference, plus setup and downloads. These are estimates. Record the actual numbers, and take the actual cost from the GCP billing page.

| Problem | Response | What the report says |
| --- | --- | --- |
| Environment not ready by Day 4 | Hand over with the pipeline smoke-tested on lighting only; Stage B tries BAGEL once, then falls back. | The lighting-only result is reported separately and the missing removal arm is disclosed. |
| BAGEL too slow or Spot capacity unavailable | Cut the test set to 10 + 10 tasks in manifest order. | The smaller fixed denominator. |
| Prompt tuning does not reach 7/10 | Freeze the best of the 3 versions anyway. | Qwen's measured judge accuracy as a limitation. |
| A rater cannot rate | The remaining two rate; disagreements count as "unresolved", shown separately. | Two-rater consensus and the number of unresolved candidates. |
| A repair worsens an image | Keep both images; the compare step decides; both are rated. | Counted in the repair-hurt column. |

## 8. How to run

The host, software versions and model revisions are recorded in [final/environment.md](final/environment.md).

**Connect.** The VM is `editagentlite-final` (GCP project `cs771-513220`, zone `us-east1-c`). It is a Spot VM set to *stop* on preemption, so its disk survives.

```bash
gcloud compute instances start editagentlite-final --zone us-east1-c --project cs771-513220   # if stopped
gcloud compute ssh editagentlite-final --zone us-east1-c --project cs771-513220
cd ~/EditAgentLite
```

**Run.** Always launch with `nohup`, so a dropped SSH session does not kill the run. Every stage resumes safely after a preemption: run the same command again.

```bash
# Development run, all stages (Stage B step 2)
nohup .venv-qwen/bin/python scripts/final_run.py --split dev --stage all > ~/dev.log 2>&1 < /dev/null &
.venv-qwen/bin/python scripts/final_run.py --split dev --stage freeze      # dev contact sheet + checksums

# Prompt tuning (Stage B step 3)
.venv-qwen/bin/python scripts/final_dev_agreement.py --template            # then fill final/dev_verdicts.csv
.venv-qwen/bin/python scripts/final_dev_agreement.py                       # agreement for each prompt version
# new version: write final/prompts/v2.json, `echo v2 > final/prompts/ACTIVE`, rerun the dev command above

# Test run after the prompt freeze commit (Stage B steps 5–6)
nohup .venv-qwen/bin/python scripts/final_run.py --split test --stage all > ~/test.log 2>&1 < /dev/null &
.venv-qwen/bin/python scripts/final_run.py --split test --stage freeze
```

**Stages.** `edits` → `check` → `repair` → `compare` → `assemble` (`all` runs these in order); `freeze` is separate.
- BAGEL and Qwen each load once per stage in a worker process.
- A failed job gets exactly one identical automatic rerun. A job that fails twice is left as `execution_failed` and is never replaced.
- Existing images and records are never overwritten.

**Outputs.**
- `outputs/final_artifacts/calls.jsonl` has one row per model or tool call, with wall-clock `started_at`/`ended_at` timestamps, monotonic `elapsed_seconds`, `model_revision`, `prompt_version`, `peak_gpu_bytes`, `status` and `error`. Each worker logs its model load once, as a `stage: process` row.
- `conditions_<split>_<version>.csv` gives the selected image, edit actions, BAGEL/tool/Qwen calls and seconds for each task × condition.

**Off-GPU test.** `EDITAGENTLITE_FAKE_MODELS=1` swaps BAGEL for a blur and Qwen for fixed answers, so the plumbing can be tested on a laptop. It refuses to run unless the output `--name` contains `fake`. Fake results are never real data.

**Copy results off the VM** after each stage (run on your laptop):

```bash
gcloud compute ssh editagentlite-final --zone us-east1-c --project cs771-513220 \
  --command 'cd ~/EditAgentLite && tar czf ~/final_outputs.tgz outputs/final outputs/final_artifacts && sha256sum ~/final_outputs.tgz'
gcloud compute scp editagentlite-final:~/final_outputs.tgz . --zone us-east1-c --project cs771-513220
```

## Sources

- [Complex-Edit dataset](https://huggingface.co/datasets/UCSC-VLAA/Complex-Edit)
- [Qwen3-VL-4B-Thinking](https://huggingface.co/Qwen/Qwen3-VL-4B-Thinking)
- [BAGEL implementation](https://github.com/ByteDance-Seed/Bagel)
- [EditAgent paper](https://arxiv.org/abs/2610.39664)
