# Service ticket resolution under competing outcomes

**Sample analysis | operational reporting and time-to-event statistics**

The service desk has a 14-day resolution target. A ticket can end in successful resolution or withdrawal; tickets still open at the reporting cutoff are only partly observed. The manager needs a measure of the probability of resolving a ticket within the target, rather than a dashboard that assumes every unresolved ticket has failed or silently treats withdrawals as unobserved follow-up. This example uses synthetic service-desk records, not client or employer information.

![Estimated resolution and withdrawal probabilities and comparison with naive Kaplan–Meier curves](ticket-risk-curves.svg)

## Decision summary

| 14-day service measure | Standard | Priority |
| --- | ---: | ---: |
| Synthetic tickets | 700 | 700 |
| Observed resolved by day 14 | 305 | 434 |
| Observed withdrawn by day 14 | 166 | 94 |
| Administratively censored before day 14 | 61 | 66 |
| At risk immediately before day 14 | 181 | 123 |
| Resolution probability (Aalen–Johansen) | 46.65% | 66.83% |
| Ticket-bootstrap 95% interval | 42.63–50.51% | 63.21–70.64% |
| Withdrawal probability | 25.25% | 14.63% |
| Probability neither event has occurred | 28.10% | 18.54% |
| Raw observed resolutions / all tickets | 43.57% | 62.00% |
| Naive 1 − Kaplan–Meier treating withdrawal as censor | 56.14% | 73.97% |

The estimated difference in 14-day resolution probability is **20.19 percentage points** (bootstrap interval 15.52–26.04 points). The crude ratio is lower than the appropriate estimate because some tickets have insufficient follow-up. Conversely, treating withdrawal as censoring overstates resolution probability by **9.50 points for Standard and 7.14 points for Priority** at day 14.

For a proposed 60% service target, the naive measure places Priority at 74% and Standard at 56%. The competing-risk calculation shows a different margin: 67% and 47% respectively. The Standard queue would be the first place to investigate withdrawn tickets, staffing, and delays. This is a demonstration of how a reporting method changes the interpretation; the dataset is deliberately simulated with different underlying rates. It provides no evidence that assigning real tickets to priority status would improve outcomes.

## Data definition and reporting window

- 1,400 synthetic tickets (700 per cohort), opened uniformly from 1 October through 31 December 2025, including same-day openings at the cutoff.
- The generator assigns unique ticket IDs and creates independent latent resolution and withdrawal times with exponential rates per day: Standard (0.060, 0.030), Priority (0.105, 0.021). The earlier terminal outcome wins and the event time is rounded up to service-day buckets. This is an assumption of the generator, not of the non-parametric estimator.
- For each ticket, the observation ends at the earlier of the terminal event and 31 December 2025. No event after the reporting cutoff is used.
- Resolution and withdrawal are mutually exclusive absorbing outcomes. A withdrawn ticket cannot subsequently resolve within this ticket-life definition. A reopening would require a separately defined episode.
- A ticket still open at the cutoff is administratively right-censored. A ticket opened on the cutoff is retained as a day-zero censored record and leaves the risk set before day 1.
- The primary target is 14 days. The report also shows 7- and 30-day values; the latter has materially smaller risk sets (36 Standard and 11 Priority at day 30).

The input validation rejects duplicate IDs, unknown outcomes or cohort labels, dates outside the reporting interval, impossible duration or early administrative censor. Risk sets are constructed from the original ticket-level durations, not pre-aggregated dashboard totals.

## Method

The Aalen–Johansen estimator accounts for withdrawal as a competing terminal event. Let N(t) be the number of tickets still at risk just before day t, dR(t) the resolutions at day t, and dW(t) the withdrawals. Start with S(0−) = 1 and both cumulative incidences F_R(0−) and F_W(0−) = 0. For each integer day:

```text
F_R(t) = F_R(t−) + S(t−) × dR(t) / N(t)
F_W(t) = F_W(t−) + S(t−) × dW(t) / N(t)
S(t)   = S(t−) × [1 − (dR(t) + dW(t)) / N(t)]
N(t+1) = N(t) − dR(t) − dW(t) − censor(t)
```

All tied terminal events on a day share the same just-prior risk set. Censoring occurs after terminal events on that day. When no tickets remain at risk, the estimates stop changing. The daily audit table checks that the two cumulative incidences plus the event-free probability sum to one, and that risk counts reconcile between successive days.

The cause-specific Kaplan–Meier estimator for resolution alone treats withdrawal like censoring. Its complement estimates a hypothetical net event probability rather than the probability of resolution in the presence of withdrawal. We retain that calculation solely as a diagnostic comparator. The observed raw fraction uses all opened tickets in its denominator, even those not followed for the full horizon.

## Uncertainty and horizon sensitivity

The ticket-level nonparametric bootstrap resamples within each cohort (700 replicates with fixed, separate random seeds) and recalculates the entire daily curve. Intervals use interpolated 2.5th and 97.5th percentiles. The contrast interval subtracts independent cohort estimates at the same replicate index. These are pointwise intervals; they are not simultaneous confidence bands. Real clustered or repeated tickets would require an appropriate clustered bootstrap or variance estimator.

| Horizon | Standard resolution | Priority resolution | Standard withdrawal | Priority withdrawal |
| ---: | ---: | ---: | ---: | ---: |
| 7 days | 30.82% | 49.84% | 17.39% | 9.93% |
| 14 days | 46.65% | 66.83% | 25.25% | 14.63% |
| 30 days | 59.81% | 79.43% | 33.51% | 18.52% |

By day 30, the naïve 1 − KM rates are 81.58% and 95.39%, which increasingly diverge from the cumulative incidences. Small at-risk counts mean the far tail should not be used to set a service-level target without more mature follow-up. There is no comparison beyond 30 days in this report.

## Practical application

1. Define the resolution target, allowed terminal states and exact reporting cutoff before extracting data. Audit reopened tickets, status changes, and duplicate identifiers.
2. Report cumulative incidence of both successful resolution and withdrawal, plus the number at risk and sample size. Keep raw observed fractions as a reconciliation control rather than the SLA estimator.
3. Investigate Standard queue withdrawals and case complexity before changing triage policy. The groups in operational data may differ by severity or customer characteristics.
4. Repeat on a mature cohort and segment by service type to make sure the aggregate difference does not hide a change in case mix. Use the same event definitions and horizon.
5. Where censoring depends on service outcomes even after conditioning on recorded features, the estimator can be biased. Assess follow-up and consider inverse-probability-of-censoring methods where justified. The synthetic data use administrative censoring with independently generated opening dates; this is not guaranteed in operational records.

## Reproduce the analysis

Download the two Python files into the same directory. Python 3.10+ and the standard library are sufficient.

- [Analysis and deterministic generator](ticket_competing_risks.py)
- [Unit and regression tests](test_ticket_competing_risks.py)
- [Six-row horizon summary](ticket-risk-summary.csv)
- [Daily risk-set and cumulative-incidence ledger](ticket-risk-daily.csv)
- [Publication-ready SVG](ticket-risk-curves.svg)

```bash
python ticket_competing_risks.py --output-dir results
python -m unittest -v test_ticket_competing_risks.py
```

The script generates the synthetic tickets in memory, validates them, computes the daily curves and intervals, writes two CSVs and renders the SVG. CSV probabilities are fractions, not percentages. The report's rounded percentages are derived from those files. The 16 tests cover hand-calculated tied-event examples, competing events, censoring, invalid inputs, mass balance, independent risk-set reconciliation, bootstrap reproducibility, output integrity and regression estimates. They do not establish fitness for deployment on real service data.
