# EditAgentLite

**Can a small vision–language model make image editing better by checking an edit and repairing it once, within a budget of two editing actions?**

EditAgentLite is a three-person course project. A small judge model looks at a first edit, names what went wrong, and makes one targeted repair. We tested this "check, then repair once" loop against one-shot editing and against simply sampling twice. We used a frozen, pre-registered set of tasks, and three people rated every output blind.

**Answer: not with today's small models.** On 30 held-out tasks, full successes were **7/30 for one-shot, 6/30 for two-sample and 6/30 for EditAgentLite**, and no repair turned a failed edit into a success. The loop did what it was designed to do on several tasks. Its results were limited by an unreliable judge and by an editor that changes the whole image. The sections below follow the project from motivation to conclusion.

| | |
| --- | --- |
| 📄 Report | [`final/report/report.pdf`](final/report/report.pdf) |
| 📊 Full results | [`final/results_section.md`](final/results_section.md), [`results_final.json`](outputs/final_artifacts/results_final.json) |
| 🎬 Demo | [`final/demo/demo.html`](final/demo/demo.html) (self-contained; open it in a browser) |
| 🧪 Pre-registered protocol | [`FINAL_EXPERIMENT_PLAN.md`](FINAL_EXPERIMENT_PLAN.md) |
| 🧾 Run records | [`final/stage_b_record.md`](final/stage_b_record.md), [`final/prompt_log.md`](final/prompt_log.md), [`final/environment.md`](final/environment.md) |
| 🔬 Midterm pilot | [`RESULTS_REPORT.md`](RESULTS_REPORT.md) |

**Team:** Akshat Singhal, Ashvin Sehgal, Shubhangi Katariyar

---

## 1. Motivation

Instruction-based image editors are good at the *main* part of a request and unreliable about everything else. Ask one to remove a bottle from a counter, and it usually does. But it may also remove the can next to it, smooth the countertop, or shift the framing. Ask it to brighten a photo, and it may overdo it until the sky turns white.

Recent **agentic editors** such as [EditAgent](https://arxiv.org/abs/2610.39664) handle this the way a person would. They look at the result, decide what's wrong, and try again, often routing to different tools and ranking many candidates with a vision–language model (VLM). This works, but it costs many model calls per image.

We wanted to know whether the core idea still pays off **when it is made as cheap as possible**: one small judge, one first edit and at most one repair. If a 4-billion-parameter VLM can spot what went wrong and fix it with a single targeted retry, agentic editing becomes affordable on one modest GPU.

## 2. Problem

> **With at most two editing actions per task, does failure-specific repair improve edit success over (a) a single edit and (b) two independent edits, while using fewer than two actions on average?**

Two things make this a fair test rather than a demo:

- **The baseline gets the same budget.** The obvious alternative to "check and repair" is "sample twice and let the same VLM pick". If EditAgentLite wins, the gain must come from the *diagnosis and targeted repair*, not just from having a second image to choose from.
- **Success is judged by people, not by the agent.** A VLM grading its own pipeline is circular. Every output is rated blind by three humans on three questions:
  - Was the requested change done?
  - Was everything else preserved?
  - Is the result usable as-is?

  A **full success** needs all three.

We studied two common edit types that stress different parts of the system:
- **Object removal**, which needs a learned generative editor.
- **Global lighting changes**, which a cheap deterministic tool can do but where the right *amount* matters.

## 3. Proposed solution: EditAgentLite

```mermaid
flowchart LR
    S[Source image + instruction] --> E1[First edit]
    E1 --> C{Qwen check}
    C -- pass --> O1[Output first edit<br/>1 action]
    C -- "failure label +<br/>repair proposal" --> R[One repair,<br/>from the source]
    R --> P{Qwen compare<br/>first vs repair}
    P --> O2[Output the better one<br/>2 actions]
```

1. **First edit.** Removal goes to **BAGEL-7B-MoT**, a learned editor (NF4, 30 timesteps, fixed settings). Lighting goes to a **Pillow brightness tool** (×1.25 to brighten, ×0.80 to dim).
2. **Check.** **Qwen3-VL-4B-Thinking** compares the source and the edit. It returns `pass`, or one of the failure labels `incomplete_edit`, `wrong_target`, `unwanted_change`, `wrong_strength`, `artifact` or `uncertain`, together with a repair proposal.
3. **Stop early.** If the check passes, the task ends after **one** action. This is where EditAgentLite saves cost compared with two-sample.
4. **One targeted repair,** always from the original source, never stacked on a bad edit:
   - **Removal:** BAGEL runs again with Qwen's **rewritten instruction**, for example "remove the hand soap bottle, keep the blue can and all other objects".
   - **Lighting:** the tool runs again with Qwen's **new brightness factor**. The factor is validated: it must point the right way, be between 0.5 and 2.0, and differ from the first factor.
5. **Pick.** Qwen compares the first edit with the repair and returns the better one. The order in which the two images are shown is set by a seeded coin flip, so the position can't bias the choice.

**Controlled design choices.** The repair and the two-sample baseline's second sample use the *same* BAGEL seed (2027). On removal, the only difference between them is Qwen's rewritten instruction, so any gain can be credited to the diagnosis. Every model call is logged with its model revision, prompt version, timing, GPU memory and status.

## 4. How we tested it

### 4.1 Midterm pilot (8 tasks): what it taught us

The pilot ([`RESULTS_REPORT.md`](RESULTS_REPORT.md)) connected the models end to end on one L4 GPU. Half of the 8 first edits were full successes, and one of the two repairs fixed a lighting edit:

<p align="center"><img src="outputs/pilot_artifacts/representative.png" width="85%" alt="Pilot: lighting_0093_0 source, first edit and repair"><br><em>Pilot: a brightness repair that turned a failed first edit into a full success (<code>lighting_0093_0</code>).</em></p>

But the judge was the weak link. Qwen's labels **just followed the edit type**: it passed all 4 removals and flagged all 4 lighting edits, and it matched the human verdict on only 4 of 8. Eight tasks also can't support a comparison. The final experiment was designed to fix both problems:
- a larger frozen task set
- a same-budget baseline
- prompt tuning on separate development tasks
- blind three-rater evaluation

### 4.2 Final experiment (pre-registered)

The whole protocol was frozen in [`FINAL_EXPERIMENT_PLAN.md`](FINAL_EXPERIMENT_PLAN.md) before any model output existed.

| Step | What we did |
| --- | --- |
| **Tasks** | 40 atomic instructions from [Complex-Edit](https://huggingface.co/datasets/UCSC-VLAA/Complex-Edit) (real-image test split): 20 removal and 20 lighting. Sampled with seed 2026 and screened on source images only: 61 screened, 21 rejected, the 8 pilot images excluded. Split 5 + 5 **dev** and 15 + 15 **test**. See [`final/manifest.csv`](final/manifest.csv). |
| **Conditions** | The same 30 test tasks, with a shared first edit. **One-shot** outputs the first edit. **Two-sample** adds an independent second sample (BAGEL seed 2027; lighting ×1.45 or ×0.65) and lets Qwen compare pick one. **EditAgentLite** runs the loop above. |
| **Prompt tuning** | On the 10 dev tasks only, up to 3 prompt versions, with a target of 7/10 agreement with reference verdicts. **v1: 2/10**, the pilot's bias again. **v2: 5/10**, after adding explicit checks for collateral changes, a brightness threshold and a fixed compare procedure. The target was missed, and v2 was frozen as the better version, as the plan's fallback allows ([`final/prompt_log.md`](final/prompt_log.md)). |
| **Test run** | The 30 test tasks were run once with v2 on one NVIDIA L4 (GCP Spot VM), with no execution failures. 90 condition outputs came to **71 unique images**: 30 first edits, 30 second samples and 11 repairs. |
| **Blind rating** | All three team members rated all 71 images independently, on shuffled cards showing the source, the instruction and one candidate, with no condition shown. Each component is the majority of 3 votes. **Full success** = all three components yes. |
| **Analysis** | [`scripts/analyze_final.py`](scripts/analyze_final.py) computes every number from the frozen logs and forms. The headline numbers were recomputed independently from the raw votes and match. |

## 5. Results

### 5.1 Headline: the loop did not beat one-shot

| Condition | Removal | Lighting | **All** | Edit actions / task | Qwen calls / task | Seconds / task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| One-shot | 0/15 | 7/15 | **7/30** | 1.00 | 0.00 | 25.5 |
| Two-sample | 0/15 | 6/15 | **6/30** | 2.00 | 1.00 | 150.5 |
| EditAgentLite | 0/15 | 6/15 | **6/30** | 1.37 | 1.37 | 148.3 |

<p align="center">
  <img src="final/report/figures/fig_success_by_condition.png" width="48%" alt="Full successes by condition and edit type">
  <img src="final/report/figures/fig_quality_cost.png" width="48%" alt="Full successes versus mean editing actions">
</p>

- **Quality:** 7, 6 and 6 out of 30. Per task, EditAgentLite won 1, tied 28 and lost 1 against one-shot. Against two-sample it won 2, tied 27 and lost 1.
- **Cost:** EditAgentLite **met its budget goal**: 1.37 actions per task against 2.00 for two-sample. It used one action on 19 of the 30 tasks: Qwen passed 12, and on the other 7 the check was unreadable or the repair proposal invalid, so the first edit stood. Both two-action methods took about **6×** one-shot's wall-clock time, almost all of it in Qwen calls (about 6,700 s of the test run, against about 1,000 s of extra editing).
- **No headroom from sampling:** a perfect selector picking between the first edit and the second sample would also reach only 7/30. The second sample never rescued a failed first edit.

### 5.2 Where it worked: the best results

All 13 full successes were lighting edits, covering 7 of the 15 lighting tasks. These four cases show the loop at its best, and the best removal attempt.

<p align="center"><img src="final/report/figures/fig_best_results.png" width="95%" alt="Best results: early stop, kept the good first edit, successful repair, best removal attempt"></p>

| Row | Why it matters |
| --- | --- |
| **(a)** `lighting_0001_6` | **The cheap path working as intended.** Qwen correctly passed a good first edit, so EditAgentLite stopped after one action. The stronger second sample was rated unusable (1/1/0), so a second action would have bought nothing. |
| **(b)** `lighting_0273_1` | **EditAgentLite beat two-sample.** Both methods had the same good first edit. Two-sample's compare picked the brighter second sample, which raters marked unusable. EditAgentLite repaired, compared, and **kept the good first edit**. This is one of its two wins over two-sample. |
| **(c)** `lighting_0096_4` | **A repair that held up.** Qwen asked for a brighter edit (×1.5), and the repair was still rated a full success (2 of 3 raters on usability). Here the extra action was harmless but unnecessary. |
| **(d)** `removal_1392_2` | **The best any method did on removal.** The soap bottle is gone and the image is clean (usability 1), but BAGEL also removed the blue can and the purple item. Qwen spotted this (`unwanted_change`) and asked BAGEL to "keep the blue can and all other objects". The repair (1/0/0) did no better. |

The demo ([`final/demo/demo.html`](final/demo/demo.html)) steps through the loop's clearest diagnosis. The task is `removal_0249_3`, *"Remove the human figure present near the animals."*

<table align="center">
<tr>
<td align="center"><img src="final/demo/panels/source.png" width="250" alt="Source"><br><b>Source</b></td>
<td align="center"><img src="final/demo/panels/first.png" width="250" alt="First edit"><br><b>First edit</b> (BAGEL, 50.7 s)<br>Qwen: <code>artifact</code>, "blurring and smoothing in the background and dirt path"</td>
<td align="center"><img src="final/demo/panels/repair.png" width="250" alt="Repair"><br><b>Repair</b> (rewritten instruction, 49.3 s)<br>Qwen compare picks it</td>
</tr>
</table>

The diagnosis was right, and the repair removed the smearing: raters moved usability from 0 to 1. It is still not a full success, because the scene was regenerated. That pattern explains most of the results that follow.

### 5.3 Why it didn't win overall

**1. The editor set the ceiling on removal.** All 35 removal images, across every condition, removed the object, but **none preserved the rest of the scene**. BAGEL regenerates the whole frame, so the output comes back smoothed, shifted, or with other objects changed. When no candidate is a success, no check or selection step can produce one. Removal scored 0/15 everywhere.

**2. Lighting came down to usability.** Every lighting image did the change and preserved the scene. Whether it succeeded depended only on whether the brightness level looked right.

**3. The judge was unreliable.** On the 24 first-edit checks that could be read, Qwen agreed with the humans on only 9:

| Qwen check vs humans (first edits) | True accept | False accept | True reject | False reject | Unparseable |
| --- | ---: | ---: | ---: | ---: | ---: |
| Removal | 0 | 4 | 5 | 0 | 6 |
| Lighting | 2 | 6 | 2 | 5 | 0 |

- **False acceptances** stop the loop on bad edits.
- **False rejections** send good edits into repair, which can only waste an action or make things worse.

**4. Repair didn't rescue failures.** 11 of the 12 flagged tasks were repaired (one lighting proposal was invalid). **0/11 repairs turned a failure into a success, and 2/11 made a successful lighting edit worse.**

**5. The judge sometimes produced no answer.** Under greedy decoding, Qwen3-VL-4B-Thinking sometimes repeated itself until it ran out of tokens. 6/30 checks (all removal) and 8/41 compares stayed unreadable, even after a retry with twice the token budget. By the frozen rule the first edit stood, so on 6 of the 15 removal tasks EditAgentLite was effectively one-shot.

The failure cases, side by side:

<p align="center"><img src="final/report/figures/fig_case_gallery.png" width="95%" alt="Failure analysis gallery"></p>

| Row | What went wrong |
| --- | --- |
| (a) `lighting_0537_0` | Nothing. A clean dimming success, for reference. |
| (b) `lighting_0177_3` | **Repair hurt.** Qwen falsely rejected a successful edit, and the brighter repair won the compare and failed on usability. This is EditAgentLite's one loss to one-shot. |
| (c) `removal_0314_0` | **False acceptance.** The partition is gone, but the scene isn't preserved in either sample. |
| (d) `lighting_1447_0` | **False rejection** with no harm done: the repair was also good, so the only cost was time. |
| (e) `removal_0249_3` | The demo case: a correct diagnosis and a better image, but still a failure. |

### 5.4 Can we trust the ratings?

Yes. All three raters agreed on almost every image:

| Component | Unanimous | Fleiss κ |
| --- | ---: | ---: |
| Requested change | 70/71 | −0.005 |
| Preservation | 69/71 | 0.962 |
| Usability | 65/71 | 0.825 |
| Full success | 67/71 | 0.874 |

The κ of −0.005 for requested change is a known artefact of near-unanimous data: 212 of 213 votes were "yes". The 70/71 unanimity is the meaningful figure there.

### 5.5 Follow-up (Stage E, after submission; exploratory)

After the main experiment we ran a follow-up study (Stage E) that tested smaller judges, targeted repair tools and an automated rater. **It does not change any result above**, which are human-rated and final. The plan, every deviation and the full run log are in [`final/stage_e/STAGE_E_PLAN.md`](final/stage_e/STAGE_E_PLAN.md). Results are in [`outputs/stage_e_artifacts/`](outputs/stage_e_artifacts/).

**Judge-size study (E1)**, on the same 71 human-rated candidates ([`judge_study.md`](outputs/stage_e_artifacts/judge_study.md)):
- A model-free brightness/clipping check reached **0.79** balanced accuracy on first edits. This rests on lighting alone, since no removal candidate succeeded.
- No Qwen3-VL judge from 2B to 8B beat it. The best was 8B-Thinking at 0.70.
- The sub-1B VLMs (SmolVLM-256M and -500M) gave no readable verdict on 71/71 and 70/71 candidates.
- The "Thinking" Qwen judges were **7–40× slower** than the "Instruct" ones of the same size (e.g. 4B: 98 s against 2.4 s per call) and failed to parse more often.

**Automated rater (V):** Gemini 3.1 Pro matched the human consensus on 64/71 candidates (κ 0.68). It **failed** our pre-set validation, because it accepted 4 edits the human raters rejected, against a limit of 3.

**Fresh 60-task run (E3).** These are new tasks (seed 2027) with none shared with the main experiment. The loop used the pixel check as its judge plus two repair tools: crop-and-re-edit for removal and gamma correction for lighting. **Gemini rated every result, not humans, and Gemini failed validation V, so these numbers are exploratory only.**

| Condition (Gemini-rated) | Removal | Lighting | All | Edit actions / task |
| --- | ---: | ---: | ---: | ---: |
| One-shot | 0/30 | 12/30 | 12/60 | 1.00 |
| Two-sample | 0/30 | 13/30 | 13/60 | 2.00 |
| Always repair | 8/30 | 16/30 | 24/60 | 1.97 |
| EditAgentLite v2 | 8/30 | 15/30 | 23/60 | 1.63 |

Per task, v2 won 11, lost 0 and tied 49 against one-shot (sign test p = 0.001). Against two-sample it won 11 and lost 1 (Holm p = 0.013). It did not beat always repairing (4 wins, 5 losses), but it used fewer actions. The removal gain comes entirely from the crop repair, which edits only the object's region. That is consistent with the editor diagnosis in Conclusion 3, but it still needs human ratings to confirm.

## 6. Conclusions

1. **The idea is sound in structure, but the components aren't ready.** EditAgentLite stayed within budget (1.37 actions per task) and did the right thing on several tasks: it stopped early on good edits, kept a good edit when two-sample picked a bad one, and diagnosed real artifacts. But it did not improve success: 6/30 against one-shot's 7/30.
2. **A small judge is the bottleneck.** Qwen3-VL-4B-Thinking agreed with humans on 9 of 24 readable checks. It erred in both directions and sometimes gave no readable answer at all. Prompt tuning lifted dev agreement from 2/10 to 5/10, not to the 7/10 target. An agent loop can't be better than its judge.
3. **The editor sets the ceiling.** For removal, BAGEL's whole-frame regeneration broke preservation on every image. No selection or instruction rewrite fixed that, and the oracle bound shows there was nothing better to select.
4. **What would make the idea work:**
   - an editor that leaves unedited regions untouched, such as mask-based inpainting for removal
   - a stronger or better-calibrated judge
   - decoding that cannot loop

   Each is a separate experiment from the one reported here.

### Limitations

- **Small sample, counts only.** n = 30 (15 per edit type), and the differences are one task. We make no significance claims. The result is *no measurable benefit*, not proof that there is none.
- **Raters were not naive.** They are the authors and knew the pipeline existed, although the cards hid the condition.
- **Some reference work was AI-written.** The dev reference verdicts and the source-image task screen were written by Claude (an AI assistant) on Akshat's behalf and were not reviewed by the team. They guided tuning and task selection only and are not results.
- **Deviations from the plan, all disclosed in [`final/stage_b_record.md`](final/stage_b_record.md):**
  - Stage B was run by Claude from Akshat's account.
  - 2 of the 3 allowed prompt versions were tried.
  - A scoring bug was fixed after prompt selection; the selection is unchanged.
  - The prompts were committed after the test run, with evidence that they were unchanged.
- **Scope.** Two edit types, one editor per type, one 4B judge and a single repair round.

## 7. Repository layout

```text
README.md                    this overview
FINAL_EXPERIMENT_PLAN.md     pre-registered protocol and staged runbook (how to run: §8)
RESULTS_REPORT.md            midterm pilot report (separate, earlier result)
final/
  manifest.csv, screening_*  the 40 frozen tasks and how they were chosen
  prompts/                   v1.json, v2.json, ACTIVE (= v2)
  prompt_log.md              prompt-tuning experiments (+ dev_agreement.md, dev_verdicts.csv)
  environment.md             GPU host, versions, model revisions, timings
  stage_b_record.md          test-run record, checksums, deviations
  results_section.md         full results write-up
  report/                    report.tex, report.pdf, figures/, REVIEW_NOTES.md
  demo/                      demo.html and narration
scripts/
  setup_vm.sh, download_models.py              environment
  prepare_final.py                             task sampling and freeze
  final_run.py, final_*_worker.py              three-condition pipeline
  final_dev_agreement.py                       prompt-tuning agreement
  prepare_final_ratings.py, analyze_final.py   blind rating packet; every reported number
  make_case_gallery.py, make_report_figures.py, make_demo.py
outputs/final_artifacts/     call log, conditions, checksums, ratings, results, figures
outputs/pilot_artifacts/     midterm pilot logs, ratings and figures
```

Model weights, dataset images and the full set of generated images are not in git. The generated images are on the team drive (`final_outputs.tgz`, with sha256). The private rating key is never committed. `final_ratings.csv` already records each vote's task and stage.

## 8. Reproducing

- **Check the headline numbers from committed files alone.** In `outputs/final_artifacts/final_ratings.csv`, take the majority of the 3 votes per component. A candidate is a full success when all three components pass. Then use `conditions_test_v2.csv` to see which candidate each condition selected.
- **Re-run the full analysis** on a laptop. It needs `final_outputs.tgz` extracted at the repo root and the private rating key:
  ```bash
  pip install matplotlib && python3 scripts/analyze_final.py
  ```
- **Regenerate the best-results figure:**
  ```bash
  python3 scripts/make_case_gallery.py --out final/report/figures/fig_best_results.png \
    --case "lighting_0001_6:second:(a) Qwen passed it; EditAgentLite stopped after 1 action" \
    --case "lighting_0273_1:second:(b) EditAgentLite kept the good first edit" \
    --case "lighting_0096_4:repair:(c) First edit and repair both succeed" \
    --case "removal_1392_2:second:(d) Best removal attempt, still not a success"
  ```
- **Re-run the pipeline** on a GPU with ≥ 24 GB:
  1. Run `scripts/setup_vm.sh` and `scripts/download_models.py`.
  2. Run `scripts/final_run.py --split test --stage all`.

  Seeds, factors, prompts and model revisions are all pinned. See [`FINAL_EXPERIMENT_PLAN.md` §8](FINAL_EXPERIMENT_PLAN.md#8-how-to-run).
- **Test the plumbing without models:** set `EDITAGENTLITE_FAKE_MODELS=1` and use an output `--name` that contains `fake`.

## 9. Data, licence and related work

Task images come from [Complex-Edit](https://huggingface.co/datasets/UCSC-VLAA/Complex-Edit) (CC BY-NC 4.0) and are used for non-commercial course research. The repository stores task IDs and selection rules, not the dataset. The example images above are derived from Complex-Edit sources and fall under the same licence.

- [EditAgent: Rethinking Agentic Image Editing](https://arxiv.org/abs/2610.39664): tool routing, verification and retries at a much larger budget. We do not reproduce it.
- [Complex-Edit](https://arxiv.org/abs/2504.13143) · [BAGEL](https://arxiv.org/abs/2505.14683) ([code](https://github.com/ByteDance-Seed/Bagel)) · [Qwen3-VL](https://arxiv.org/abs/2511.21631)
