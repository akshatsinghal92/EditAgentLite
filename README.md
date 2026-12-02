# EditAgentLite

**Does a small "check, then repair once" agent make image editing better under a tight budget?**

EditAgentLite is a three-person course project on budget-aware, feedback-driven image editing. A small vision–language model (Qwen3-VL-4B-Thinking) checks a first edit. If it finds a problem, it names the failure and makes **one** targeted repair, then picks the better image. We compared this loop with one-shot editing and with two independent samples on a frozen, pre-registered set of tasks, and three people rated the outputs blind.

**Result in one line:** on 30 held-out tasks the loop did **not** beat one-shot. Full successes were 7/30 for one-shot, 6/30 for two-sample and 6/30 for EditAgentLite. No repair turned a failed edit into a success. Most of the failure comes from the judge and from the editor, not from the loop's structure. Details below.

| | |
| --- | --- |
| 📄 Report | [`final/report/report.pdf`](final/report/report.pdf) |
| 📊 Results | [`final/results_section.md`](final/results_section.md), [`outputs/final_artifacts/results_final.json`](outputs/final_artifacts/results_final.json) |
| 🎬 Demo | [`final/demo/demo.html`](final/demo/demo.html), a single self-contained page; open it in a browser |
| 🧪 Protocol | [`FINAL_EXPERIMENT_PLAN.md`](FINAL_EXPERIMENT_PLAN.md), the pre-registered runbook |
| 🧾 Run record | [`final/stage_b_record.md`](final/stage_b_record.md), [`final/prompt_log.md`](final/prompt_log.md), [`final/environment.md`](final/environment.md) |
| 🔬 Midterm pilot | [`RESULTS_REPORT.md`](RESULTS_REPORT.md) |

**Team:** Akshat Singhal, Ashvin Sehgal, Shubhangi Katariyar

---

## 1. Motivation

Instruction-based image editors often get most of a request right and something else wrong: the object is removed but the background shifts, or the lighting changes too much. Agentic editors such as [EditAgent](https://arxiv.org/abs/2610.39664) address this with tool routing, verification and retries, at the cost of many model calls per image.

We study the cheap end of that spectrum:

> **With at most two editing actions, does failure-specific repair improve edit success over a single edit and over two independent edits, while using fewer than two actions on average?**

The fair baseline at the same budget is to **sample twice and let the same VLM pick**. Any gain from EditAgentLite therefore has to come from the *diagnosis and targeted repair*, not just from having a second candidate.

This is a small course study on a 40-task subset. It is not a reproduction of EditAgent or an official Complex-Edit benchmark score.

## 2. What we built

```mermaid
flowchart LR
    S[Source image + instruction] --> E1[First edit]
    E1 --> C{Qwen check}
    C -- pass --> O1[Output first edit]
    C -- "failure label + repair proposal" --> R[One repair from the source]
    R --> P{Qwen compare<br/>first vs repair}
    P --> O2[Output the better one]
```

| Component | Choice |
| --- | --- |
| Tasks | [Complex-Edit](https://huggingface.co/datasets/UCSC-VLAA/Complex-Edit) real-image test split, atomic instructions: **object removal** and **global lighting** |
| Learned editor (removal) | [BAGEL-7B-MoT](https://huggingface.co/ByteDance-Seed/BAGEL-7B-MoT), NF4, 30 timesteps, fixed settings |
| Cheap tool (lighting) | Pillow brightness. First edit ×1.25 for brighten, ×0.80 for dim |
| Judge / controller | [Qwen3-VL-4B-Thinking](https://huggingface.co/Qwen/Qwen3-VL-4B-Thinking), bf16, greedy decoding. Two jobs: **check** (label + repair proposal) and **compare** (pick the better of two) |
| Failure labels | `incomplete_edit`, `wrong_target`, `unwanted_change`, `wrong_strength`, `artifact`, `uncertain` |
| Repairs | Removal: BAGEL with Qwen's rewritten instruction. Lighting: the tool with Qwen's new brightness factor (validated: right direction, 0.5–2.0, different from the first) |
| Hardware | One NVIDIA L4 (24 GB) on a GCP `g2-standard-8` Spot VM |

### The three conditions (same tasks, shared first edit)

| Condition | What happens | Edit actions |
| --- | --- | --- |
| **One-shot** | First edit is the output | 1 |
| **Two-sample** | First edit + an independent second sample (BAGEL seed 2027; lighting ×1.45 or ×0.65) → Qwen compare picks one | 2 |
| **EditAgentLite** | First edit → Qwen check → stop if `pass`, otherwise one repair → Qwen compare (first vs repair) | 1 or 2 |

For removal, the repair and the second sample share BAGEL seed 2027. The only difference between them is Qwen's rewritten instruction, so any gain is attributable to the diagnosis. In both compare calls, the order of the two images is set by a seeded coin flip.

## 3. Experiments

### 3.1 Midterm pilot (8 tasks): what we learned

The pilot ([`RESULTS_REPORT.md`](RESULTS_REPORT.md)) connected the models end to end on one L4. It showed that Qwen's check, as first prompted, **just followed the edit type**: it passed all 4 removals and flagged all 4 lighting edits, and matched the human verdict on only 4/8. 4/8 first edits were full successes, and one of the two repairs fixed a lighting edit.

<p align="center"><img src="outputs/pilot_artifacts/representative.png" width="85%" alt="Pilot example: lighting_0093_0 source, first edit and repair"><br><em>Pilot: a lighting repair that turned a failed first edit into a full success (<code>lighting_0093_0</code>).</em></p>

These lessons shaped the final protocol:
- a larger frozen task set
- three conditions at the same budget
- prompt tuning on a separate dev split only
- blind ratings by all three team members

### 3.2 Final experiment (pre-registered)

Everything below was frozen in [`FINAL_EXPERIMENT_PLAN.md`](FINAL_EXPERIMENT_PLAN.md) before any model output existed.

1. **Task freeze:** 40 tasks, 20 removal and 20 lighting, sampled with seed 2026 and screened on the source images only: 61 screened by eye, 21 rejected, 8 pilot images excluded. Split: 5 + 5 dev and 15 + 15 test. See [`final/manifest.csv`](final/manifest.csv) and [`final/screening_log.csv`](final/screening_log.csv).
2. **Pipeline:** persistent BAGEL and Qwen workers, and resumable stages (`edits → check → repair → compare → assemble → freeze`). Every call is logged with its model revision, prompt version, timing, GPU memory and status ([`scripts/final_run.py`](scripts/final_run.py)).
3. **Prompt tuning on the 10 dev tasks only** (at most 3 versions, target 7/10 agreement with reference verdicts):

   | Prompt | Dev agreement | Note |
   | --- | --- | --- |
   | v1 | 2/10 | Passed every removal, called most lighting edits too weak (the pilot's bias again) |
   | **v2 (frozen)** | **5/10** | Explicit checks for collateral changes, a brightness threshold, a fixed compare procedure; 3/10 checks unparseable |

   The 7/10 target was **not** met. Per the plan's fallback, the best version was frozen. See [`final/prompt_log.md`](final/prompt_log.md).
4. **Test run:** the 30 test tasks were run once with v2, under all three conditions. The run had no execution failures. It made 90 condition outputs, of which **71 are unique images** (30 first edits, 30 second samples, 11 repairs).
5. **Blind human rating:** all three team members rated all 71 images independently, on shuffled cards showing the source, the instruction and one candidate, with no condition shown. Each image got three yes/no answers: **requested change** done, rest of the image **preserved**, result **usable**. Each answer takes the majority of 3 votes. **Full success** = all three are yes.
6. **Analysis:** [`scripts/analyze_final.py`](scripts/analyze_final.py) produces every reported number from the frozen logs and the forms. The headline numbers were also recomputed independently from the raw votes, and they match.

## 4. Results

### Main result: no condition is better

| Condition | Removal | Lighting | **All** | Edit actions / task | Qwen calls / task | Seconds / task |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| One-shot | 0/15 | 7/15 | **7/30** | 1.00 | 0.00 | 25.5 |
| Two-sample | 0/15 | 6/15 | **6/30** | 2.00 | 1.00 | 150.5 |
| EditAgentLite | 0/15 | 6/15 | **6/30** | 1.37 | 1.37 | 148.3 |

<p align="center">
  <img src="final/report/figures/fig_success_by_condition.png" width="48%" alt="Full successes by condition and edit type">
  <img src="final/report/figures/fig_quality_cost.png" width="48%" alt="Full successes vs mean editing actions">
</p>

- **Paired per task:** against one-shot, EditAgentLite won 1, tied 28 and lost 1. Against two-sample it won 2, tied 27 and lost 1.
- **Oracle bound:** if a perfect selector picked between the first edit and the second sample, two-sample would score 7/30, the same as one-shot. The second sample never rescued a failed first edit.
- **Cost:** EditAgentLite used fewer edit actions than two-sample (1.37 vs 2.00), but both took about 6× the wall-clock time of one-shot, mostly in Qwen calls.

### Why it failed: the components tell the story

- **Removal failed on preservation, every time.** Every removal image, in every condition, did remove the object. None preserved the rest of the scene, because BAGEL regenerates the whole frame and returns it smoothed, shifted, or with other objects changed. When no candidate is a success, no check or selection step can find one.
- **Lighting succeeded or failed on usability alone.** Every lighting image did the change and preserved the scene. Success depended only on whether the brightness level looked usable.
- **The judge was weak.** On the 24 first-edit checks that could be read, Qwen agreed with the humans on 9:

  | Qwen check vs humans (first edits) | True accept | False accept | True reject | False reject | Unparseable |
  | --- | ---: | ---: | ---: | ---: | ---: |
  | Removal | 0 | 4 | 5 | 0 | 6 |
  | Lighting | 2 | 6 | 2 | 5 | 0 |

  False rejections send good edits into repair, which is where the one loss to one-shot came from. False acceptances stop on bad edits.
- **Repair didn't help:** 11 repairs ran, from 12 flagged tasks. **0/11 turned a failure into a success, and 2/11 made a successful lighting edit worse.**
- **Reliability:** Qwen3-VL-4B-Thinking sometimes looped in its reasoning until it ran out of tokens. 6/30 checks (all removal) and 8/41 compares were unparseable even after a retry with twice the token budget. By the frozen rule, the first edit stood, so EditAgentLite behaved like one-shot on 6 of 15 removal tasks.

### Examples

Verdicts are the majority of 3 blind raters, written as requested change / preservation / usability (1 = yes). SUCCESS means all three.

<p align="center"><img src="final/report/figures/fig_case_gallery.png" width="95%" alt="Case gallery: success, repair hurt, Qwen false acceptance, Qwen false rejection, repair improved usability only"></p>

| Row | What it shows |
| --- | --- |
| (a) `lighting_0537_0` | A clean success. Qwen passed it and humans agreed. |
| (b) `lighting_0177_3` | **Repair hurt.** A successful first edit was flagged `incomplete_edit`, and the repair over-brightened it and was selected. This is EditAgentLite's one loss to one-shot. |
| (c) `removal_0314_0` | **Qwen false acceptance.** The partition is gone in both samples, but the scene isn't preserved. |
| (d) `lighting_1447_0` | **Qwen false rejection.** A good edit was flagged; the repair was also good, so the outcome is unchanged and only the cost went up. |
| (e) `removal_0249_3` | The loop working as designed: Qwen diagnosed `artifact` and the repair removed the smearing (usability 0 → 1). It is still a failure, because BAGEL changed the scene. |

### Demo: one task through the loop

[`final/demo/demo.html`](final/demo/demo.html) steps through `removal_0249_3`, row (e) above. The task: *"Remove the human figure present near the animals."*

<table align="center">
<tr>
<td align="center"><img src="final/demo/panels/source.png" width="260" alt="Source"><br><b>Source</b></td>
<td align="center"><img src="final/demo/panels/first.png" width="260" alt="First edit"><br><b>First edit</b> (BAGEL, 50.7 s)<br>Qwen: <code>artifact</code>, "blurring and smoothing in the background and dirt path"</td>
<td align="center"><img src="final/demo/panels/repair.png" width="260" alt="Repair"><br><b>Repair</b> (rewritten instruction, 49.3 s)<br>Qwen compare picks the repair</td>
</tr>
</table>

Raters agreed the repair is more usable, but no rater found the scene preserved. It is the best case the loop produced, and it still isn't a success.

### Rater agreement

| Component | Unanimous | Fleiss κ |
| --- | ---: | ---: |
| Requested change | 70/71 | −0.005 |
| Preservation | 69/71 | 0.962 |
| Usability | 65/71 | 0.825 |
| Full success | 67/71 | 0.874 |

The κ of −0.005 for requested change is the known artefact of near-unanimous data: 212 of 213 votes were "yes". The unanimity count is the meaningful figure there.

## 5. Conclusions

1. **Under a two-action budget, a small-VLM check-and-repair loop gave no measurable benefit** over one-shot editing or over sampling twice, and it cost about 6× the wall-clock time.
2. **The agent is only as good as its judge.** Qwen3-VL-4B-Thinking agreed with humans on 9 of 24 readable checks. It erred in both directions and sometimes produced no readable answer. Prompt tuning moved dev agreement from 2/10 to 5/10, not to the 7/10 target.
3. **The editor sets the ceiling.** For removal, BAGEL's whole-frame regeneration broke preservation on every image. Neither selection nor instruction rewriting fixed that, and the oracle bound confirms there was nothing to select.
4. **What would need to change for the idea to work:** an editor that preserves unedited regions (for example mask-based inpainting for removal), a stronger or better-calibrated judge, and decoding that can't loop. Each of these is a different experiment from the one we ran.

### Limitations

- **Small sample, counts only.** n = 30 (15 per edit type), so we make no significance claims. The results show no measurable benefit, not a proven absence of one.
- **Raters were not naive.** They are the authors and knew the pipeline existed, although the cards were blind to condition.
- **Dev verdicts and screening were done by an AI.** The dev reference verdicts and the source-image task screen were written by Claude (an AI assistant) on Akshat's behalf and were not reviewed by the team. They steered tuning and task selection only; they are not results.
- **Deviations from the plan, all disclosed:**
  - Stage B was run by Claude from Akshat's account.
  - Only 2 of the 3 allowed prompt versions were tried.
  - A scoring bug was fixed after prompt selection; the decision is unchanged.
  - The prompts were committed after the test run, with evidence they were unchanged.

  See [`final/stage_b_record.md`](final/stage_b_record.md).
- **Scope:** two edit types, one editor per type, one 4B judge, one repair round.

## 6. Repository layout

```text
README.md                    this file
FINAL_EXPERIMENT_PLAN.md     pre-registered protocol, staged three-person runbook, how to run (§8)
RESULTS_REPORT.md            midterm pilot report (separate, earlier result)
final/
  manifest.csv               the 40 frozen tasks (dev/test split)
  screening_*.csv            task screening decisions and exclusions
  prompts/                   v1.json, v2.json, ACTIVE (= v2)
  prompt_log.md              prompt-tuning experiments; dev_agreement.md, dev_verdicts.csv
  environment.md             GPU host, library versions, model revisions, timings
  stage_b_record.md          test-run record, checksums, deviations
  results_section.md         full results write-up
  report/                    report.tex, report.pdf, report-size figures, REVIEW_NOTES.md
  demo/                      demo.html (self-contained) and narration
  HANDOFF_*.md               stage-to-stage handoffs
scripts/
  setup_vm.sh, download_models.py       environment
  prepare_final.py                      task sampling and freeze
  final_run.py, final_*_worker.py       three-condition pipeline (BAGEL / Qwen workers)
  final_dev_agreement.py                prompt-tuning agreement
  prepare_final_ratings.py              blind rating packet
  analyze_final.py                      every reported number and figure
  make_case_gallery.py, make_report_figures.py, make_demo.py
outputs/final_artifacts/     calls.jsonl, conditions_*.csv, checksums, ratings, results_final.json, figures
outputs/pilot_artifacts/     midterm pilot logs, ratings and figures
```

Images, model weights and dataset files are not in git. The full set of generated images (`final_outputs.tgz`, with sha256) is on the team's shared drive. The private rating key is never committed. The per-vote file `final_ratings.csv` already carries each card's task and stage.

## 7. Reproducing

- **Check the headline numbers from committed files alone.** `outputs/final_artifacts/final_ratings.csv` has every vote with its task and stage, and `conditions_test_v2.csv` gives each condition's selected stage. Majority of 3 per component, then full success means all three are yes.
- **Re-run the full analysis** on a laptop with no GPU. It needs `final_outputs.tgz` from the team drive, extracted at the repo root, and the private rating key:
  ```bash
  pip install matplotlib
  python3 scripts/analyze_final.py
  ```
- **Re-run the pipeline** on a GPU with ≥ 24 GB:
  1. Run `scripts/setup_vm.sh` and `scripts/download_models.py`.
  2. Run `scripts/final_run.py --split test --stage all`.

  Seeds, factors, prompts and model revisions are all pinned. See [`FINAL_EXPERIMENT_PLAN.md` §8](FINAL_EXPERIMENT_PLAN.md#8-how-to-run) and [`final/environment.md`](final/environment.md).
- **Plumbing test without models:** set `EDITAGENTLITE_FAKE_MODELS=1` and use an output `--name` that contains `fake`.

## 8. Data and licence notes

Task images come from [Complex-Edit](https://huggingface.co/datasets/UCSC-VLAA/Complex-Edit) (CC BY-NC 4.0) and are used here for non-commercial course research. The repository stores task IDs and selection rules, not the dataset. The few example images shown above are derived from Complex-Edit sources and fall under the same licence.

## Related work

- [EditAgent: Rethinking Agentic Image Editing](https://arxiv.org/abs/2610.39664): tool routing, verification and retries at a much larger budget. We do not reproduce it.
- [Complex-Edit](https://arxiv.org/abs/2504.13143) · [BAGEL](https://arxiv.org/abs/2505.14683) ([code](https://github.com/ByteDance-Seed/Bagel)) · [Qwen3-VL](https://arxiv.org/abs/2511.21631)
