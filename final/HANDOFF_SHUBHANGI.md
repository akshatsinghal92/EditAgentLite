# Handoff to Shubhangi: Stage C2 (report draft) and the Stage D demo

Hi Shubhangi. This is everything you need to write the final report draft on your own. All the experiments, ratings and analysis are finished and frozen. No GPU, VM or model run is needed, and you don't need to run any code to write the report.

**Shared drive (all inputs):**
https://drive.google.com/drive/folders/1o3Nx9yBoqheQLsNDmtq3IFJe0s_BiIkg?usp=sharing

## TL;DR

You own:

1. **Stage C2:** draft the final report in the required course format: method, setup, results, limitations and next steps. Most of the results text is already written in `final/results_section.md`.
2. **Stage D (with everyone):** you are the reviewer for **the report as a whole**, and you build the **demo**: one task showing first edit → Qwen diagnosis → repair → final pick.

**Exit gate C2:** a complete draft report that Akshat and Ashvin can review.

**Two rules matter more than anything else:**

- **Report the counts exactly as computed.** Don't round them into stronger claims. Where counts are close, say "no difference". With n = 30, make no significance claims.
- **Don't change frozen files** (ratings, results, figures, outputs). If you find a problem, write it down, tell Ashvin or Akshat, and work around it in the text. Don't edit the numbers.

---

## 1. What has been done

| Stage | Who | What | Where |
| --- | --- | --- | --- |
| 0 | Ashvin | Midterm third rating; midterm numbers finalised | `RESULTS_REPORT.md`, PR #7 |
| A | Akshat | Environment, 40 frozen tasks (5 dev + 15 test per edit type), three-condition pipeline | `final/environment.md`, `final/manifest.csv`, PR #5 |
| B | Akshat (run by Claude) | Prompt tuning on dev (v1 → v2, v2 frozen); 30 test tasks run once under all three conditions | `final/stage_b_record.md`, `final/prompt_log.md`, PR #6 |
| C1 | Ashvin (all three of us rated) | 71 blind cards rated by 3 raters; analysis; figures; case gallery; results section | `final/results_section.md`, `outputs/final_artifacts/`, the `final-stage-c1` PR |

### The study in one paragraph

We tested whether a small agent loop improves image edits under a budget of at most two editing actions. The loop has Qwen3-VL-4B-Thinking check the first edit and, if it finds a problem, request one targeted repair. On 30 held-out Complex-Edit tasks (15 object removals with BAGEL-7B-MoT, 15 global lighting changes with a Pillow brightness tool), we compared three conditions:

- **One-shot:** the first edit only.
- **Two-sample:** a first edit plus an independent second sample. Qwen's compare picks one.
- **EditAgentLite:** first edit → Qwen check. If flagged: one repair → Qwen compare (first vs repair).

Three team members rated every unique candidate blind on three binary components: requested change, preservation and usability. Each component is the majority of 3 votes, and full success means all three components are 1.

### Headline results (from `results_final.json`)

| Condition | Removal | Lighting | All | Mean edit actions | Mean seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| One-shot | 0/15 | 7/15 | **7/30** | 1.00 | 25.5 |
| Two-sample | 0/15 | 6/15 | **6/30** | 2.00 | 150.5 |
| EditAgentLite | 0/15 | 6/15 | **6/30** | 1.37 | 148.3 |

- **No difference between conditions.** EditAgentLite vs one-shot is 1 win, 28 ties and 1 loss.
- **Removal failed on preservation every time.** BAGEL regenerates the whole frame, so the object is removed but the rest of the scene changes. No selection or repair step can recover from that.
- **Lighting succeeded or failed on usability alone.** Every lighting candidate made the change and preserved the scene.
- **Qwen is a weak judge.** Of the 24 checks that parsed, it agreed with humans on 9. It made 10 false acceptances and 5 false rejections. 6/30 checks and 8/41 compares were unreadable.
- **Repair never fixed a failed edit** (0 of 11) and made 2 good lighting edits worse. There is **no "repair helped" case**. Say this plainly. Don't borrow the midterm example.
- **The oracle bound (perfect pick of first or second sample) is 7/30,** the same as one-shot. A second sample never rescued a failed first edit.
- **Rater agreement is high:** κ is 0.96 for preservation, 0.83 for usability and 0.87 for full success. The κ for requested change is −0.005 only because 212 of 213 votes were "yes". Report its unanimity (70/71) instead. `results_section.md` already explains this.

**The honest framing:** a negative result. On this setup, verification and repair added cost without improving quality. The bottlenecks were the editor (removal) and the judge (Qwen), not the loop.

---

## 2. Files: what you need and where everything is

| File | Where | What it's for |
| --- | --- | --- |
| `final/results_section.md` | repo, `final-stage-c1` PR (on `main` once merged) | **Your main source for Results and Limitations.** About 1.5 pages, ready to paste in. |
| `fig_success_by_condition.png`, `fig_quality_vs_actions.png`, `fig_case_gallery.png` | repo `outputs/final_artifacts/`; drive `stage_c1_ashvin/stage_c1_results.zip` | Report figures |
| `results_tables.md`, `results_final.json` | same | Every reported number. Cite these, not your own recomputation. |
| `final_ratings.csv`, `final_ratings_consensus.csv` | same | Every individual vote and the majority per candidate |
| `final/stage_b_record.md` | repo | Run timeline, pipeline behaviour, reliability, **deviations from the plan** (needed for Limitations) |
| `final/environment.md` | repo | Hardware, software and model versions (for Setup) |
| `FINAL_EXPERIMENT_PLAN.md` §2 and §4 | repo | Frozen protocol and the rating rubric (for Method and Setup) |
| `README.md` | repo | Research question and motivation (for the Introduction) |
| `final/prompts/v2.json`, `final/prompt_log.md` | repo | The frozen Qwen prompts and how they were tuned |
| `RESULTS_REPORT.md` | repo | The **midterm pilot**. It's a separate, earlier result. Mention it only as prior work, and never mix its numbers into the final counts. |
| `stage_b_handoff.zip` → `final_outputs.tgz` | drive | All test images and Qwen records. You need it **only for the demo**. |
| `rating_key_PRIVATE.csv` | **not in the repo or on the drive**; Ashvin and Akshat hold it | You don't need it. `final_ratings.csv` already joins every vote to its task and stage. Only rerunning `scripts/analyze_final.py` needs it. |

---

## 3. Your steps

### Step 0: set up (5 min)

```bash
git clone https://github.com/akshatsinghal92/EditAgentLite.git   # or: git pull
cd EditAgentLite
git checkout main && git pull        # use `git checkout final-stage-c1` if that PR is not merged yet
```

Download `stage_c1_ashvin/stage_c1_results.zip` from the drive and check it:

```bash
shasum -a 256 -c stage_c1_results.zip.sha256     # must say OK
```

### Step 1: read in this order (about 1 h)

1. `README.md`: the question and the scope.
2. `final/results_section.md`: what we found.
3. `final/stage_b_record.md`: what was run, and every deviation.
4. `FINAL_EXPERIMENT_PLAN.md` §2 (protocol) and §4 (rubric).
5. Look at the three figures, especially `fig_case_gallery.png`.

### Step 2: draft the report

Use the required course format (page limit, template, citation style). The plan asks for these parts:

| Section | Source | Notes |
| --- | --- | --- |
| Introduction / question | `README.md` | Budget-aware editing; at most two editing actions; does failure-specific repair beat one-shot and two samples? |
| Method | `README.md` Workflow, `FINAL_EXPERIMENT_PLAN.md` §2, `final/prompts/v2.json` | The three conditions; BAGEL for removal, Pillow tool for lighting, Qwen check/compare; one repair maximum; the parse-failure rule (first edit kept) |
| Setup | `FINAL_EXPERIMENT_PLAN.md` §2 and §4, `final/environment.md`, `final/stage_b_record.md` | 40 tasks from Complex-Edit `test/real` (atomic instructions), 10 dev / 30 test, prompt v2 frozen on dev before test, 71 blind cards, 3 raters, majority vote |
| Results | `final/results_section.md`, figures | Paste and trim. Keep the numbers exactly as they are. |
| Limitations | `final/results_section.md` § Limitations, `final/stage_b_record.md` § Deviations | **Must include:** n = 30 and counts only; Qwen's judge accuracy (dev 5/10, below the 7/10 target); dev tuning verdicts written by Claude, not a team member; raters knew the pipeline existed (cards were blind to condition); the other deviations. |
| Next steps | your judgement, grounded in the results | For example: an editor that preserves unmasked regions (mask-guided removal); a stronger or calibrated judge; sampling settings that stop Qwen's repetition loops; a larger test set. |

Writing tips:

- Say "no difference" for 7 vs 6 vs 6. Don't say "slightly better" or "slightly worse".
- Report κ together with unanimity, especially for requested change.
- Don't present repair as working. The final data has 0/11 repairs turning a failure into a success.
- Credit work as it happened: Stage B was run by Claude from Akshat's account (see `stage_b_record.md`, deviation 1).

### Step 3: hand the draft to the team (exit gate C2)

Put the draft wherever the team agreed to keep it (shared drive or Overleaf). If you also write it in the repo, use a branch `final-stage-c2` and open a PR. Tell Akshat and Ashvin it's ready for Stage D.

---

## 4. Stage D: review, demo, submit (everyone)

Each person checks the claims they know best:

| Who | Checks |
| --- | --- |
| Akshat | Setup and cost numbers; run log, execution and parse failures |
| Ashvin | Ratings and analysis |
| **Shubhangi** | **The report as a whole**: flow, wording, page limit, citations, authors, figure legibility |

### The demo (yours)

Show one task going through the loop: first edit → Qwen diagnosis → repair → final pick. The images and Qwen records are in `final_outputs.tgz`. Extract it from the repo root (`tar xzf final_outputs.tgz`), which recreates `outputs/final/`. Download the source images for the test tasks, which are not in the tarball:

```bash
python3 scripts/c1_preflight.py --download
```

The script reports a missing key, but that doesn't matter here; it still downloads the sources.

Per task:

| Step | File |
| --- | --- |
| Source image | `source_path` in `final/manifest.csv` (for example `data/complex_edit/real/images/0808.png`) |
| First edit | `outputs/final/<task_id>/first/edited.png` |
| Qwen diagnosis | `outputs/final/<task_id>/v2/qwen/check.json` (`decision.label`, `observed_error`, `repair_instruction`) |
| Repair | `outputs/final/<task_id>/v2/repair/edited.png` |
| Final pick | `outputs/final/<task_id>/v2/qwen/compare_agent.json` (`selected_stage`) |

Suggested demo task: **`removal_0249_3`** ("Remove the human figure present near the animals"). Qwen correctly labels the first edit `artifact` ("blurring and smoothing in the background and dirt path"), asks BAGEL for a repair, and the compare picks the cleaner repair. Be honest in the narration: humans still rated it a failure, because the repair didn't preserve the scene. If you'd rather show a mistake, `lighting_0177_3` shows Qwen sending a good edit into a repair that made it worse. Both are already in `fig_case_gallery.png`.

---

## 5. If something goes wrong

| Problem | What to do |
| --- | --- |
| A number in `results_section.md` disagrees with `results_final.json` | `results_final.json` is the source of truth. Tell Ashvin; don't edit the frozen files. |
| You need a number that isn't reported | Ask Ashvin. Don't recompute it by hand from the CSVs without saying so. |
| A checksum doesn't match | Download again. If it still fails, ask Ashvin (C1 files) or Akshat (Stage B files). |
| Questions about the pipeline or run | `final/stage_b_record.md`, `FINAL_EXPERIMENT_PLAN.md` §8, or Akshat |
| Questions about ratings or analysis | `final/results_section.md`, or Ashvin |

---

## 6. Expected outputs from you (checklist)

- [ ] Complete draft report in the course format: introduction, method, setup, results, limitations, next steps
- [ ] All three figures included, legible, with captions
- [ ] Limitations include every item listed in Step 2
- [ ] Draft shared with Akshat and Ashvin (exit gate C2)
- [ ] Stage D: whole-report review, demo built, final submission
