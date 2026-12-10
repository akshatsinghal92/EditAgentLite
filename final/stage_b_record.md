# Stage B record: dev tuning, prompt freeze, test run

This is what was run in Stage B of `FINAL_EXPERIMENT_PLAN.md`, what came out, and where the run departed from the plan. The plan says Stage B belonged to Ashvin. It was instead run by Claude (Claude Code) from Akshat's account on 2026-12-01 (UTC), directly after Stage A. See [Deviations](#deviations-from-the-plan).

**Scope:** this file records the run and descriptive pipeline numbers only. **Whether any condition produces better images is not known yet.** That is measured only by the three blind human ratings in Stage C. Nothing here is a quality result.

## Shared drive (start here)

**https://drive.google.com/drive/folders/1o3Nx9yBoqheQLsNDmtq3IFJe0s_BiIkg?usp=sharing**

The folder holds `stage_b_handoff.zip` (51 MB, sha256 `403c9dd835a1e917f9312cf0f6f80a653a31fc994b7ea28c3f651ecca6cc9fae`), which contains:

- `rating_packet.zip`: the blind rating cards, `rater_1.csv`/`rater_2.csv`/`rater_3.csv` and the rubric `README.md`. **Raters only need this file.** Each rater fills in their own form alone.
- `final_outputs.tgz`: every dev and test image, the Qwen records and the artifacts. Extract it at the repo root to recreate `outputs/final/` and `outputs/final_artifacts/`. Raters should not open it until their form is finished, because its contact sheets and paths reveal which condition made each image.
- A `.sha256` file for each. Check a download with `shasum -a 256 -c <file>.sha256`.

The answer key (`rating_key_PRIVATE.csv`) is **not** in the folder. Akshat holds it until all three forms are returned.

## Provenance

| Item | Value |
| --- | --- |
| Code and prompts | Stage A commit `6ae347d`; Stage B commit `79e13bb` (PR #6) |
| Host | `editagentlite-final` (see `final/environment.md`), no preemptions during Stage B |
| Frozen prompt | `final/prompts/v2.json`, sha256 `7079f48cc43e348c6db9e15a756a27cc1efe5cb8bb79ea224d76b14bcaaeb09d` |
| Output tarball | `final_outputs.tgz` (dev + test images, Qwen records, artifacts, prompts), 38.5 MB, sha256 `a8caa838e4032f90c6ffe8e72fdde80026c6d2e61cce30a33a6a4f9c40ad31c4` |
| Frozen test files | 142, listed in `outputs/final_artifacts/checksums_test_v2.sha256`; all verify after the copy |
| Rating packet | `rating_packet.zip`, sha256 `0307bb7a673880ad1daf10f7b3f51d47f93e8ed6a036b34768ea594467568c46` |

## Timeline (UTC, from `outputs/final_artifacts/calls.jsonl`)

| Run | Command | Window |
| --- | --- | --- |
| Dev, prompt v1 | `final_run.py --split dev --stage all`, then `--stage freeze` | 05:45 – 06:25 |
| Dev, prompt v2 | `ACTIVE=v2`; same commands (first edits and second samples reused) | 16:05 – 17:02 |
| Prompt selection | `final_dev_agreement.py` (rule below) | 17:02 |
| Test, prompt v2 | `final_run.py --split test --stage all`, then `--stage freeze` | 17:02 – 19:30 |

The selection step and the test run were chained by `scripts/final_stage_b_auto.sh`, which ran as a systemd unit on the VM so that no laptop needed to stay connected.

## Prompt tuning

Full tables are in `final/prompt_log.md` and `final/dev_agreement.md`.

| Version | Agreement with dev verdicts | Check parse failures | Compare parse failures |
| --- | --- | --- | --- |
| v1 | 2/10 | 0/10 | 5/14 |
| v2 | 5/10 | 3/10 | 5/13 |

v2 was frozen. The plan's 7/10 target was not met. The plan's fallback (Section 7) applies: freeze the best version, and report Qwen's measured judge accuracy as a limitation.

## Test run: what the pipeline did (30 tasks, 15 per category)

From `outputs/final_artifacts/conditions_test_v2.csv` and `repair_decisions_v2.json`.

| EditAgentLite path | Removal | Lighting |
| --- | --- | --- |
| check `pass` → stop | 4 | 8 |
| check `parse_failed` → treated as unflagged, first edit kept | 6 | 0 |
| flagged, valid repair run | 5 | 6 |
| … compare picked repair / first / unreadable (first kept) | 2 / 2 / 1 | 3 / 3 / 0 |
| flagged, repair proposal invalid (`unsupported_repair`) | 0 | 1 |

Flag labels on the test split: `incomplete_edit` 7, `unwanted_change` 3, `artifact` 2.

| Two-sample selection | Removal | Lighting |
| --- | --- | --- |
| compare picked first | 2 | 8 |
| compare picked second | 6 | 7 |
| compare unreadable → first kept | 7 | 0 |

| Logical cost (sum over 15 tasks) | One-shot | Two-sample | EditAgentLite |
| --- | --- | --- | --- |
| Removal: BAGEL calls | 15 | 30 | 20 |
| Removal: Qwen calls | 0 | 15 | 20 |
| Lighting: tool edits | 15 | 30 | 21 |
| Lighting: Qwen calls | 0 | 15 | 21 |

### Reliability

- **Execution:** 0 failures. Every BAGEL, Pillow and Qwen job completed, so no technical reruns were needed.
- **Qwen parse failures on the test split:**
  - 6/30 checks failed, all of them removal.
  - 8/41 compares failed.
  - Each failure already includes the protocol's one retry at twice the token budget. Both raw attempts are kept in `outputs/final/<task>/v2/qwen/*.json`.
  - The cause is Qwen3-VL-4B-Thinking repeating itself under greedy decoding until it runs out of tokens.
  - By the frozen rule, the first edit stands in these cases.
  - Because of this, EditAgentLite acted as one-shot on 6 of 15 removal tasks.

### Timing (all Stage B calls, dev + test)

| Call | n | Mean s | Max s |
| --- | --- | --- | --- |
| BAGEL edit / repair | 40 / 7 | 50.8 / 48.7 | 53.6 / 52.6 |
| Pillow edit / repair | 40 / 11 | 0.1 | 0.1 |
| Qwen check, ok / parse_failed | 41 / 9 | 52.6 / 233.4 | 195.1 / 234.7 |
| Qwen compare, ok / parse_failed | 50 / 18 | 59.6 / 233.8 | 234.9 / 237.3 |
| Model load, BAGEL / Qwen (cold) | 4 / 4 | 161 / 56 | — |

## Deviations from the plan

1. **Owner.** Stage B was Ashvin's in the plan. Claude ran it from Akshat's account right after Stage A. Ashvin's share of the work should be reassigned by the team.
2. **Dev verdicts.** The plan asks the Stage B owner for their own pass/fail verdicts. `final/dev_verdicts.csv` was instead written by Claude, before Qwen's labels were viewed, and each row is labelled as such. These verdicts only steered prompt tuning and are not results. Nobody on the team has reviewed them.
3. **7/10 gate missed; v3 not tried.** The selection rule was fixed before v2's results were seen: freeze v2 if its agreement is at least v1's, otherwise v1. The chain then ran unattended, so v3 was never written. At most 3 versions were allowed; 2 were used.
4. **Scoring bug, fixed after the selection ran.** The first version of `final_dev_agreement.py` counted `parse_failed` as a fail verdict. The pipeline actually treats it as unflagged. The auto-run therefore logged v2 at 8/10; the corrected figure is 5/10. The decision is the same either way (v2 > v1 = 2/10).
5. **Prompts committed after the test run, not before** (plan step B4). Evidence that nothing changed between the run and the commit:
   - `final/prompts/v2.json` is byte-identical to the copy on the VM.
   - All 94 v2 Qwen records, dev and test, contain exactly the committed v2 prompt text.
   - No other pipeline file changed; the fix to `final_dev_agreement.py` does not affect the pipeline.
6. **Contact sheets not committed.** `contact_sheet_*_v*.jpg` label every image by stage, which would break blinding for raters browsing the repo. Commit them after Stage C.
7. **Shared store and VM.** The plan names `final_test_outputs.tar.gz`. The tarball was uploaded as `final_outputs.tgz`, inside `stage_b_handoff.zip`, to the shared drive, and it also holds the dev outputs. The VM had not been stopped by the time of this record (plan step B7).
8. **Stage C tooling was written early.** `prepare_final_ratings.py` and `analyze_final.py` were written and tested with fake data during Stage B. The packet was built once, after the test freeze, from the frozen `ACTIVE=v2`. The script refuses to rebuild while `rating_key_PRIVATE.csv` exists.

## Handoff status (package B)

| Exit-gate item | Status |
| --- | --- |
| All condition outputs for every test task, or failure rows | ✅ 30/30 tasks, 90 condition rows, no failures |
| `conditions_test_v2.csv`, logs, checksums in Git | ✅ |
| Tarball + sha256 in a shared store | ✅ uploaded to the [shared drive folder](https://drive.google.com/drive/folders/1o3Nx9yBoqheQLsNDmtq3IFJe0s_BiIkg?usp=sharing) inside `stage_b_handoff.zip` |
| GPU host stopped | ✅ Left running at Akshat's request after Stage B; reused for Stage E, and stopped by GCP when billing was disabled (12-07 to 12-09). See `final/stage_e/STAGE_E_PLAN.md`. |
| Rating packet built | ✅ 71 cards (30 first, 30 second, 11 repair) and 3 forms. The private key stays with Akshat until all forms are back. |
