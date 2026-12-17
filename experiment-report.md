# Onboarding randomized experiment

**Sample project.** The analysis tests whether a shorter onboarding flow improves activation without increasing requests for help. It uses synthetic participant data.

1,080 synthetic participants, assigned equally within each of three regions. Intention-to-treat: every randomized participant remains in their assigned arm.

| Metric | Control | Treatment | Difference | Approx. 95% CI |
|---|---:|---:|---:|---:|
| activation | 24.5% | 31.7% | +7.2 pp | +1.8 to +12.6 pp |
| help-request | 4.7% | 4.5% | -0.2 pp | -2.7 to +2.3 pp |

![Point estimates and intervals](effects.svg)

## Decision
Before rollout, require the lower activation bound to exceed zero and the upper bound for increased help requests to be below 3 percentage points. Treat this as a prespecified demonstration rule, not evidence about a real product.
The synthetic sample passes both criteria.

The code combines region-specific differences using fixed target weights (40/35/25%). Approximate normal intervals use independent binomial variances within each arm and region. They are not multiplicity adjusted and are not suitable for sparse outcomes or clustered assignment.
