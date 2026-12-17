# Decision briefs

Three examples of how an analyst can turn a reported metric into a decision. Figures come from the linked sample datasets, not from company records.

## Operations | Investigate a service-level miss

**Question.** Which region and month should the fulfillment team review first?

**Finding.** In South, August was the lowest month at 57.5% on time (23 of 40 delivered orders), below the 90% target. The rate uses delivered orders as its denominator and does not treat undelivered orders as late arrivals.

**Next step.** Reconcile dispatch and delivery timestamps, then break the 17 late deliveries down by route and carrier. The dashboard identifies where to start; it does not identify a cause.

[Dashboard](fulfillment-dashboard.html) · [KPI data](fulfillment-kpis.csv) · [Excel workbook](fulfillment-workbook.xlsx)

## Marketing | Decide what to test before reallocating spend

**Question.** Does the strongest paid channel justify a budget increase?

**Finding.** In the February click cohort, Search / South generated $6,950.18 in attributed net revenue on $2,273.95 of spend, or 3.06× ROAS. The report assigns each order to one eligible paid click and compares equally mature cohorts.

**Next step.** Use that segment for a controlled test rather than moving budget on attribution alone. Predefine incremental net revenue and account for margin before evaluating a larger rollout.

[Campaign analysis](marketing-report.md) · [Attribution SQL](marketing-metrics.sql)

## Monitoring | Check whether reported progress survives attrition

**Question.** Does the improvement hold when comparing the same respondents?

**Finding.** In Region A, reported service completion increased 29.9 percentage points across all respondents, versus 22.0 points in the matched group. Both estimates improved, but the size depends on who is included.

**Next step.** Compare follow-up coverage and prior outcomes for respondents and nonrespondents before reporting the change. Use both figures rather than interpreting either as causal impact.

[Monitoring workbook](Monitoring_Sample.xlsx) · [Methods](monitoring-workbook.md)
