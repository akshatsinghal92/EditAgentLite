# Validation V: gemini-3.1-pro-preview, rater prompt g2, vs human consensus (71 Stage C cards)

Automated ratings, not human ratings. Gate thresholds are fixed in `final/stage_e/STAGE_E_PLAN.md` (Automated rater).

| Question | Agreement | Cohen's kappa | Human 1 / model 1 | Human 1 / model 0 | Human 0 / model 1 | Human 0 / model 0 |
| --- | --- | --- | --- | --- | --- | --- |
| requested_change | 70/71 | 0.000 | 70 | 1 | 0 | 0 |
| preservation | 69/71 | 0.944 | 35 | 1 | 1 | 34 |
| usability | 64/71 | 0.697 | 11 | 4 | 3 | 53 |
| full_success | 64/71 | 0.680 | 10 | 3 | 4 | 54 |

Per category, full-success agreement: removal 34/35, lighting 30/36.
Self-consistency (3 runs agree on a question): 199/213.
Calls: {'ok': 211, 'failed': 2, 'mean_seconds': 9.81, 'prompt_tokens': 331692, 'output_tokens': 92009}.

| Gate check | Result |
| --- | --- |
| full_success_agreement>=64 | pass |
| kappa>=0.6 | pass |
| preservation_agreement>=90% | pass |
| false_accepts<=3 | FAIL |
| all_cards_rated | pass |

**Gate V: FAILED** (run finished 2026-12-06T21:52:34.164+00:00).
