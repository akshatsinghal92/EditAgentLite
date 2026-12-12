# Stage E: follow-up experiments

**Owner:** Akshat (runs E1–E3).
**Agent models:** small models only (≤0.5B parameters, or none) do EditAgentLite's check, compare and grounding in E2/E3. Qwen3-VL 2B–8B appear only as reference points in E1 and one secondary E3 run.
**Ratings for E2/E3:** **a Gemini model on Vertex AI as an automated rater** (billed to the GCP credits), validated first against the three human raters' 71 cards. Its ratings are always labelled as model ratings and are never presented as, or mixed with, human ratings (see [Automated rater](#automated-rater-gemini-on-vertex-ai)).
**Status: ended early on 2026-12-09.** GCP billing for project `cs771-513220` was disabled while E1 was finishing, so the VM and its outputs can't be reached. What finished: validation V (failed) and most of E1 (partial results from run logs). E2 and E3 produced no usable results. See the [Run log](#run-log-and-deviations) and the team handoff [`WHO_DOES_WHAT.md`](WHO_DOES_WHAT.md).

The final study (Stages A–C) is finished, and its result stands as the project's pre-registered primary result: one-shot 7/30, two-sample 6/30, EditAgentLite 6/30. Stage E does not change or replace it. Stage E is a separate follow-up with its own frozen rules, and it addresses two weaknesses in that result.

| # | Problem | What the data already shows |
| --- | --- | --- |
| 1 | **Nothing beat one-shot, and nothing is significant.** | The oracle bound is 7/30, so a perfect judge choosing between first and second would also have scored 7/30. No second sample or repair ever turned a failure into a success. Removal: the requested change was made in 35/35 images, but preservation held in 0/35, because BAGEL regenerates the whole frame and every resample or rewritten instruction inherits that. Lighting: all 15 first edits preserved the scene, and the failures were all usability. Brightening ×1.25 succeeded on 5/13, ×1.45 on 3/13, and dimming ×0.80 on 2/2. Qwen's lighting repairs pushed the factor *further* from 1, the opposite of what raters needed. **The loop could not win, because its repair actions could not fix the failures that actually occurred.** |
| 2 | **"Small judge" is not supported.** | Qwen3-VL-4B is "small" only next to frontier VLMs. It sits in the same size class as the 7B editor, and it was the most expensive part of the run: about 53–60 s per call against about 51 s per BAGEL edit, and about 6,700 s of Qwen time against about 1,000 s of extra editing in the test run. We never measured how judge accuracy or cost changes with size, and never compared against a judge with no model at all. |

## Overview

| Exp. | Question | New human ratings? | GPU time (est.) | Addresses |
| --- | --- | --- | --- | --- |
| **E1** Judge-size study | How does check accuracy change with judge size and thinking mode, what does each judge cost, and how good is a model-free or million-parameter judge? | **No.** Reuses the 71 human-rated candidates. | ~5 h | Problem 2 (and whether judge size explains problem 1) |
| **V** Rater validation | Does the Gemini rater agree with the three humans on the same 71 cards? | No; it is checked against the existing human ratings | none (API) | Makes the E2/E3 ratings trustworthy |
| **E2** Failure-specific repair tools (dev) | Can a repair action that targets the observed failure, a localized removal and a highlight-safe brightening, raise the ceiling? | No. Dev verdicts come from the Gemini rater, as tuning notes. | ~2 h | Problem 1 (design) |
| **E3** Confirmatory held-out run | On 60 **fresh** tasks, does EditAgentLite with the new tools beat one-shot, with a pre-registered paired test? | No. 180 cards rated by Gemini (3 runs each, majority); optional human spot check of 36. | ~3–4 h | Problem 1 (test) |

Each experiment runs only if the previous one passes its gate, and none of them may take time from Stage D (see [Schedule](#schedule-and-stop-rules)).

### What stays frozen

- Every file from Stages A–C, including the manifest, prompts v1/v2, outputs, ratings and `results_final.json`. Stage E writes only to `final/stage_e/`, `outputs/stage_e/` and `outputs/stage_e_artifacts/`.
- **The old 40 tasks (10 dev + 30 test) become Stage E's development set.** They have been seen, so no Stage E claim is ever tested on them. Confirmation uses only the fresh E3 set.
- Same rubric (plan Section 4), editors, seeds (2026 first edit, 2027 second sample and repair), parse-failure rule and blind card format, unless a rule below says otherwise. The rater changes from humans to a validated automated rater (see below).

---

## E1: Judge-size study (problem 2)

**Labelled set.** These are the 71 test candidates the team already rated: 30 first edits, 30 second samples and 11 repairs. The label is the human consensus `full_success`: 13 pass (all lighting) and 58 fail. The per-component labels (requested change, preservation, usability) are used for the per-label breakdown. In the pipeline Qwen only ever checked the 30 first edits, so E1 reports two scores: **first edits only** (n = 30, as the pipeline uses the check) and **all 71**.

**Judges.** All VLM judges use the **frozen v2 check prompt unchanged**: no per-model tuning, greedy decoding, the same token budget and the same one retry at twice the tokens. That keeps the comparison fair, and it also means the 71 labels can be used for evaluation without being tuned on.

| ID | Judge | Params | Notes |
| --- | --- | --- | --- |
| J0a / J0b | Always pass / always flag | 0 | Floors. "Always pass" is what one-shot implicitly does. |
| J1 | **Model-free checks** | 0 | Removal: global SSIM between source and edit (grayscale, both images at source size). Low SSIM means the frame was regenerated, so the label is `unwanted_change`. Lighting: the change in the fraction of clipped pixels (max channel ≥ 250) and the ratio of mean luminance. Too much clipping gives `wrong_strength`; too small a change gives `incomplete_edit`. Thresholds are chosen by **leave-one-task-out cross-validation** on the 71, and only the cross-validated score is reported. |
| J1b | **Million-parameter feature checks** | 2.5M–400M | The same decision rules as J1, with learned features in place of raw pixels. Removal: LPIPS (AlexNet, ~2.5M) and DINOv2-small (22M) similarity between source and edit, which flag a regenerated frame (preservation). Removal and lighting: CLIP ViT-B/32 (~150M) or SigLIP-base (~200M). The score of the named object's text ("a photo of a {object}") before vs after shows whether it is gone (requested change). Thresholds are chosen by leave-one-task-out cross-validation. |
| J1c | **Million-parameter generative VLMs** | 256M / 500M | SmolVLM-256M-Instruct and SmolVLM-500M-Instruct, with the v2 prompt unchanged. They may not follow the JSON format. If so, that is a finding (report the parse-failure rate), not something to tune around. |
| J2 / J3 | Qwen3-VL-2B Instruct / Thinking | 2B | |
| J4 / J5 | Qwen3-VL-4B Instruct / **Thinking (current)** | 4B | J5 reruns the current judge on all 71 for uniform timing. Its 30 first-edit labels should match `outputs/final/*/v2/qwen/check.json`, and any mismatch is reported. |
| J6 / J7 | Qwen3-VL-8B Instruct / Thinking | 8B | Fits an L4 in bf16 (~17 GB of weights) |

J1, J1b and J1c together form the **"million-parameter tier"**: judges 10–1000× smaller than the 4B judge. The scale runs J0 → J1 → J1b → J1c → J2…J7 and spans 0 to 8B parameters, so the report can show where accuracy actually starts. **Grounding for E2** also gets a small option: Florence-2-base (0.23B, phrase grounding) is tried alongside the Qwen judge on the 20 dev removal sources, and the smaller model is used if its boxes are as good.

**Removal-label caveat.** All 35 rated removal candidates are human failures (preservation 0), so full-success balanced accuracy is undefined for removal alone. For removal, score each judge on **preservation** (all 0) and **requested change** (35/35 are 1), and report its false-accept rate. The E3 labels will give removal positives if the new tool works.

Larger Qwen3-VL models (32B, 30B-A3B) do not fit one 24 GB GPU in bf16 and are out of scope. Say so in the report.

**Metrics,** per judge, per category and overall. Treat `parse_failed` as "pass", as the pipeline does, and also report it separately.
- Balanced accuracy of pass/flag against human `full_success`, plus the false-accept and false-reject counts.
- Label match: does `unwanted_change` line up with preservation = 0, and `incomplete_edit` with requested change = 0?
- Parse-failure rate.
- Mean and max seconds per call, peak GPU memory (from `peak_gpu_bytes` in `calls.jsonl`), parameter count and model load time.

**Outputs.**
- `outputs/stage_e_artifacts/judge_study.csv`: one row per judge × candidate.
- `judge_study.md`: the summary table.
- `fig_judge_accuracy_vs_cost.png`: balanced accuracy against seconds per call, with marker size showing parameters (follow the dataviz rules: one axis, direct labels).

**Pre-set choice of the judge `J*` used in E2/E3 (small models only):** choose among **J0–J1c**, the 0–0.5B tier. Pick the highest balanced accuracy on first edits among judges with ≤10% parse failures. On a tie, take the smaller judge. `J*` also does the compare: for a score-based judge (J1/J1b), take the candidate with the better score; for SmolVLM, use the v2 compare prompt. **Grounding is done by Florence-2-base (0.23B).** Qwen 2B–8B are never used by the agent in E2/E3, except in the one secondary run below. If no small judge beats the J0a floor, `J*` = J0a (always pass), and the report says the small judge could not do the job.

**What E1 answers, whatever the outcome.**
- If 8B is much more accurate than 4B, judge size was part of the bottleneck.
- If a million-parameter judge comes close to the 4B one, the system really is small. If it doesn't, the gap is measured, and the report states it.
- In either case, the E1 table replaces the unqualified word "small" in the README and report (see [Reporting](#reporting-rules)).

**Gate G1:** none. E1 is reportable on its own, and it needs no new ratings.

---

## E2: Failure-specific repair tools, tuned on the Stage E dev set (problem 1, design)

The original repairs could only re-run the same editor with a new instruction or factor. E2 gives each failure a repair action that can actually fix it.

**R-removal: grounded crop-edit-paste** (one grounding call + one BAGEL call):
1. **Florence-2-base (0.23B)** returns a bounding box for the named object in the **source** (phrase-grounding task). Check its coordinate convention on 3 dev images before running anything.
2. Expand the box by a context margin, crop the source to it, and let BAGEL edit the crop with the **original** instruction, seed 2027.
3. Paste the edited crop back into the source with a feathered mask over the dilated box. Everything outside the box is the source pixel for pixel, so preservation outside the box holds by construction.
4. If grounding fails to parse, or the box covers more than 50% of the image, log `unsupported_repair` and keep the first edit.

**R-lighting: highlight-safe tone curve** (Pillow/NumPy, from the source):
- Apply the gamma curve `out = 255 · (in/255)^(1/γ)` per channel. It brightens the mid-tones without clipping highlights. Dimming uses γ < 1.
- Routing by label: `incomplete_edit` → the stronger γ; `wrong_strength` or `artifact` → the gentler γ. Any other label → `unsupported_repair`.

**Routing for EditAgentLite-v2:** any flag on a removal task → R-removal. Lighting tasks → R-lighting, routed as above. The check, compare and parse-failure rules are unchanged.

**Dev procedure** (old 40 tasks; outputs go under `outputs/stage_e/dev/`):
1. Ground all 20 removal sources with Florence-2-base. The owner looks at every box, and fixes only *parsing* bugs: no per-task edits.
2. Run R-removal on all 20 removal tasks with ≤2 margin settings (e.g. 25% and 50%) and ≤2 feather widths. Run R-lighting on all 20 lighting tasks with ≤2 γ pairs (e.g. up 1.15 / 1.30; down 0.87 / 0.77).
3. The **Gemini rater** (same prompt and majority-of-3 rule as E3, after it passes validation V) rates every dev output. The ratings go to `final/stage_e/dev_ratings_gemini.csv`. These are tuning notes and are **never reported as results**. Tuning to the same rater that grades E3 risks fitting its quirks; the risk is kept small by allowing only ≤4 settings per tool, and it is disclosed.
4. Pick one setting per tool. Write it to `final/stage_e/config.json` together with `J*`, and **commit it before E3 starts**. That commit is the Stage E freeze.

**Gate G2** (fixed now): run E3 only if, on the Gemini dev ratings, R-removal passes **≥6 of 20** removal tasks (one-shot passed 0/15 test removals with humans) **or** R-lighting beats the first edit on **≥3 more** of the 20 lighting tasks. Otherwise stop. Report E1, plus E2 as an exploratory negative result. The reason for this gate: a significant paired result needs at least 6 wins with no losses, 8–1 or 10–2 (see E3). A weaker dev signal is unlikely to get there even at 60 tasks.

---

## E3: Confirmatory held-out run (problem 1, test)

**Fresh tasks.**
- Use the same regex pool and screening rules as Stage A (plan Section 2), but sample with **seed 2027**.
- Exclude every task already screened (`final/screening_*.csv`) and every source image in `final/manifest.csv`.
- Unscreened pool today: 146 removal (145 sources) and 57 lighting. At Stage A's rejection rates (43% and 23%) that should leave about 80 and about 44 eligible tasks.
- Take **30 removal + 30 lighting, all test**. The 40 + 40 stretch is dropped because of the 12-10 deadline. More tasks help because significance depends on how many tasks the conditions disagree on. Doubling n roughly doubles the expected number of wins, and a real effect becomes detectable at a smaller *rate* of improvement. Screen by looking at the source only, before any model runs. Log the results to `final/stage_e/screening_*.csv` and the manifest to `final/stage_e/manifest.csv`.
- If fewer than 20 are eligible in a category, use them all and report the smaller denominator.

**Candidates per task** (all generated once and shared by the conditions):
- **first**: as before, BAGEL seed 2026 or Pillow ×1.25 / ×0.80.
- **second**: as before, BAGEL seed 2027 or ×1.45 / ×0.65.
- **repair**: the E2 tool, run on **every** task, so that every condition below is a selection from the same three images. Everything that stays the same for the whole run (`J*` and the tool settings) is frozen in `config.json` before the draw.

**Conditions**

| Condition | Output | Edit actions | Isolates |
| --- | --- | --- | --- |
| One-shot | first | 1 | baseline |
| Two-sample | `J*` compare(first, second) | 2 | resampling under the same budget |
| Repair-always | repair (no judge; a fixed 2-step pipeline) | 2 | **the tool alone** |
| **EditAgentLite-v2** | `J*` check → pass: first; flag: `J*` compare(first, repair) | 1–2 | the full loop |
| EAL-v2 with J5 (secondary) | the same loop, but the current 4B-Thinking judge | 1–2 | the judge choice (extra Qwen calls only, no new cards) |
| Oracle (computed) | the best of first/second and of first/repair | — | ceiling |

**Ratings.** 180 cards (60 first + 60 second + 60 repair), rated by the Gemini rater (see [Automated rater](#automated-rater-gemini-on-vertex-ai)). It sees the same blind cards as human raters would (source, instruction, one candidate; no condition or stage) in shuffled order, with one fresh request per card. **Recommended: a human spot check.** The three team members each rate the same random 36 of the 180 cards (20%, about 20 minutes), using the usual blind form. This measures Gemini-vs-human agreement on *fresh* outputs, including removal successes, which the 71 validation cards lack.

**Pre-registered analysis** (commit this section unchanged before rating begins):
- **H1 (primary):** EditAgentLite-v2 has more full successes than one-shot. Test: an exact two-sided sign test on discordant tasks, α = 0.05. What matters is the split of the discordant tasks, not n: 6–0, 8–1, 10–2, 12–3 or 14–4 are significant, while 7–1 or 9–2 are not. More tasks give more discordant pairs when an effect is real.
- **Secondary, Holm-corrected:**
  - H2: EAL-v2 vs two-sample.
  - H3: EAL-v2 vs repair-always, which asks whether the *check* adds value beyond the tool.
- All counts are **Gemini-rated full successes**. Report counts per category, mean actions, judge calls and seconds for every condition, plus `J*`'s accuracy against the Gemini labels (and against the human spot check, if it was done).
- **Interpretation is fixed in advance.**
  - If H1 holds but repair-always ≥ EAL-v2, the gain comes from the tool, not the agent, and the report says exactly that.
  - If H1 fails, the report keeps the null and adds the E1/E2 diagnosis.
  - If the human spot check disagrees with Gemini on more than 15% of the 36 cards, E3 is reported as "model-rated, not confirmed by humans", and no claim is made beyond that.
- E3 results are never pooled with the old test set.

**Compute (est.):**
- BAGEL: 30 first + 30 second + 30 crop repairs = 90 calls, about 1.5 h with loads.
- Grounding: 30 Florence-2 calls. `J*`: 60 checks and 60 + ≤60 compares, which take seconds to minutes on a ≤0.5B or model-free judge. The J5 secondary run is about 180 Qwen 4B-Thinking calls (about 2–3 h). Drop it first if time runs short.
- Gemini rater: 180 cards × 3 runs, through the API (see cost below).
- Lighting tools: negligible.

---

## Automated rater (Gemini on Vertex AI)

**What it is.** A script on the VM sends each blind card to a **Gemini model on Vertex AI** in project `cs771-513220`, billed to the GCP credits. Each card carries the source image, the instruction, one candidate image and the plan Section 4 rubric.
- **Model:** the strongest Gemini Pro model with image input that Model Garden offers the project on the day V runs. Its exact model ID and version are written to `final/stage_e/config.json` and `final/environment.md`, and the same model is used for V, E2 and E3. There is no switching after V.
- **Client:** the `google-genai` SDK with `vertexai=True` and `location="global"`, authenticated with the VM's service account (Application Default Credentials). The service account needs the `Vertex AI User` role. No API key is involved.
- **Output:** structured JSON, set with `response_mime_type="application/json"` and a `response_schema` of three 0/1 fields (requested_change, preservation, usability) plus a short note. Default sampling.
- **Runs:** each card is rated in **3 independent requests**, and the majority per question is the rating. These 3 runs are **one automated rater**, not three raters. Their agreement is reported as self-consistency, never as inter-rater agreement.
- **Logging:** every request, response and token count goes to `outputs/stage_e_artifacts/gemini_calls.jsonl`.
- Requests use online calls; Vertex batch prediction is used only if online quota becomes the bottleneck.
- The images go to Google's Vertex AI. Complex-Edit is CC BY-NC, and this is non-commercial research use.

**Validation V** (runs before E2's dev ratings; uses the old test set's 71 cards and the human consensus already in `final_ratings_consensus.csv`):
- Thresholds, fixed now:
  - full-success agreement ≥ **64/71 (90%)** with Cohen's κ ≥ **0.6**;
  - preservation agreement ≥ **90%**;
  - Gemini may not accept more than **3** cards that the humans failed.
- Results go to `outputs/stage_e_artifacts/rater_validation.md`, with per-component agreement, κ and the confusion table.
- **If V fails:** do not use Gemini for E2/E3 ratings. E2 falls back to owner verdicts, and E3 needs the three humans (plan Section 4 rules), or is reported as unrated. The prompt may be revised **once** and V re-run. Because that revision is tuned on the 71, it is disclosed.

**Labelling rules (non-negotiable).**
- Gemini ratings live only in `gemini_ratings*.csv`. They are never written into `rater_*.csv` forms or the human consensus files.
- Every table, figure and sentence that uses them says "rated by <Gemini model ID> (automated)", together with the V agreement figures.
- The Stage A–C human-rated result stays the primary result.

**Cost.** About (71 validation + ~120 dev + 180 E3 cards) × 3 runs ≈ 1,100 requests, each with two images. The cost comes out of the GCP credits. Check the actual spend in Billing after V, then extrapolate before running the rest.

## Code changes needed

| File | Change |
| --- | --- |
| `scripts/download_models.py` | Add Qwen3-VL-2B/4B/8B Instruct and Thinking; record their revisions in `final/environment.md` |
| `scripts/final_qwen_worker.py` | `--model` argument in place of the hard-coded `MODEL_DIR`; log the model name per call; add a `ground` job type (bbox JSON) |
| `scripts/judge_study.py` (new) | Runs one judge over the 71 rated candidates (resumable), then computes the E1 metrics and figure |
| `scripts/cheap_checks.py` (new) | J1/J1b: SSIM, clipping, LPIPS, DINOv2-small and CLIP/SigLIP checks, with leave-one-task-out thresholds |
| `scripts/small_vlm_judge.py` (new) | J1c (SmolVLM-256M/500M) and Florence-2-base grounding, with the same record format as the Qwen worker |
| `scripts/stage_e_tools.py` (new) | R-removal crop/paste with feathered mask; R-lighting gamma curve |
| `scripts/final_run.py` | `--manifest` and `--config` arguments; a `ground` stage; repair on every task; `repair_always` and `editagentlite_v2` conditions in `assemble` |
| `scripts/prepare_final.py` | `--seed` and `--exclude` for the fresh draw; writes to `final/stage_e/` |
| `scripts/prepare_final_ratings.py`, `analyze_final.py` | `--name stage_e`; new conditions; sign tests with Holm correction; read Gemini ratings from `gemini_ratings*.csv` and label every output as model-rated |
| `scripts/gemini_rater.py` (new) | Gemini rater: `google-genai` on Vertex AI (ADC, no key), JSON response schema (three 0/1 fields + note), 3 runs per card, majority vote, logging; `--validate` scores against the 71 human-rated cards (V) |
| `scripts/small_vlm_judge.py` | also the Florence-2-base grounding used by R-removal |

**Every Stage E step runs on the GCP L4 VM (`editagentlite-final`), and nothing runs on a laptop.** That includes the model-free checks, the million-parameter models and the fake-model plumbing test (`EDITAGENTLITE_FAKE_MODELS=1`, `--name stage_e_fake`). One host means every judge's seconds per call and peak GPU memory are measured on the same GPU and are directly comparable. Each judge runs on the GPU (`cuda`), and the device is logged per call. The laptop only edits code, pushes it, and pulls small result files back.

## Reporting rules

1. The Stage A–C result remains the primary, pre-registered result and is reported unchanged. Stage E is labelled a follow-up.
2. **"Small" is never used without numbers.** Write, for example: "a 4B VLM judge (Qwen3-VL-4B-Thinking; ~X GB peak, ~53 s per call on one L4)". Take the figures from the E1 table. State that the judge dominated wall-clock time in the original run, so "Lite" refers to the **editing-action budget**, not to compute. This rule applies now, even if E1 never runs.
3. Everything that was run is reported, including gates that failed.
4. **Model ratings are never called human ratings.** See [Automated rater](#automated-rater-gemini-on-vertex-ai).
5. Where outputs live:
   - Small Stage E files (manifests, configs, verdicts, calls, conditions, checksums, ratings) go in Git, under the same rules as plan Section 5.
   - A checksummed `stage_e_outputs.tgz` goes to the shared drive: https://drive.google.com/drive/folders/1o3Nx9yBoqheQLsNDmtq3IFJe0s_BiIkg?usp=sharing
   - The answer key stays out of Git (`*PRIVATE*` is already ignored).

## Schedule and stop rules

**Deadline: submission on Thu 2026-12-10.** E3 uses the default 30 + 30 tasks. The 40 + 40 stretch is dropped, because 240 cards cannot be rated in the time available.

| Date (2026) | Step | Owner | Output | Hard cut-off |
| --- | --- | --- | --- | --- |
| ~~Thu 12-03 – Sat 12-05~~ | *(slipped: nothing in Stage E was started; schedule re-planned on 12-06)* | | | |
| **Sun 12-06** | Code; enable Gemini on Vertex; fake-model test on the VM; start E1 overnight (Qwen judges last) | Akshat | scripts, passing `stage_e_fake` run | If the code isn't running on the VM by 23:59, **drop E3**: Stage E becomes E1 + V only |
| **Mon 12-07** | E1 results; **V** rater validation; **E2** tools on the dev set, Gemini dev ratings, **gate G2**, freeze commit | Akshat | `judge_study.md`, `rater_validation.md`, `config.json` | Freeze committed by 23:59, otherwise skip E3 |
| **Tue 12-08** | **E3**: fresh draw + source-only screening, run, Gemini ratings; spot-check packet out by 18:00 | Akshat | outputs tarball, `gemini_ratings_test.csv` | The J5 secondary run is dropped if E3 isn't finished by 18:00 |
| **Wed 12-09** | Human spot check (morning, about 20 min each); E3 analysis; README and report follow-up section; **Stage D review** | everyone (spot check, review); Akshat + Shubhangi (writing) | `results_stage_e.json`, final PDF | Report frozen 23:59 |
| **Thu 12-10** | Submit; stop the VM; upload the outputs to the shared drive | everyone | submission | |

**What actually happened (added 12-10):** 12-06 ran as planned (code, fake test, V, E1 started). E1 ran overnight into 12-07. Billing was lost before the 12-07 review, so the freeze, E3, the analysis and the report section did not happen. The stop rule applied: Stage D is protected and the missed steps were skipped. The remaining steps are in [`WHO_DOES_WHAT.md`](WHO_DOES_WHAT.md).

**Stop rules:**
- **Stage D (submission) is protected.** Missing a cut-off above means that step is skipped, never that the deadline moves. The minimum deliverable is E1 plus the reframing, with E2 as exploratory.
- If G2 fails, skip E3.
- If the Spot VM is unavailable for more than 12 h, shrink E3 to 20 + 20 tasks in manifest order, and report the smaller denominator and that the test is underpowered.
- **Human time needed:** only the optional 36-card spot check on Wed 12-09 morning, about 20 minutes per person. Tell Ashvin and Shubhangi now.
- **Scope cuts in this order if time runs short:** (1) the J5 secondary run; (2) the Qwen Thinking judges in E1 (keep the Instruct ones); (3) the spot check; (4) E3 itself. E1 + V + the reframing is the floor.
- Screening the fresh tasks follows Stage A: it is done from the source images only, before any model output, and the screener is recorded.
- Restarting the VM: see plan Section 8. *(12-10: not possible while the project has no billing; see the Run log.)* It is currently stopped; start it with `gcloud compute instances start editagentlite-final --zone us-east1-c --project cs771-513220`. Copy the outputs off after each experiment, and stop the VM whenever no run is active.

## Run log and deviations

Each entry is dated (UTC) and records what changed from the text above.

- **2026-12-06: GCP setup.** Enabled the Vertex AI API in `cs771-513220`, set the VM's access scope to `cloud-platform`, and gave its service account `roles/aiplatform.user`.
- **2026-12-06: rater model.** `gemini-3.1-pro-preview` on Vertex AI (location `global`), the strongest Gemini Pro model with image input listed in Model Garden that day. `gemini-2.5-pro` was the GA alternative.
- **2026-12-06: validation V with rater prompt g1 FAILED.** Results are in `outputs/stage_e_artifacts/rater_validation_g1.md`:
  - full success: 63/71 agreement, κ 0.681;
  - preservation: 68/71 agreement, κ 0.916;
  - 7 false accepts.
  All but one of the 8 disagreements were brightened images that the humans rated unusable for clipped or washed-out highlights, and Gemini rated usable.
  - Following the plan, the prompt was revised **once** (g2: an explicit highlight and shadow usability check for lighting) and V was re-run.
  - g2 is tuned on these 71 cards, which is disclosed. If g2 also fails, Gemini ratings are not used as results.
- **2026-12-06: lighting repair, one gamma per direction.** E3 needs one repair image per task, shared by the repair-always and EditAgentLite-v2 conditions. So E2 picks the single best γ per direction from the dev ratings, and every flagged lighting task gets that γ. This replaces the label routing (stronger γ for incomplete_edit, gentler γ for wrong_strength).
- **2026-12-06: J\* thresholds for E3.** If J\* is a feature judge, its E3 thresholds are refit, before the freeze, on the 71 human-labelled candidates plus the Gemini-rated E2 dev candidates. The reason: the human set has no removal successes, so a threshold fit on it alone flags every removal.
- **2026-12-06: source-only screening of the fresh E3 tasks** is done by the rater model (`stage_e_run.py screen`) and recorded as automated, under the same Stage A criteria. The Stage A screen was also done by a model, by Claude for Akshat.
- **2026-12-06: validation V with rater prompt g2 also FAILED.** Results are in `rater_validation_g2.md`:
  - full success: 64/71 agreement (passes), κ 0.680 (passes);
  - preservation: 69/71 agreement (passes; an earlier version of this entry said 68/71, which is the g1 figure);
  - **4 false accepts against a limit of 3 (fails)**.
  No further revision is allowed.
- **2026-12-06: owner decision after V failed.** Akshat chose **"Gemini, exploratory only"**:
  - Gemini (`gemini-3.1-pro-preview`, prompt g2) rates the E2 dev outputs as tuning notes, and rates E3.
  - **Every E3 number is reported as exploratory**, with the failed validation stated first (4 false accepts, mostly brightened images the humans rated unusable).
  - The sign tests are shown descriptively. **No confirmatory or significance claim is made.**
  - No human spot check.
  - This replaces the "If V fails" rule above.
- **2026-12-06: E1 notes.**
  - SmolVLM-256M answers in free text or echoes the prompt instead of JSON; this is reported as parse failures, as the plan says.
  - The SigLIP judge first failed on a missing `sentencepiece` package. It was rerun after installing the package, and no data changed.
- **2026-12-07: E1 progress at the last successful check (03:26 UTC).** Every judge except J7 (Qwen3-VL-8B-Thinking, 28/71 calls done) had finished; E2's chain was queued behind it. The small-tier summary (12-06 22:12 UTC) had already chosen J\* = J1-pixel. The figures printed during the run are in `outputs/stage_e_artifacts/judge_study_partial_recovered.md`:
  - Thinking variants were 20–40× slower than Instruct variants of the same size and failed to parse far more often (4B-Thinking: 17/71 at 95.5 s/call; 4B-Instruct: 0/71 at 2.4 s/call).
  - The five feature judges have identical accuracy by construction. Lighting uses the same pixel features for all of them, and removal has no human positives. So E1 shows a model-free clipping rule works on lighting, and says nothing about the embedding models.
- **2026-12-07 to 12-09: GCP billing lost.** When checked on 12-09, billing on project `cs771-513220` was disabled and its education billing account showed as closed. The VM no longer appeared in the instance list, and no command or SSH worked.
  - The exact time and cause weren't visible from the project: credits used up, or credits expired.
  - A contributing cause on our side: the run chain did not stop the VM when it finished, and the schedule kept the VM up until 12-10. An idle L4 Spot VM keeps costing roughly $0.30/h plus disk. Future runs should end with `sudo poweroff` or a `gcloud compute instances stop`.
  - **Lost or unreachable:** the E1 result files (`judge_study.csv/.json/.md`, `judge_study_calls.jsonl`, the figure), all E2 outputs, `config.json`. Nothing was copied off after 12-06.
  - **Safe in Git:** the plan, all Stage E code, and the V reports.
- **2026-12-10: stop rule applied.** E3 is cancelled. There is no freeze commit, no retrieved Gemini rating of any edited output, and no `results_stage_e.*`. Ashvin's recomputation and the shared-drive upload are cancelled.
  - What is reported: V (verifiable from Git) and the partial E1 figures, labelled as copied from run logs and not recomputable.
  - The team decides on 12-10 whether a short follow-up paragraph goes into the report; the draft is in `WHO_DOES_WHAT.md`.
  - The Stage A–C result is unchanged.
- **2026-12-10/11: E1 rerun to completion on a new VM (submission day).**
  - Where and who: GCP project `qna-asehgal9` (Ashvin's), `g2-standard-8` with one L4, Spot, `asia-southeast1-b`. Started by Ashvin with Claude Code; Run 1 began about 18:05 UTC on 12-10, and `summarize` wrote the E1 files at 01:04 UTC on 12-11.
  - Same code and inputs: `scripts/judge_study.py` and the two worker scripts are unchanged from `main`, and the inputs are the same 71 human-rated Stage C candidates.
  - SigLIP first failed again, this time on a missing `protobuf` package. It was rerun alone after installing `sentencepiece` and `protobuf`, before `summarize`.
  - Results are in `outputs/stage_e_artifacts/judge_study.{md,csv,json}`, `judge_study_calls.jsonl` and `fig_judge_accuracy_vs_cost.png`. They supersede `judge_study_partial_recovered.md`.
  - **Reproduction:** every figure in the partial file is reproduced. That covers all balanced accuracies and parse-failure counts of J0–J1c, the J\* choice (`J1-pixel`), and the J2–J6 parse-failure counts (4, 42, 0, 17, 0). Only timings differ slightly, for example 4B-Thinking at 98.4 s per call against 95.5 s.
  - **New:** J7 (8B-Thinking) finished with 10/71 parse failures at 82.7 s per call. The Qwen accuracies were computed for the first time. Balanced accuracy on first edits (n = 30): 2B-Instruct 0.652, 2B-Thinking 0.366, 4B-Instruct 0.587, **4B-Thinking (the Stage A–C judge) 0.295**, 8B-Instruct 0.652, 8B-Thinking 0.696, against 0.792 for J1-pixel.
  - **Correction to the 12-07 entry:** "20–40× slower" holds for 4B (about 40×) and 8B (about 19×), but not for 2B (104.8 s against 14.7 s, about 7×). The correct range is 7–40×.
  - The same Run 1 also ran the E2 dev steps, the Gemini dev ratings (Vertex AI, `qna-asehgal9`) and `dev-gate`. Gate G2 passed on the lighting rule only. These outputs are post-deadline and exploratory under the 12-06 decision, and they are **not** in this commit. Any E3 run from here is a post-deadline follow-up and is not part of the submitted project.
- **2026-12-11: report updates allowed until 12-17, so E3 resumes. This commit is the Stage E freeze** (plan, E2 step 4). It is committed before the E3 draw.
  - E2 dev ran in Run 1 (above) on the old 40 tasks:
    - Florence-2-base boxed all 20 removal sources. Two boxes covered more than 50% of the image (`removal_0548_0` hard drive, `removal_0808_1` train), so those tasks are `unsupported_repair`. That leaves 36 BAGEL crop edits (2 margins), 72 pasted variants (2 feathers) and 40 gamma variants.
    - Gemini dev ratings: 152 cards, 445 calls ok and 11 failed; 10 cards have fewer than 3 valid runs. These are tuning notes only, under the 12-06 "exploratory only" decision.
  - **Gate G2: passed on the lighting rule.** Gamma repair succeeded on 16 lighting tasks against 10 for the first edit (+6; the rule needs at least +3). The removal rule failed: 2 crop-edit successes against 0 first-edit successes, where the rule needs at least 6 of 20.
  - **Frozen in `final/stage_e/config.json`:**
    - J\* = `J1-pixel`, with thresholds fit on the 71 human-rated + 152 Gemini-rated dev candidates;
    - removal setting `m50_f05` (margin 0.5, feather 0.05);
    - gamma 1.3 up, 0.87 down;
    - grounding Florence-2-base;
    - 30 tasks per category;
    - rater `gemini-3.1-pro-preview`, prompt g2.
  - **Rater backend:** the code now takes the Vertex project from `GOOGLE_CLOUD_PROJECT` (`stage_e_common.gemini_client`), and every call logs its backend. The model ID and prompt are unchanged; only the billing project changed, from `cs771-513220` to `qna-asehgal9`. The scripts in this commit are byte-identical to the copies that ran on the VM.
  - Files: `config.json`, `cards_dev.csv`, `gemini_ratings_dev.csv`, `gemini_calls_dev.jsonl`, `gemini_calls_probe.jsonl` and `stage_e_calls.jsonl` (E2 tool calls) in `outputs/stage_e_artifacts/`.
- **2026-12-12: E3 draw and source-only screen, committed before any E3 model call.**
  - `draw` (seed 2027) excluded every task in `final/screening_*.csv` and every source in `final/manifest.csv`, giving 113 worksheet rows.
  - `screen` used `gemini-3.1-pro-preview` via Vertex (`qna-asehgal9`), looking at the source image only, under the Stage A criteria: 60 accepted, 35 rejected, no failed answers. Most rejections were removals that would need a large unseen region generated.
  - Manifest: **30 removal + 30 lighting**, 60 unique sources, none shared with the old 40 tasks. Files: `final/stage_e/screening_worksheet.csv`, `screening_decisions.csv`, `screening_log.csv`, `manifest.csv`.
  - The optional J5 secondary run is not implemented in `stage_e_run.py` and is dropped, as the schedule allowed. The human spot check is not run, per the 12-06 decision.
  - Next: `test --stage all` (edits, grounding, repair, J\* judge, assembly, cards), then Gemini test ratings, then `test --stage analyze`. Every E3 number is exploratory and rated by a model that failed validation V.
- **2026-12-12: E3 test run (Run 2) completed in one pass.**
  - Started at about 07:00 UTC on the same VM, from the commit above, with `config.json` unchanged. The chain was `test --stage all`, then `gemini_rater.py --tag test`, then `test --stage analyze`. It finished and powered the VM off at 08:38 UTC (`guestTerminate`, not a preemption). There were no tracebacks in `run2.log`, and every BAGEL, Florence and repair job reported `ok`.
  - Outputs: 240 condition rows (60 tasks × 4 conditions) and 178 test cards.
  - Gemini test ratings: 534 calls, 518 ok and 16 failed. 16 cards have fewer than 3 valid runs.
  - **Results (rated by Gemini, exploratory only; the rater failed validation V):**

    | Condition | Removal | Lighting | All | Mean actions |
    | --- | --- | --- | --- | --- |
    | one_shot | 0/30 | 12/30 | 12/60 | 1.0 |
    | two_sample | 0/30 | 13/30 | 13/60 | 2.0 |
    | repair_always | 8/30 | 16/30 | 24/60 | 1.97 |
    | editagentlite_v2 | 8/30 | 15/30 | 23/60 | 1.63 |
    | oracle (best of first, second and repair) | 8/30 | 21/30 | 29/60 | — |

  - Paired tests (sign test; Holm across H2 and H3):

    | Test | Comparison | W/L/T | p | Holm p |
    | --- | --- | --- | --- | --- |
    | H1 | v2 vs one_shot | 11/0/49 | 0.001 | — |
    | H2 | v2 vs two_sample | 11/1/48 | 0.0063 | 0.0126 |
    | H3 | v2 vs repair_always | 4/5/51 | 1.0 | 1.0 |
    | Extra | repair_always vs one_shot | 16/4/40 | 0.0118 | — |

  - Reading:
    - Under the Gemini rater, v2 beats one-shot and best-of-two.
    - It does not beat always repairing, but it uses fewer actions (1.63 vs 1.97).
    - The removal gain comes entirely from the crop-edit repair (0 → 8). Gate G2 had failed this rule on dev (2 vs 0).
  - None of these numbers is human-rated. They may be reported only with that label.
  - Files in `outputs/stage_e_artifacts/`: `judge_test.json`, `conditions_test.csv`, `cards_test.csv`, `gemini_ratings_test.csv`, `gemini_calls_test.jsonl`, `results_stage_e.json`, `results_stage_e.md`, and `stage_e_calls.jsonl` (updated). The edited images in `outputs/stage_e_test/` are not committed.
