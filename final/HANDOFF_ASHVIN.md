# Handoff to Ashvin: Stage 0 and Stage C1 (ratings → analysis → results)

Hi Ashvin. This is everything you need to finish your part of the final project on your own, from start to finish. No GPU or VM is needed: everything runs on a laptop with Python 3.

**Shared drive (inputs, and where your outputs go):**
https://drive.google.com/drive/folders/1o3Nx9yBoqheQLsNDmtq3IFJe0s_BiIkg?usp=sharing

## TL;DR

The plan changed. Akshat finished **Stage A and Stage B**, so the GPU work is complete and the test outputs are frozen. Stage B was originally yours. You now own:

1. **Stage 0:** the midterm third rating (7 cases, about 15 min).
2. **Stage C1:** run the rating window, consolidate the three forms, run the analysis, make the figures and a case gallery, and write the results section.

You then hand a frozen package to Shubhangi, who writes the report draft (C2). Everyone reviews in Stage D. See the status table at the top of `FINAL_EXPERIMENT_PLAN.md`.

**Two rules matter more than anything else here:**

- **Stay blind until your own ratings are done.** Rate first. Only then open other people's forms, the answer key, the output tarball or the contact sheets.
- **Never change a submitted form.** Not yours, and not anyone else's.

---

## 1. What Akshat has already done

| Stage | What | Where |
| --- | --- | --- |
| A | GCP L4 Spot VM rebuilt and recorded; disk snapshot `editagentlite-final-stage-a` | `final/environment.md` |
| A | 40 tasks screened and frozen (20 removal and 20 lighting; 5 dev and 15 test each) | `final/manifest.csv`, `final/screening_log.csv` |
| A | Full three-condition pipeline: persistent BAGEL and Qwen workers, resumable stages, logging | `scripts/final_*.py`, PR #5 |
| A | 2-task smoke test | `outputs/final_smoke_artifacts/` |
| B | Dev run and prompt tuning (v1 → v2); v2 frozen | `final/prompt_log.md`, `final/dev_agreement.md` |
| B | 30 test tasks run once with v2, all three conditions; outputs frozen and checksummed | `outputs/final_artifacts/`, PR #6 |
| B | Run record: timeline, numbers, and **every deviation from the plan** | `final/stage_b_record.md` (**read this**) |
| C, step 1 | Blind rating packet built: 71 cards and 3 forms | shared drive, `rating_packet.zip` |
| C tooling | `scripts/analyze_final.py`, written and tested on fake data, never on real ratings | repo |

### The three conditions (from the frozen protocol)

- **One-shot:** the first edit only.
- **Two-sample:** a first edit plus an independent second sample. Qwen's compare picks one.
- **EditAgentLite:** first edit → Qwen check. If flagged: one repair → Qwen compare (first vs repair).

Removal edits use BAGEL-7B-MoT. Lighting edits use a Pillow brightness tool.

### Experiments run and what they showed (pipeline behaviour only, not image quality)

**Prompt tuning on the 10 dev tasks.** "Agreement" is Qwen's check compared with pass/fail tuning verdicts. Those verdicts were written by Claude for Akshat; they are not results.

| Prompt | Agreement | Check parse failures | Compare parse failures |
| --- | --- | --- | --- |
| v1 | 2/10 | 0/10 | 5/14 |
| **v2 (frozen)** | **5/10** | 3/10 | 5/13 |

v1 passed every removal and called most lighting edits too weak. v2 is better but missed the 7/10 target. Under the plan's fallback, the best version is frozen anyway and Qwen's judge accuracy is reported as a limitation.

**Test run (30 tasks, v2).** What the pipeline did:

| EditAgentLite | Removal (15) | Lighting (15) |
| --- | --- | --- |
| check passed → stopped | 4 | 8 |
| check unreadable (`parse_failed`) → first edit kept | 6 | 0 |
| flagged → repaired (compare chose repair / first / unreadable) | 5 (2/2/1) | 6 (3/3/0) |
| flagged → repair proposal invalid | 0 | 1 |

| Edit calls over 15 tasks | One-shot | Two-sample | EditAgentLite |
| --- | --- | --- | --- |
| Removal (BAGEL) | 15 | 30 | 20 |
| Lighting (tool) | 15 | 30 | 21 |

- Zero execution failures.
- Qwen failed to give a readable answer on 6/30 checks and 8/41 compares. Qwen3-VL-Thinking got stuck in a reasoning loop. By the frozen rule, the first edit stands.

**Nobody knows yet which condition gives better images. Your analysis is what answers that.**

---

## 2. Files: what you need and where everything is

| File | Where | Do you need it? | When you may open it |
| --- | --- | --- | --- |
| `stage_b_handoff.zip` → `rating_packet.zip` | shared drive | **Yes**: the cards and your form | Now |
| `stage_b_handoff.zip` → `final_outputs.tgz` | shared drive | **Yes**: images and logs for the analysis and gallery | **Only after your form is done**. It holds contact sheets and paths that reveal conditions. |
| `rating_key_PRIVATE.csv` | **Akshat only**, not on the drive | **Yes**, for the analysis | Akshat sends it after all three forms are in |
| Code, prompts, manifest, small logs | GitHub repo, `main` after PR #6 is merged (until then, branch `final-stage-b`) | Yes | Now |
| `outputs/final_artifacts/conditions_test_v2.csv`, `calls.jsonl` | repo | Used by the analysis | Treat it like the tarball: open it only after rating, because it names the selected stage per task |
| Midterm cards `C001.jpg` … `C010.jpg` | repo: `outputs/pilot_artifacts/rating_packet/` | Yes (Stage 0) | Now |
| Midterm `rater_1.csv`, `rater_2.csv`, `rating_key.csv` | repo: `outputs/pilot_artifacts/` | Only the script reads them | **Never open them before your Stage 0 form is saved** |

---

## 3. Your steps

### Step 0: set up (10 min)

```bash
git clone https://github.com/akshatsinghal92/EditAgentLite.git   # or: git pull
cd EditAgentLite
git checkout main && git pull        # use `git checkout final-stage-b` if PR #6 is not merged yet
python3 -m venv .venv && source .venv/bin/activate
pip install matplotlib               # the only third-party package you need
```

Download `stage_b_handoff.zip` from the shared drive and unzip it **outside the repo** (for example `~/editagentlite_handoff/`). Check it:

```bash
cd ~/editagentlite_handoff
shasum -a 256 -c final_outputs.tgz.sha256 rating_packet.zip.sha256     # both must say OK
```

Do **not** extract `final_outputs.tgz` yet.

### Step 1: Stage 0, the midterm third rating (about 15 min)

Two midterm raters disagreed on 7 cases. You are the third, blind vote.

1. Open only the cards `outputs/pilot_artifacts/rating_packet/C001.jpg`, `C002`, `C003`, `C006`, `C007`, `C009` and `C010`. Use the rubric in `outputs/pilot_artifacts/rating_packet/README.md` (the same rubric as Section 4 of the plan).
2. Create `outputs/pilot_artifacts/rating_packet/rater_3.csv` with exactly this header, one row per case, and 1/0 values:
   ```csv
   rater_id,case_id,requested_change,preservation,usability,notes
   rater_3,C001,,,,
   rater_3,C002,,,,
   rater_3,C003,,,,
   rater_3,C006,,,,
   rater_3,C007,,,,
   rater_3,C009,,,,
   rater_3,C010,,,,
   ```
3. Save it, then run `python3 scripts/finalize_ratings.py`. It writes `ratings.csv`, `ratings_consensus.csv` and `results_final.json` in `outputs/pilot_artifacts/`. If it says another case needs a third rating, rate that card too.
4. Update [RESULTS_REPORT.md](../RESULTS_REPORT.md) sections 1, 5, 7 and 8 with the human numbers from `outputs/pilot_artifacts/results_final.json`.
5. Commit on a branch and open a PR:
   ```bash
   git checkout -b stage-0-third-rating
   git add outputs/pilot_artifacts/rating_packet/rater_3.csv RESULTS_REPORT.md
   git add -f outputs/pilot_artifacts/ratings.csv outputs/pilot_artifacts/ratings_consensus.csv outputs/pilot_artifacts/results_final.json
   git commit -m "Stage 0: third blind rating and final midterm numbers"
   git push -u origin stage-0-third-rating && gh pr create --base main
   ```

The midterm results stay separate from the final counts. Never mix them.

### Step 2: run the rating window (about 1–1.5 h of your own rating, plus waiting)

The rater numbers below are a proposal; change them if the team prefers, but each person keeps one number throughout.

| Rater | Person | Form |
| --- | --- | --- |
| rater_1 | Akshat | `rater_1.csv` |
| rater_2 | **Ashvin (you)** | `rater_2.csv` |
| rater_3 | Shubhangi | `rater_3.csv` |

1. Send Akshat and Shubhangi the shared-drive link. Tell them:
   - Download only `rating_packet.zip` and fill only their own form, alone, following `README.md` inside it.
   - Don't discuss cards with each other.
   - Return the CSV to you unchanged apart from the filled columns: same rows, same order.
2. Unzip `rating_packet.zip` and rate **all 71 cards** in **your** form (`rater_2.csv`), in the row order given. Every row needs 0 or 1 in `requested_change`, `preservation` and `usability`. `notes` is optional.
   - Judge each card on its own. Several cards share a source image, and you are not told how a candidate was made.
   - Judge `usability` independently of the other two answers.
3. Save your finished form and do not touch it again. Only now may you open other forms or the tarball.
4. As the forms arrive, check each one:
   ```bash
   python3 - <<'EOF'
   import csv, sys
   for n in (1, 2, 3):
       rows = list(csv.DictReader(open(f"rater_{n}.csv")))
       bad = [r["case_id"] for r in rows for k in ("requested_change", "preservation", "usability") if r[k].strip() not in ("0", "1")]
       print(f"rater_{n}: {len(rows)} rows, {len(set(bad))} incomplete", sorted(set(bad))[:10])
   EOF
   ```
   If a form is incomplete, send it back to its owner to finish the blanks only. Don't fill anything in yourself.
5. Once all three are complete, ask Akshat for `rating_key_PRIVATE.csv`.

### Step 3: put everything in place in the repo

```bash
cd EditAgentLite
tar xzf ~/editagentlite_handoff/final_outputs.tgz     # recreates outputs/final/ and outputs/final_artifacts/
mkdir -p outputs/final_artifacts/rating_packet
cp ~/path/to/returned/rater_1.csv ~/path/to/returned/rater_2.csv ~/path/to/returned/rater_3.csv outputs/final_artifacts/rating_packet/
cp ~/path/to/rating_key_PRIVATE.csv outputs/final_artifacts/
cat final/prompts/ACTIVE                                # must print v2
shasum -a 256 -c outputs/final_artifacts/checksums_test_v2.sha256 | grep -vc ': OK$'   # must print 0
```

Run the tarball extraction **from the repo root**. It also restores `final/prompts/` and `final/dev_agreement.md`, which are identical to the committed ones.

### Step 4: run the analysis (about 1 min)

```bash
python3 scripts/analyze_final.py
```

It refuses to run unless all three forms cover exactly the 71 cards with valid 0/1 values. It writes to `outputs/final_artifacts/`:

| Output | Contents |
| --- | --- |
| `final_ratings.csv` | every individual vote, joined with task, stage and path |
| `final_ratings_consensus.csv` | majority of 3 per component; `full_success` = all three components |
| `results_final.json` | every reported number |
| `results_tables.md` | readable tables of the same numbers |
| `fig_success_by_condition.png` | full-success counts by condition and edit type |
| `fig_quality_vs_actions.png` | success vs mean editing actions per condition |

The numbers it computes (plan Section 3, Stage C step 4):

- **Rater agreement:** Fleiss κ per component, plus the unanimity count.
- **Primary:** full-success count out of 15 per edit type and 30 overall, for each condition.
- **Cost:** mean editing actions, BAGEL, tool and Qwen calls, and seconds per task. Model load times are reported separately.
- **Paired:** per task, EditAgentLite vs one-shot and vs two-sample (wins, ties, losses).
- **Qwen as judge:** a 2×2 of the check vs human full success on first edits, by edit type. Plus how often each compare picked the candidate humans rated better.
- **Repair effect:** on flagged tasks, repair vs first and repair vs second sample.
- **Oracle bound:** two-sample success if a perfect selector had picked.

**Sanity-check the output by hand before trusting it.** Pick 3 tasks and recompute their consensus and condition outcome from `final_ratings.csv` and `conditions_test_v2.csv`. The script has only been tested on fake ratings, so if anything looks wrong, fix the script in your PR and say so.

### Step 5: case gallery (4–6 cases)

Pick real examples from `final_ratings_consensus.csv` and `results_final.json`:

- a clear success
- **repair helped:** first failed, repair succeeded
- **repair hurt:** first succeeded, repair failed (if one exists)
- a **Qwen false acceptance:** check said pass, humans said fail

Use only test tasks. Images:

- source: `source_path` in `final/manifest.csv`, for example `data/complex_edit/real/images/0808.png`. Source images are not in git or in the tarball. Download the test sources from the public Complex-Edit dataset with:
  ```bash
  python3 - <<'EOF'
  import csv, pathlib, urllib.request
  base = "https://huggingface.co/datasets/UCSC-VLAA/Complex-Edit/resolve/main/test/real/"
  for row in csv.DictReader(open("final/manifest.csv")):
      target = pathlib.Path(row["source_path"])
      if not target.exists():
          target.parent.mkdir(parents=True, exist_ok=True)
          urllib.request.urlretrieve(base + target.relative_to("data/complex_edit/real").as_posix(), target)
  EOF
  ```
  `data/` is git-ignored; don't commit these files.
- first: `outputs/final/<task_id>/first/edited.png`
- second: `outputs/final/<task_id>/second/edited.png`
- repair: `outputs/final/<task_id>/v2/repair/edited.png`
- Qwen's diagnosis: `outputs/final/<task_id>/v2/qwen/check.json`

Save the gallery as `outputs/final_artifacts/fig_case_gallery.png`, with a short caption for each case that gives the instruction, Qwen's label and the human verdict.

### Step 6: write the results section for Shubhangi

Create `final/results_section.md`, about 1–2 pages, ready to paste into the report:

1. **Setup recap:** 30 test tasks (15 + 15), 3 conditions, 71 unique candidates, 3 independent blind raters, majority vote.
2. **Rater agreement:** κ per component. Say plainly whether agreement is low.
3. **Main table:** full success per condition and edit type, next to mean cost. Use `results_tables.md`.
4. **Paired comparisons** and the **oracle bound**.
5. **Qwen as a judge:** false acceptances and false rejections, and compare accuracy.
6. **Repair effect.**
7. **Reliability:** 6/30 checks and 8/41 compares could not be parsed, with the first edit kept. EditAgentLite therefore behaved as one-shot on 6/15 removal tasks. Take these numbers from `final/stage_b_record.md`.
8. **Limitations:**
   - counts only, n = 30, so no significance claims
   - Qwen judge accuracy (dev 5/10)
   - the dev verdicts were written by Claude
   - the raters ran the pipeline, so they knew it existed, but the cards were blind
   - the other deviations in `final/stage_b_record.md`

Report counts exactly as computed. Don't round them into stronger claims, and say "no difference" when the counts are close.

### Step 7: freeze, upload and hand off

1. **Commit** (small files only) on a new branch from `main`:
   ```bash
   git checkout main && git pull && git checkout -b final-stage-c1
   git add -f outputs/final_artifacts/rating_packet/rater_{1,2,3}.csv \
              outputs/final_artifacts/rating_key_PRIVATE.csv \
              outputs/final_artifacts/final_ratings.csv outputs/final_artifacts/final_ratings_consensus.csv \
              outputs/final_artifacts/results_final.json outputs/final_artifacts/results_tables.md \
              outputs/final_artifacts/fig_*.png outputs/final_artifacts/contact_sheet_*.jpg
   git add final/results_section.md scripts/analyze_final.py
   git commit -m "Stage C1: three blind ratings, analysis, figures, results section"
   git push -u origin final-stage-c1 && gh pr create --base main
   ```
   Now that rating is finished, committing the key and contact sheets is fine and makes every number reproducible. Never commit the edited PNGs, source images or tarballs.
2. **Upload to the same shared drive** (the link at the top). Create a folder `stage_c1_ashvin/` containing:
   - `ratings_returned.zip`: the three returned forms exactly as received
   - `stage_c1_results.zip`: `final_ratings*.csv`, `results_final.json`, `results_tables.md`, `fig_*.png`, `final/results_section.md`
   - a `.sha256` for each zip: `shasum -a 256 X.zip > X.zip.sha256`
   - optionally, if you made a Stage 0 PR, `stage0_midterm.zip` with the three files from Step 1.3
3. **Tell Shubhangi** in one message:
   - the PR link
   - the drive folder
   - the headline numbers
   - anything surprising

   That is the C1 handoff. After it, you don't change the frozen files. If she finds a problem, she logs it and works around it, as the plan's handoff rule says.

---

## 4. Expected outputs from you (checklist)

- [ ] Stage 0: `rater_3.csv` (7 rows), updated `RESULTS_REPORT.md`, and a PR
- [ ] Three complete, unedited rating forms (71 rows each)
- [ ] `final_ratings.csv`, `final_ratings_consensus.csv`, `results_final.json`, `results_tables.md`
- [ ] `fig_success_by_condition.png`, `fig_quality_vs_actions.png`, `fig_case_gallery.png`
- [ ] `final/results_section.md`
- [ ] PR `final-stage-c1` merged or opened
- [ ] `stage_c1_ashvin/` folder on the shared drive, with checksums
- [ ] Handoff message to Shubhangi

In Stage D you check the **ratings and analysis** claims in Shubhangi's draft.

## 5. If something goes wrong

| Problem | What to do |
| --- | --- |
| A rater can't rate | The plan's fallback: the remaining two rate; disagreements count as "unresolved" and are shown separately. `analyze_final.py` needs 3 forms, so adapt it and record the change in your PR and results section. |
| `analyze_final.py` crashes or gives odd numbers | Fix the script, note the fix in the PR, and re-check 3 tasks by hand. |
| A checksum doesn't match | Download again. If it still fails, ask Akshat. Do not analyse mismatched files. |
| You accidentally see the key, a contact sheet or someone's form before finishing yours | Say so in the results section's limitations. Don't restart; just disclose it. |
| Questions about the run or the pipeline | `final/stage_b_record.md`, `final/prompt_log.md`, `FINAL_EXPERIMENT_PLAN.md` §8, or ask Akshat |
