# Subscription revenue bridge and retention diagnostics

**Data:** deterministic synthetic subscription events. All account IDs, prices and activity are fabricated. No client or employer records are used.

## Decision brief

A subscription business can report rising monthly recurring revenue (MRR) even while its existing customers are spending less. The task is to determine whether growth is supported by retained accounts or depends on continued acquisition and reactivation, and to establish whether a month-close report changes materially after delayed cancellation records arrive.

**Recommendation for this sample:** investigate churn and downgrades before treating headline MRR growth as evidence of healthy retention. Prioritize a cancellation-timing review and introduce a monthly revenue reconciliation with an explicit data cutoff. Keep acquisition and reactivation visible as separate sources of growth rather than attributing them to existing-account retention.

![Four-panel chart of MRR, retention, June revenue bridge and monthly reporting revisions](subscription-bridge.svg)

## Results

The sample contains 2,439 raw event records, 2,402 distinct event IDs, 37 exact retries and 968 fabricated accounts with 1,295 subscription lines. Each month is calculated using the data known on 31 July 2025, allowing month-to-month balances to reconcile on the same information set.

| Month (2025) | Opening MRR | Closing MRR | Net revenue retention | Gross revenue retention | Active closing accounts |
| --- | ---: | ---: | ---: | ---: | ---: |
| January | $56,986 | $57,965 | 95.26% | 94.23% | 606 |
| February | $57,965 | $60,405 | 95.28% | 94.36% | 623 |
| March | $60,405 | $63,172 | 94.97% | 93.55% | 647 |
| April | $63,172 | $65,895 | 94.30% | 93.07% | 682 |
| May | $65,895 | $68,744 | 92.38% | 91.27% | 698 |
| June | $68,744 | $70,881 | 93.08% | 91.94% | 723 |

From the January opening balance to the June closing balance, recurring revenue increases by $13,895 (24.38%). At the same time, net retention is below 100% in every month; May is the weakest at 92.38%, with 59 fully churned accounts. Growth in the total balance should not be confused with retained revenue growth. These are monthly opening-cohort measures, not a six-month fixed-cohort retention rate.

### Explain the June change

| Movement | Accounts | Change in normalized monthly revenue |
| --- | ---: | ---: |
| Opening balance | 698 | $68,744 |
| New | 53 | +$5,192 |
| Reactivation | 22 | +$1,704 |
| Expansion | 47 | +$780 |
| Contraction | 41 | −$553 |
| Churn | 50 | −$4,986 |
| Unchanged opening accounts | 560 | $0 |
| Closing balance | 723 | $70,881 |

The net change is +$2,137. New and reactivated accounts contribute +$6,896, compensating for a $4,759 decline among opening accounts (expansion minus contraction and churn). On the same opening cohort, $63,985 remains after net expansion/contraction/churn: $63,985 / $68,744 = 93.08% NRR. Gross retention removes the $780 expansion, giving $63,205 / $68,744 = 91.94%.

This distinction gives a commercial team something concrete to review. Acquisition volume is not the first metric to revisit here; existing-account losses are.

## Reporting lag and restatements

A close is not defined only by when a change took effect. It also depends on when that change was recorded. Each simulated close is recomputed using a booking cutoff on the second calendar day of the next month, then with the common 31 July cutoff.

| Reporting month | First booked closing MRR | Restated closing MRR | Change |
| --- | ---: | ---: | ---: |
| Jan | $58,519 | $57,965 | −$554 |
| Feb | $61,498 | $60,405 | −$1,093 |
| Mar | $63,880 | $63,172 | −$708 |
| Apr | $66,256 | $65,895 | −$361 |
| May | $69,257 | $68,744 | −$513 |
| Jun | $72,102 | $70,881 | −$1,221 |

For example, June NRR was 94.86% at the simulated close but 93.08% after the common cutoff. The booked report overstates June closing MRR by $1,221 (1.72% of restated MRR). These deltas are caused by the fixture's delayed events and revisions, including cancellations, not by a change in the method. Independently booked monthly balances need not chain because each month used a different information cutoff. The consistent restated view does chain. The later cutoff is still an as-of snapshot, not proof no further corrections could arrive.

A finance/reporting pipeline should store both original reports and subsequent adjustments, publish the cutoff date, and investigate a material variance threshold agreed with the owner. This sample uses no threshold to automatically accept or write off a discrepancy.

## Data model

A raw event is a complete replacement state for an individual subscription from its effective date; it is not a payment or incremental amount.

| Field | Role |
| --- | --- |
| event_id | Unique immutable event identifier; exact transport retries are discarded |
| account_id, subscription_id | Subscription belongs to one account; customer-level classification nets subscription changes before identifying churn |
| effective_date | Date the new state takes effect |
| known_on | Date the information became available to reporting |
| revision | Positive sequence number for a subscription and effective date; highest known revision wins |
| amount_cents, cadence_months | Recurring contractual total in cents; monthly (1) or annual (12), normalized to exact monthly cents |
| mrr_cents | Normalized nonnegative monthly amount stored in SQLite; zero means inactive |

Conflicting event IDs, duplicate business revisions under separate IDs, invalid calendar dates, mixed account ownership, negative amounts and annual amounts with fractional monthly cents are rejected rather than silently coerced. Currency is fixed to USD in the sample. All amounts are represented as integer cents to eliminate floating-point reconciliation errors.

The history begins in October 2024. The example uses October through December states before the first reporting month to distinguish known prior activity from new accounts.

## Calculation

For each complete calendar month, filter to records known by the reporting cutoff and effective before the following month. In SQL, first use a partitioned `ROW_NUMBER()` to retain the highest observed revision of each effective-date state. Then select the latest state of each subscription separately at opening and closing (strictly before each boundary). Aggregate subscriptions at account level, and compare the two balances.

| Classified movement | Rule |
| --- | --- |
| New | Zero opening balance, positive closing and no earlier positive state in available history |
| Reactivation | Zero opening, positive closing and at least one known positive state before opening |
| Expansion | Positive opening and closing greater than opening |
| Contraction | Positive closing below a positive opening |
| Churn | Positive opening and zero closing |
| Unchanged | Positive opening and equal closing |
| Not represented | Both endpoints zero; transient starts and cancellations inside the month are outside this endpoint measure |

Because the classification happens at account level, cancellation of an add-on on an otherwise active account is contraction, not full churn. A plan migration that exactly offsets another subscription is unchanged. Scheduled future records are not included simply because they were known early.

Each account belongs to a single movement class. Its change is closing minus opening:

```
closing = opening + new + reactivation + expansion + contraction + churn
NRR = 100 * sum(closing for accounts with opening > 0) / opening
GRR = 100 * sum(min(opening, closing) for accounts with opening > 0) / opening
```

Contraction and churn are signed negative. Zero opening MRR yields a missing retention ratio, not zero or division by zero. No new or reactivated account with zero opening MRR enters these retention ratios. The account-count identity is also checked: closing active accounts = opening active accounts + new + reactivated − churned.

A second implementation replays canonical events by effective date in Python without relying on SQL windows. It checks every account row at two reporting cutoffs for each of the six months.

## Operational use

1. Publish monthly MRR alongside NRR, GRR, churn amount and account count; do not make a retention claim from MRR alone.
2. Run an account-level reconciliation to trace each movement back to the effective and known dates and the accepted revision. Review high-value churn and contraction separately (with appropriate customer-data permissions in a real environment).
3. Store the date of the original report with the later restated value and investigate differences. Do not silently overwrite prior reports.
4. Schedule a data completeness check at month close, validate row counts and stable subscription ownership, and reconcile the opening balance against the previous month's closing balance at the same cutoff.

## Reproduce

From this project directory, with Python 3.10+ and SQLite 3.25+ (via Python's standard library):

```bash
python subscription_bridge.py
python -m unittest -v
```

The analysis runs without external packages, credentials or network access. The deterministic seed is 5107 and can be changed with `--seed`. Specify an output directory with `--out`; the default is `results/`.

To recreate the chart from the default outputs, use matplotlib (3.6+):

```bash
python -m pip install matplotlib
python plot_bridge.py
```

| File | Purpose |
| --- | --- |
| [subscription_bridge.py](subscription_bridge.py) | Fixture generator, in-memory SQLite ingestion, validation, reconciliation and CSV export |
| [bridge.sql](bridge.sql) | As-of state selection and account movement calculation |
| [test_subscription_bridge.py](test_subscription_bridge.py) | 21 executable unit and integration tests |
| [plot_bridge.py](plot_bridge.py) | Rebuild the four-panel chart from CSV |
| [monthly_bridge.csv](results/monthly_bridge.csv) | Six months of reconciled output; amounts in cents |
| [restatement_audit.csv](results/restatement_audit.csv) | First booked vs later restated output |
| [ingest_audit.csv](results/ingest_audit.csv) | Exact retry and ledger validation counts |

The runnable generator also exports full synthetic event data and individual account movements to the output directory so each amount is auditable. Those larger generated files are intentionally not committed.

## Validation and limitations

All 21 automated tests pass, including revision conflicts, annual normalization, exact retries, ownership, effective-date/known-date separation, month boundaries, partial cancellation, reactivation and denominator rules. SQL and the independent replay agree on all 12 month/cutoff pairs; all six restated balances reconcile, including the five adjoining month boundaries. The chart is regenerated from the reported CSV output, and its SVG is validated.

MRR is a normalized contractual recurring amount; it is not billed revenue, recognized revenue, cash collected or profitability. The monthly endpoint method omits transient within-month churn and reinstatements if both endpoints are zero. Reactivation depends on the known history, and “new” may be misclassified if earlier records are unavailable. The synthetic population is not representative and does not establish a causal driver of churn or predict future revenue. A production ledger must handle discounts, free trials, proration, currencies, retries whose metadata differs, missing historical states, timezone policy, and accounting-system reconciliation.
