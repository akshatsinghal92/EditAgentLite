# E1 judge study: partial results recovered from the run's terminal output

> **Superseded (2026-12-11).** E1 was rerun to completion on 12-10/11 on a new VM, and the full result files are now in Git: `judge_study.md`, `.csv`, `.json`, `judge_study_calls.jsonl` and `fig_judge_accuracy_vs_cost.png` in this folder. The rerun reproduced every figure below. This file is kept as the record of the original, interrupted run. See `final/stage_e/STAGE_E_PLAN.md`, Run log, 2026-12-10/11.

**Read this first.** The E1 result files (`judge_study.csv/.json/.md`, `judge_study_calls.jsonl`) are on the disk of the GCP VM `editagentlite-final`. The project lost billing between 12-07 and 12-09, so the VM can't be reached and the files couldn't be copied off. See `final/stage_e/STAGE_E_PLAN.md`, Run log.

This file holds what was printed to the terminal while the run was in progress, copied without changes from the Claude Code session that ran it (Akshat's account). **Nobody can recompute these numbers from files in Git.** If the VM is ever recovered, replace this file with the real `judge_study.md`.

## Table 1: small tier, from `judge_study.py summarize` (VM, 2026-12-06 22:12 UTC)

Human label: consensus full success on the 71 Stage C candidates (13 pass, all lighting; 58 fail). A judge's "pass" includes `parse_failed`, as in the pipeline. Feature judges use leave-one-task-out thresholds. Removal has no human passes, so a judge that flags every removal scores perfectly there.

| Judge | Params | Bal. acc. (first, n=30) | Bal. acc. (all 71) | Bal. acc. (lighting) | Removal false accepts | TA/FA/TR/FR (all) | Parse failed | Mean s/call | Max s | Peak GPU GB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| J0a-always-pass | 0 | 0.500 | 0.500 | 0.500 | 35/35 | 13/58/0/0 | 0 | 0.000 | 0.0 | 0.00 |
| J0b-always-flag | 0 | 0.500 | 0.500 | 0.500 | 0/35 | 0/0/58/13 | 0 | 0.000 | 0.0 | 0.00 |
| J1-pixel | 0 | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.048 | 1.1 | 0.02 |
| J1b-lpips-alex | 2.5M | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.029 | 0.3 | 0.08 |
| J1b-dinov2-small | 22.1M | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.032 | 0.2 | 0.12 |
| J1b-clip-b32 | 151.3M | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.038 | 0.3 | 0.64 |
| J1b-siglip-base | 203.2M | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.043 | 0.6 | 0.85 |
| J1c-smolvlm-256m | 256.5M | 0.500 | 0.500 | 0.500 | 35/35 | 13/58/0/0 | 71 | 13.154 | 26.5 | 1.43 |
| J1c-smolvlm-500m | 507.5M | 0.429 | 0.462 | 0.462 | 35/35 | 12/58/0/1 | 70 | 7.030 | 28.3 | 1.94 |

J\* (small tier, by the rule fixed in the plan): `J1-pixel`.

**How to read Table 1.**
- **The five feature judges have identical rows by construction, not by coincidence.**
  - Lighting: every feature judge decides from the same two pixel features, the log brightness change and the change in highlight clipping (or shadow crushing) (`fit_lighting` in `scripts/judge_study.py`).
  - Removal: the embedding similarity (LPIPS, DINOv2, CLIP, SigLIP) is used only for removal. Removal has no human passes, so the best threshold flags every removal for every judge.
  - So the table shows that a **model-free brightness/clipping rule** works on lighting, and **says nothing about whether the embedding models help**.
- **Every accuracy here comes from the 36 lighting candidates.** None of it is evidence about removal.
- **SmolVLM-256M/500M almost never returned the required JSON** (71/71 and 70/71 parse failures). They answer in free text or repeat the prompt. Because `parse_failed` counts as pass, they behave like "always pass".

## Table 2: Qwen3-VL reference judges, call log only (VM, 2026-12-07 03:26 UTC)

These counts come from `judge_study_calls.jsonl`, read while the run was going. **The summary step never ran for these judges, so their accuracy is unknown.**

| Judge | Calls done | Parse failed | Mean s/call |
| --- | --- | --- | --- |
| J2 Qwen3-VL-2B-Instruct | 71/71 | 4 | 14.6 |
| J3 Qwen3-VL-2B-Thinking | 71/71 | 42 | 104.0 |
| J4 Qwen3-VL-4B-Instruct | 71/71 | 0 | 2.4 |
| **J5 Qwen3-VL-4B-Thinking (the Stage A–C judge)** | 71/71 | **17** | **95.5** |
| J6 Qwen3-VL-8B-Instruct | 71/71 | 0 | 4.4 |
| J7 Qwen3-VL-8B-Thinking | 28/71 (still running) | 6 | 98.1 |

**What Table 2 supports:**
- At equal size, the Thinking variants were 20–40× slower than the Instruct variants and failed to parse far more often.
- The judge used in Stages A–C (4B-Thinking) failed to parse on 17 of the 71 human-rated cards. Instruct 4B had 0 failures at 2.4 s per call.

**What Table 2 does not show:** whether any Qwen judge was *accurate*.
