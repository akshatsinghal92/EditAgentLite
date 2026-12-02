# Results

All numbers below are counts from `outputs/final_artifacts/results_final.json`, produced by `scripts/analyze_final.py` from the three returned rating forms and the rating key. They were checked against an independent recomputation from the raw forms. Midterm (pilot) results are reported separately and are not included here.

## Setup

We ran the frozen pipeline (prompt v2) on 30 held-out test tasks: 15 object removals (BAGEL-7B-MoT) and 15 global lighting changes (Pillow brightness tool), with Qwen3-VL-4B-Thinking as the judge. Each task was run under three conditions:

- **One-shot:** the first edit is the output.
- **Two-sample:** a second sample is drawn, and Qwen's compare call picks between the two.
- **EditAgentLite:** Qwen checks the first edit. If it flags a problem, one repair is made and Qwen's compare call picks between the first edit and the repair.

Conditions share images: one-shot reuses the first edit, and the other two reuse it or the second sample. This left 71 unique candidates (30 first edits, 30 second samples, 11 repairs). Three raters scored each candidate independently and blind. Each rater saw only the source, the candidate and the instruction, on shuffled cards with no condition labels. Each card was rated on three binary components: **requested change** done, rest of the image **preserved**, and result **usable**. Each component takes the majority of the three votes, and a candidate is a **full success** only if all three components are 1.

## Rater agreement

| Component | Unanimous | Fleiss κ |
| --- | ---: | ---: |
| Requested change | 70/71 | −0.005 |
| Preservation | 69/71 | 0.962 |
| Usability | 65/71 | 0.825 |
| Full success | 67/71 | 0.874 |

Agreement is high. The κ of −0.005 for requested change does not mean the raters disagreed: 212 of 213 votes were "yes", and κ is undefined in practice when almost every answer falls in one category. The unanimity count (70/71) is the meaningful figure for that component. Agreement on usability is the lowest, and 4 of the 71 candidates did not get a unanimous full-success verdict.

## Main result

| Condition | Removal | Lighting | All | Edit actions | BAGEL calls | Tool calls | Qwen calls | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| One-shot | 0/15 | 7/15 | **7/30** | 1.00 | 0.50 | 0.50 | 0.00 | 25.5 |
| Two-sample | 0/15 | 6/15 | **6/30** | 2.00 | 1.00 | 1.00 | 1.00 | 150.5 |
| EditAgentLite | 0/15 | 6/15 | **6/30** | 1.37 | 0.67 | 0.70 | 1.37 | 148.3 |

Costs are per-task means. Seconds exclude model loading (BAGEL 645 s and Qwen 240 s in total across worker processes). No run failed to execute.

**There is no difference in quality between the three conditions.** The counts are 7, 6 and 6 out of 30. EditAgentLite and two-sample cost about six times the wall-clock time of one-shot (`fig_success_by_condition.png`, `fig_quality_vs_actions.png`).

The component counts explain the pattern:

- **Removal failed on preservation every time.** Every removal candidate in every condition did the requested change, but none preserved the rest of the image. BAGEL regenerates the whole frame, so the scene comes back smoothed, shifted or with other objects changed. No verification or selection step can recover a success when neither candidate contains one.
- **Lighting succeeded or failed on usability alone.** All lighting candidates did the change and preserved the scene. Whether they succeeded depended only on whether the brightness level looked usable.

## Paired comparison and oracle bound

Per task, comparing full success first and then the number of components passed:

- EditAgentLite vs one-shot: 1 win, 28 ties, 1 loss.
- EditAgentLite vs two-sample: 2 wins, 27 ties, 1 loss.

The single loss to one-shot (`lighting_0177_3`) is a task where the first edit was a full success. Qwen flagged it anyway, and the repair over-brightened the image and was selected. EditAgentLite's win over one-shot, and one of its two wins over two-sample, are on the component tiebreak only (`removal_0249_3`, where both outputs are still failures). Its other win over two-sample is `lighting_0273_1`. There, two-sample's compare picked a failed second sample over a successful first edit, while EditAgentLite kept the first edit.

**Oracle bound:** a perfect selector choosing between the first edit and the second sample would reach 7/30 (removal 0/15, lighting 7/15). This equals one-shot, so the second sample never rescued a task whose first edit had failed. Sampling twice offered no headroom on this test set.

## Qwen as a judge

Check verdicts on the 30 first edits, against human full success:

| Edit type | True accept | False accept | True reject | False reject | Unparseable |
| --- | ---: | ---: | ---: | ---: | ---: |
| Removal | 0 | 4 | 5 | 0 | 6 |
| Lighting | 2 | 6 | 2 | 5 | 0 |
| All | 2 | 10 | 7 | 5 | 6 |

Of the 24 checks that parsed, Qwen agreed with the human verdict on 9. It passed 12 of those 24, while humans passed 7 of all 30 first edits. Its errors go both ways. On removal it accepted 4 edits that humans failed for preservation. On lighting it rejected 5 of the 7 edits that humans accepted, and accepted 6 that humans failed for usability. The false rejections are what set up the one loss above: they send good first edits into repair.

Compare calls only matter when the two candidates differ in human score. Most pairs were human ties (two-sample 20/30, EditAgentLite 7/11). Among the pairs that were not ties, the two-sample compare picked the better candidate 2 times and the worse 1 time, with 7 calls unparseable. The EditAgentLite compare picked the better candidate 2 times and the worse 1 time, with 1 call unparseable. There are too few decided pairs to say anything about compare accuracy.

## Repair effect

Repair ran on 11 flagged tasks (5 removal, 6 lighting):

- **No repair turned a failed first edit into a full success** (0/11).
- **Repair made things worse in 2/11:** two lighting tasks where the first edit was a full success and the repair was not.
- Compared with the first edit: removal 1 better, 4 same; lighting 4 same, 2 worse. Compared with the second sample: removal 1 better, 3 same, 1 worse; lighting 6 same.
- The one removal improvement (`removal_0249_3`) raised usability from a heavily artifacted first edit, but preservation still failed, so the task stayed a failure.

`fig_case_gallery.png` shows five cases: a clear success, the repair that hurt, a Qwen false acceptance, a Qwen false rejection, and the removal repair that improved usability only.

## Reliability

- No execution failures: every BAGEL, Pillow and Qwen job completed.
- **Qwen output could not be parsed** in 6/30 checks (all removal) and 8/41 compares, even after the protocol's one retry at twice the token budget. The cause was Qwen3-VL-4B-Thinking repeating itself under greedy decoding until it ran out of tokens.
- By the frozen rule, the first edit was kept in these cases. **EditAgentLite therefore behaved as one-shot on 6 of 15 removal tasks.**

## Limitations

- **Small sample, counts only.** With n = 30 (15 per edit type) and differences of one task, we make no significance claims. The results show no measurable benefit, not a proven absence of one.
- **Weak judge.** During prompt tuning on the dev split, Qwen agreed with the reference verdicts on only 5/10 tasks, below the planned 7/10 gate. On test it agreed with humans on 9 of 24 parsed checks. The agent loop is only as good as its judge, and these results mostly measure this judge.
- **Dev verdicts were written by Claude.** The reference verdicts used to tune and select prompt v2 were written by Claude (an AI assistant), not a team member. No one on the team reviewed them. They steered tuning only and are not results.
- **Raters were not naive.** The three raters are the authors and knew the pipeline existed. The cards were blind to condition and shuffled, but the raters knew the kinds of output it produces.
- **Other deviations** (from `final/stage_b_record.md`):
  - Stage B was run by Claude from Akshat's account rather than by its planned owner.
  - Only 2 of 3 allowed prompt versions were tried.
  - A scoring bug in the dev-agreement script was fixed after selection. The selection outcome is unchanged.
  - The prompts were committed after the test run, with evidence that they were unchanged.
- **Scope.** Two edit types, one editing model per type, one 4B judge and a single repair round. Removal results reflect BAGEL's whole-frame regeneration more than anything the agent controls.
