# E1: judge-size study (71 human-rated Stage C candidates)

Human label: consensus full success (13 pass, all lighting; 58 fail). Judge "pass" includes `parse_failed`, as in the pipeline. Feature judges: leave-one-task-out thresholds. Removal has no human passes, so a judge that flags every removal scores perfectly there.

| Judge | Params | Bal. acc. (first, n=30) | Bal. acc. (all 71) | Bal. acc. (lighting) | Removal false accepts | TA/FA/TR/FR (all) | Parse failed | Mean s/call | Max s | Peak GPU GB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| J0a-always-pass | 0 | 0.500 | 0.500 | 0.500 | 35/35 | 13/58/0/0 | 0 | 0.000 | 0.0 | 0.00 |
| J0b-always-flag | 0 | 0.500 | 0.500 | 0.500 | 0/35 | 0/0/58/13 | 0 | 0.000 | 0.0 | 0.00 |
| J1-pixel | 0 | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.043 | 0.9 | 0.02 |
| J1b-lpips-alex | 2.5M | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.028 | 0.2 | 0.08 |
| J1b-dinov2-small | 22.1M | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.031 | 0.2 | 0.12 |
| J1b-clip-b32 | 151.3M | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.036 | 0.3 | 0.64 |
| J1b-siglip-base | 203.2M | 0.792 | 0.842 | 0.776 | 0/35 | 10/5/53/3 | 0 | 0.047 | 0.6 | 0.85 |
| J1c-smolvlm-256m | 256.5M | 0.500 | 0.500 | 0.500 | 35/35 | 13/58/0/0 | 71 | 13.260 | 27.5 | 1.43 |
| J1c-smolvlm-500m | 507.5M | 0.429 | 0.462 | 0.462 | 35/35 | 12/58/0/1 | 70 | 7.193 | 30.1 | 1.94 |
| J2-qwen3vl-2b-instruct | 2.13B | 0.652 | 0.672 | 0.500 | 15/35 | 13/38/20/0 | 4 | 14.651 | 182.3 | 4.75 |
| J3-qwen3vl-2b-thinking | 2.13B | 0.366 | 0.420 | 0.460 | 29/35 | 8/45/13/5 | 42 | 104.783 | 187.0 | 4.76 |
| J4-qwen3vl-4b-instruct | 4.44B | 0.587 | 0.603 | 0.587 | 27/35 | 13/46/12/0 | 0 | 2.445 | 6.2 | 9.15 |
| J5-qwen3vl-4b-thinking | 4.44B | 0.295 | 0.322 | 0.279 | 24/35 | 5/43/15/8 | 17 | 98.438 | 242.8 | 9.51 |
| J6-qwen3vl-8b-instruct | 8.77B | 0.652 | 0.638 | 0.522 | 20/35 | 13/42/16/0 | 0 | 4.329 | 11.0 | 17.83 |
| J7-qwen3vl-8b-thinking | 8.77B | 0.696 | 0.655 | 0.522 | 18/35 | 13/40/18/0 | 10 | 82.692 | 320.1 | 18.17 |

**J\* (small tier, rule fixed in the plan): `J1-pixel`**
