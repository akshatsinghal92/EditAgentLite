# Validation V: gemini-3.1-pro-preview vs human consensus (71 Stage C cards)

Automated ratings, not human ratings. Gate thresholds are fixed in `final/stage_e/STAGE_E_PLAN.md` (Automated rater).

| Question | Agreement | Cohen's kappa | Human 1 / model 1 | Human 1 / model 0 | Human 0 / model 1 | Human 0 / model 0 |
| --- | --- | --- | --- | --- | --- | --- |
| requested_change | 70/71 | 0.000 | 70 | 1 | 0 | 0 |
| preservation | 68/71 | 0.916 | 34 | 2 | 1 | 34 |
| usability | 63/71 | 0.692 | 13 | 2 | 6 | 50 |
| full_success | 63/71 | 0.681 | 12 | 1 | 7 | 51 |

Per category, full-success agreement: removal 34/35, lighting 29/36.
Self-consistency (3 runs agree on a question): 200/213.
Calls: {'ok': 211, 'failed': 2, 'mean_seconds': 8.65, 'prompt_tokens': 306161, 'output_tokens': 87935}.

| Gate check | Result |
| --- | --- |
| full_success_agreement>=64 | FAIL |
| kappa>=0.6 | pass |
| preservation_agreement>=90% | pass |
| false_accepts<=3 | FAIL |
| all_cards_rated | pass |

**Gate V: FAILED** (run finished 2026-12-06T21:46:59.173+00:00).
