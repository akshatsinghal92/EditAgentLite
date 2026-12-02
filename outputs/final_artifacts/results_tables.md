# Final results (prompt v2, 30 test tasks, 71 rated candidates)

## Full success (majority of 3 raters)

| Condition | Removal | Lighting | All | Exec. failed | Edit actions | BAGEL | Tool | Qwen | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| One-shot | 0/15 | 7/15 | 7/30 | 0 | 1.00 | 0.50 | 0.50 | 0.00 | 25.5 |
| Two-sample | 0/15 | 6/15 | 6/30 | 0 | 2.00 | 1.00 | 1.00 | 1.00 | 150.5 |
| EditAgentLite | 0/15 | 6/15 | 6/30 | 0 | 1.37 | 0.67 | 0.70 | 1.37 | 148.3 |

Costs are per-task means; seconds exclude model loading.

## Paired per-task comparison (full success, then component score)

- editagentlite_vs_one_shot: win 1 / tie 28 / loss 1
- editagentlite_vs_two_sample: win 2 / tie 27 / loss 1

## Qwen check vs human full success (first edits)

| Category | True accept | False accept | True reject | False reject | Failed |
| --- | ---: | ---: | ---: | ---: | ---: |
| removal | 0 | 4 | 5 | 0 | 6 |
| lighting | 2 | 6 | 2 | 5 | 0 |
| all | 2 | 10 | 7 | 5 | 6 |

Qwen compare vs humans: {'compare_two_sample_human_tie': 20, 'compare_agent_correct': 2, 'compare_two_sample_failed': 7, 'compare_agent_failed': 1, 'compare_agent_human_tie': 7, 'compare_two_sample_correct': 2, 'compare_two_sample_wrong': 1, 'compare_agent_wrong': 1}
Repair effect: {'removal_vs_first_better': 1, 'removal_vs_second_better': 1, 'removal_vs_first_same': 4, 'removal_vs_second_same': 3, 'removal_vs_second_worse': 1, 'lighting_vs_first_same': 4, 'lighting_vs_second_same': 6, 'lighting_vs_first_worse': 2}
Two-sample oracle full success: {'removal': 0, 'lighting': 7, 'all': 7}

## Rater agreement

| Component | Unanimous | Fleiss kappa |
| --- | ---: | ---: |
| requested_change | 70/71 | -0.005 |
| preservation | 69/71 | 0.962 |
| usability | 65/71 | 0.825 |
| full_success | 67/71 | 0.874 |
