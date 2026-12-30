# Customer segmentation and behavioural analytics

**Decision:** Which customer groups should receive a retention pilot and which should be protected from excessive discounting?

This working sample models transaction-level shopping behaviour in Python. All transaction records, customer identifiers, values and findings are synthetic; no customer or client records are included. Amounts are expressed in currency units (CU). The reporting date is 1 January 2025.

![Customer and revenue shares with 90-day repeat purchase rates](customer-segmentation.svg)

## Findings and recommended actions

Of 1,200 simulated customer IDs, 1,091 made at least one purchase in the 365-day measurement window. The other IDs are not assumed to be active customers and are excluded from this segmentation. A two-cluster solution was preferred to more complex alternatives.

| Measure | S1 — occasional / inactive | S2 — established frequent |
| --- | ---: | ---: |
| Customers | 585 | 506 |
| Share of eligible customers | 53.6% | 46.4% |
| Median days since purchase | 96 | 16.5 |
| Median purchase orders | 3 | 12 |
| Median net spending (CU) | 113.78 | 750.28 |
| Share of historical net spending | 16.5% | 83.5% |
| 90-day repeat purchase rate | 41.2% | 76.9% |
| 95% Wilson interval | 37.3–45.2% | 73.0–80.3% |
| 90-day net spend/customer (CU) | 35.84 | 175.59 |

S1 accounts for more than half of eligible customers but contributes less than one-fifth of historic net sales. Its lower subsequent purchase rate makes it a reasonable audience for a low-cost win-back trial. S2 is the smaller but higher-frequency group; avoid blanket discounts and start by testing service reminders, stock notifications or offers tied to relevant prior purchases.

The 35.7 percentage-point follow-up gap is an observed difference within the sample, **not an estimate of treatment effect**. Neither segment's response to a campaign is known. Randomize a no-contact or normal-contact control within each segment, compare incremental contribution after incentive and contact costs, and monitor returns and opt-outs. Do not book the projected difference in spending as campaign revenue.

## Method and controls

1. Build the customer snapshot from purchases between 2 January and 31 December 2024. The window is inclusive at the start and exclusive of the reporting date.
2. Remove exact ingestion replays by event ID. Conflicting IDs, orphan refunds, refunds in excess of purchase value, negative values and refunds attributed to another customer are rejected.
3. Derive recency from the most recent purchase, frequency from distinct orders, and monetary value from purchase value less associated refunds known strictly before the reporting date. A fully refunded purchase remains an interaction but contributes zero net spending. Refunds for purchases originating before the lookback do not reduce its order-cohort revenue.
4. Apply log(1+x) to RFM measures and standardize them before fitting k-means. Test k=2 through k=6; retain partitions with every segment at least 5% of the eligible population and median bootstrap adjusted Rand index at least 0.70. Of eligible candidates, choose the highest silhouette score. For each of 12 bootstrap repetitions, fit a model on resampled standardized rows and predict membership for the original population to compare labels. This is a stability diagnostic, not cross-validation of the future outcome.
5. Freeze membership from the snapshot; separately evaluate purchase orders from 1 January to 31 March 2025, including refunds associated with those orders only if observed before 1 April. No future order, return or outcome enters feature engineering or cluster selection. IDs with no observed future purchase receive zero follow-up orders and net sales.

| k | Silhouette | Median bootstrap ARI | Smallest segment share | Eligibility |
| ---: | ---: | ---: | ---: | --- |
| 2 | 0.423 | 0.951 | 46.4% | Selected |
| 3 | 0.342 | 0.942 | 28.6% | Eligible |
| 4 | 0.354 | 0.833 | 16.1% | Eligible |
| 5 | 0.311 | 0.801 | 17.6% | Eligible |
| 6 | 0.299 | 0.645 | 11.7% | Stability gate not met |

The simplest candidate achieved both the strongest separation and the most stable membership. This avoids creating smaller audience groups when their additional distinction is not supported by the sample.

## Reproduce the analysis

Tested with Python, pandas 2.2.3, NumPy 2.3.5 and scikit-learn 1.8.0. No external API or credentials are required.

```bash
python -m pip install pandas==2.2.3 numpy==2.3.5 scikit-learn==1.8.0
python customer-segmentation.py --out segmentation-output
python -m unittest -v test_customer_segmentation.py
```

[Python analysis and transaction generator](customer-segmentation.py) · [15 automated tests](test_customer_segmentation.py) · [Segment output CSV](customer-segmentation-summary.csv) · [Selection diagnostics CSV](customer-segmentation-diagnostics.csv)

The program writes an auditable transaction fixture, customer memberships, segment summary, model-selection diagnostics and an accessible SVG chart. To analyse another compatible dataset, pass `--input transactions.csv`. The required columns are `event_id`, `customer_id`, `order_id`, `date`, `event_type` (purchase/refund) and nonnegative `amount`. Supply full transaction history needed to match refunds, a complete follow-up period, consistent currency and reliable customer IDs; the program cannot establish source-system completeness from the provided CSV. For different reporting dates, update the cutoff and verify cohort coverage.

## Deployment considerations

The generated records contain no product categories, margin, contact permission, seasonality or acquisition-channel history. In a real deployment, test an RFM rules-based baseline, monitor feature and membership drift over several reporting dates, reconcile net sales against financial records, and retain the prior cluster definitions if the new partition is not stable. Segment assignment should support decisions about pilot design, never determine individual eligibility for essential services.

The intervals describe sample proportions under a binomial approximation. Customers' true purchase propensities and campaign responses are not identified by clustering. The analysis is a reproducible behavioural segmentation sample, not a claim about a real market.
