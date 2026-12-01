# Prompt log (Stage B)

Prompt tuning used only the 10 development tasks. The test split was run once, with the frozen version. **Frozen version: `v2`** (`final/prompts/ACTIVE`).

## How the agreement was measured

`final/dev_verdicts.csv` holds one pass/fail verdict on each development first edit, against the Section 4 rubric (full success).

These verdicts were written by Claude on Akshat's behalf, from side-by-side source and first-edit images, before Qwen's labels were looked at. They are tuning notes only and are **never reported as results**. They are strict: an edit fails if anything unrelated changed, the image was reframed, or the texture was smeared.

`scripts/final_dev_agreement.py` compares them with Qwen's check label. Pipeline rules apply: `pass` stops, and so does `parse_failed`, which is treated as unflagged. Both therefore count as "Qwen pass". The full tables are in `final/dev_agreement.md`.

## v1 (Stage A baseline): 2/10

| Dev task | Verdict | Qwen v1 |
| --- | --- | --- |
| removal_0808_1 | fail (people removed, reframed) | pass |
| removal_0686_2 | fail (painterly smoothing, face smeared) | pass |
| removal_0445_2 | fail (red item on sill also removed) | pass |
| removal_0683_0 | fail (zoomed, smeared) | pass |
| removal_0548_0 | pass | pass |
| lighting_1126_7 | pass | incomplete_edit |
| lighting_0202_7 | pass | incomplete_edit |
| lighting_0983_4 | pass | incomplete_edit |
| lighting_0785_3 | fail (sky washed out) | pass |
| lighting_0762_5 | fail (dimming barely visible) | incomplete_edit |

This is the pilot's failure mode again: the check follows the edit type rather than the image. Every removal passed once the named object was gone. Most lighting edits were called too weak.

5 of the 14 compare calls failed to parse. Qwen3-VL-4B-Thinking repeated "Wait, no…" until both token budgets ran out (about 230 s each).

## v2: 5/10 (frozen)

Changes, all in prompt text only:

- **Check:** inspect three points once, in order: the change is done; everything else is the same (people, objects, framing, colour, sharpness); the result looks natural.
- **Removal rule:** the object vanishing is not enough. Look for other removed objects or people, cropping or zooming, and smoothing. Repair instructions must ask to keep everything else.
- **Lighting rule:** a change the size of one exposure step counts as done. Use `incomplete_edit` only if the change is hard to see, and `wrong_strength` for washed-out highlights or crushed shadows. Move the factor away from 1 if the edit was too weak, toward 1 if too strong.
- **Compare:** look at each candidate once, then decide without re-checking. Prefer fewer unrelated changes and artifacts. If equal, answer A. Slot order is a seeded coin flip per task, so this rule favours neither stage.

| Dev task | Verdict | Qwen v2 |
| --- | --- | --- |
| removal_0808_1 | fail | parse_failed (→ stop) |
| removal_0686_2 | fail | incomplete_edit |
| removal_0445_2 | fail | pass |
| removal_0683_0 | fail | artifact |
| removal_0548_0 | pass | pass |
| lighting_1126_7 | pass | incomplete_edit |
| lighting_0202_7 | pass | pass |
| lighting_0983_4 | pass | pass |
| lighting_0785_3 | fail | parse_failed (→ stop) |
| lighting_0762_5 | fail | parse_failed (→ stop) |

When Qwen answered, v2 agreed on 5 of 7 tasks, against 2 of 10 for v1. However, 3 of the 10 checks looped until no answer could be parsed. 5 of the 13 compares also failed.

## Decision

The plan's target was 7/10 by v3 at the latest. v2 reached 5/10.

v3 was not tried. The rest of Stage B ran unattended on the VM (`scripts/final_stage_b_auto.sh`). It used a rule fixed before v2's results were seen: freeze v2 if its agreement is at least v1's, otherwise v1. The auto-run's own log line reads "v2=8/10". That figure came from an earlier scoring bug that counted `parse_failed` as a fail verdict; it was fixed afterwards, and the corrected 5/10 gives the same decision.

**The 7/10 target was not met. v2 was frozen as the better of the two versions tried.**

Looping is a decoding problem with Qwen3-VL-4B-Thinking under greedy decoding, not a wording problem; v2 did not reduce it. The protocol permits only prompt changes in Stage B, so decoding settings were not touched.

## Test run with v2 (30 tasks)

| Qwen call | OK | parse_failed |
| --- | --- | --- |
| check | 24 | 6 (all removal) |
| compare | 33 | 8 |

Per the frozen protocol, a parse failure gets one retry with twice the token budget. If that also fails, the first edit stands:

- **Failed check:** no repair.
- **Failed compare:** the first candidate is kept.

Both raw attempts are kept in each record. These failures are part of the measured system and are reported, not repaired after the fact.
