# Cohort retention and return to use
**Sample data.** These are generated account and event records for a workflow product. No customer data or client engagement is represented.

## The decision
A product analytics lead has room for one round of onboarding improvements. Should the team treat the Starter tier's post-signup drop as failed activation, or do enough previously active accounts return to justify a separate win-back investigation? The monthly report needs to distinguish those populations without counting repeated event deliveries as extra customers or incomplete months as churn.

## Reproduce

[Download runnable SQL, Python, sample data, charts and tests](cohort-retention-source.zip) · [Cohort data table](cohort-retention.csv).
From this directory, run `python3 run.py --out output` and `python3 -m unittest -v`. The loader/fixture generator needs only Python's standard library and SQLite window-function support (SQLite 3.25+). To reproduce the two figures, install the optional dependencies with `python3 -m pip install -r requirements.txt` and run `python3 figures.py`. Outputs are the synthetic source CSVs, the `retention.csv` table, and an `audit.json` receipt. The SQL can be used separately with normalized `accounts` and `events` tables. The event delivery ID is a unique logical event: repeated identical deliveries collapse; a conflicting payload fails before running the SQL.

## Definitions
- **Cohort:** UTC month of the first paid account start, not month of first successful use. The denominator retains every started account, including those that never succeed.
- **Activity retention:** the proportion with at least one successful workflow in the calendar month. Logins do not count. It is not survival, contract renewal, customer churn or revenue retention. Exported immature cells are blank and a fully observed month with no activity is a numeric zero.
- **Lifecycle:** active accounts are either active last month, active for the first time, or active again after at least one missed month (reactivated). M0 counts months since paid start, not a standardized first 30 days. Late-month starters have less exposure in M0.
- **Reporting seam:** snapshot date December 17, 2025, last complete ingested month November 30. The sample contains December events to prove they cannot fill immature cells. The completeness date is asserted by the caller; a production deployment should source it from an ingestion SLA and measure lateness separately. The analysis does not infer a subscription end or replace billing history.
- **Fair comparisons:** use February–August 2025 cohorts for all plotted M0–M3 points. Sum account counts before taking rates. Compare plan tiers descriptively, not as randomized groups.

## What the sample shows

![Cohort heatmaps for Starter and Team, with unobserved months hatched](cohort-retention-grid.png)

The later cohorts have fewer fully observed age months. A hatched cell must never be treated as zero.
| Tier | Paid starts | M0 active | M1 active | M2 active | M3 active | M3 first active | M3 reactivated |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Starter | 1,050 | 769 | 571 | 493 | 479 (45.6%) | 43 | 85 |
| Team | 490 | 440 | 384 | 347 | 340 (69.4%) | 8 | 42 |

![Month three composition: repeat, first success, reactivated, inactive](cohort-retention-lifecycle.png)

Of 479 Starter accounts active in M3, 85 had used the product before, missed M2 and came back; 43 made their first successful workflow in M3. The other 351 were active in both M2 and M3. A win-back message for the former is a different intervention from a first-workflow walkthrough for the latter. I'd instrument both populations separately first: use first successful workflow as an onboarding outcome, and return plus next-month repeat activity as the win-back outcome. Do not treat the sample tier difference as causal or lift expectations. If intended for allocation of spend, validate against recent real logs and randomized holdouts.

The full fixture includes 2,200 accounts and 23,755 event deliveries. The loader removes 427 identical re-deliveries. The tests compare the SQL to an independent account-set implementation across all cohort cells and exercise the denominator, duplicate/conflict handling, lifecycle buckets, and month-end gating. For real data, add validation of paid-start/tier histories and investigate late revisions before publishing month-end comparisons.
