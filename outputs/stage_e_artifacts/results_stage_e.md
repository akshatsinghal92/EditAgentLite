# E3 results (rated by gemini-3.1-pro-preview, automated; not human ratings)

| Condition | Removal | Lighting | All | Mean actions |
| --- | --- | --- | --- | --- |
| one_shot | 0/30 | 12/30 | 12/60 | 1.0 |
| two_sample | 0/30 | 13/30 | 13/60 | 2.0 |
| repair_always | 8/30 | 16/30 | 24/60 | 1.97 |
| editagentlite_v2 | 8/30 | 15/30 | 23/60 | 1.63 |
| oracle (best of first/second/repair) | 8/30 | 21/30 | 29/60 | — |

| Comparison | Win | Loss | Tie | p (sign) | p (Holm) |
| --- | --- | --- | --- | --- | --- |
| H1_eal_v2_vs_one_shot | 11 | 0 | 49 | 0.001 | — |
| H2_eal_v2_vs_two_sample | 11 | 1 | 48 | 0.0063 | 0.0126 |
| H3_eal_v2_vs_repair_always | 4 | 5 | 51 | 1.0 | 1.0 |
| repair_always_vs_one_shot | 16 | 4 | 40 | 0.0118 | — |

H1 significant at 0.05: **True**
