# Synthetic science-response evaluation

Fictional portfolio demonstration. Responses and both rating streams are scripted. No model was queried and no human measurement is claimed.

## System summary

| System | Responses | Mean total /6 | Both raters pass | Both fail | Split |
|---|---:|---:|---:|---:|---:|
| Sim-A | 8 | 5.94 | 8 | 0 | 0 |
| Sim-B | 8 | 2.69 | 1 | 6 | 1 |

## Agreement

| Criterion | Exact agreement | Cohen’s κ |
|---|---:|---:|
| correctness (linear weights) | 100.0% | 1.000 |
| reasoning (linear weights) | 75.0% | 0.704 |
| precision (linear weights) | 87.5% | 0.840 |
| Pass gate (binary) | 93.8% | 0.871 |

## Error counts

One preassigned primary error label per response. These labels are separate from gate decisions.

| System | Error | Count |
|---|---|---:|
| Sim-A | causal overclaim | 1 |
| Sim-A | incorrect mechanism | 2 |
| Sim-A | insufficient reasoning | 2 |
| Sim-A | missing control | 1 |
| Sim-A | missing unit | 1 |
| Sim-B | causal overclaim | 1 |
| Sim-B | incorrect mechanism | 2 |
| Sim-B | insufficient reasoning | 1 |
| Sim-B | missing control | 1 |
| Sim-B | missing unit | 1 |

## Cases with split gate decisions

| Prompt | System | Rater A | Rater B |
|---|---|---|---|
| sample | Sim-B | Fail | Pass |

## What to do next

Use examples with missing units, weak explanations, and unsupported causal conclusions to calibrate the rubric. Then collect independently rated responses on a larger, preregistered benchmark before comparing real systems. This small, paired demo supports no general performance claim.
