# Fashion retail return economics and margin reconciliation

**Business intelligence · data engineering · commercial analytics**

[Open the live dashboard](https://santosphilz.github.io/fashion-returns-dashboard.html) · [Offline dashboard HTML](fashion-returns-dashboard.html) · [Contribution bridge](outputs/contribution-bridge.svg) · [Cohort results CSV](outputs/cohort-summary.csv) · [Validation record](outputs/validation.json)

This is a reproducible **synthetic retail sample**, not work for a retailer or a claim about a real business. It represents a retailer selling dresses, footwear, outerwear, tops and accessories through three channels. All figures below are outputs from the included simulated shipment and return records.

## The decision

Merchandising and operations need to decide which category and channel to investigate for return prevention, while finance needs to reconcile the effect of returns against merchandise revenue and contribution. A large number of returned units does not necessarily mean a large financial loss: return condition, unit cost, refunds and processing charges change the economics.

The dashboard is designed to answer four questions:

1. How much revenue and contribution remain after received returns?
2. Which categories have high *unit* return rates, rather than simply high sales?
3. How does merchandise revenue reversal, inventory cost recovery and return processing reconcile to contribution?
4. Which reported return reasons and channels need a closer look? Which requested returns and cash refunds are still outstanding?

![Reconciled contribution bridge for mature synthetic shipments](outputs/contribution-bridge.svg)

## Results: mature shipment cohorts

Cutoff: **15 November 2026**. The default view includes January–September 2026 shipment cohorts, at least 45 days after the end of their shipment month. October and November have insufficient follow-up; they remain available through an explicit dashboard control.

| Metric | Result | Definition |
|---|---:|---|
| Accepted shipment lines | 2,232 | Mature, non-quarantined shipment lines |
| Shipped units | 2,783 | Sum of shipment quantities |
| Gross merchandise revenue | $194,348.90 | After discounts, before received returns |
| Received returned units | 522 | Units received by the cutoff |
| Unit return rate | 18.76% | Received units / shipped units |
| Merchandise revenue reversed | $39,941.40 | Actual processed return entitlement, not an additional cash expense |
| Net merchandise revenue | $154,407.50 | Gross less revenue reversals |
| Recoverable inventory cost | $17,032.08 | Restockable units × original unit cost |
| Return processing | $3,935.00 | Allocated direct return costs |
| Shipment contribution before returns | $91,499.06 | Gross less original COGS and outbound fulfillment |
| Contribution after returns | $64,654.74 | Reconciled through the contribution bridge |
| Contribution / net revenue | 41.87% | Contribution, not accounting operating profit |

The mature-cohort contribution falls by **$26,844.32** after returns. Recovery of inventory cost partially offsets the merchandise reversal. Adding cash refunds to the revenue reversal would double-count the same obligation.

### Which category warrants investigation?

| Category | Shipped units | Received units | Unit return rate | Net revenue | Contribution |
|---|---:|---:|---:|---:|---:|
| Footwear | 555 | 160 | 28.83% | $37,681.00 | $15,518.54 |
| Dresses | 676 | 150 | 22.19% | $37,806.50 | $15,455.61 |
| Tops | 774 | 125 | 16.15% | $27,236.10 | $10,558.90 |
| Outerwear | 382 | 58 | 15.18% | $40,662.50 | $18,904.30 |
| Accessories | 396 | 29 | 7.32% | $11,021.40 | $4,217.39 |

Footwear is the first investigation priority: it has the highest observed return rate and 105 of its 160 received returns are coded as fit or sizing. Footwear and dresses together account for 67.0% of the mature-cohort merchandise reversal. Across all categories, fit or sizing accounts for 56.5% of received units.

The Marketplace channel has a higher observed return rate (25.31%) than Web (22.21%) or Store (10.76%). That is an investigation signal, not evidence that the channel itself causes returns; product mix, prices, shipping policies and customer composition can differ. The recommended next step is a targeted review of footwear size guidance and SKU-level feedback, followed by a randomized product-page experiment if warranted. The primary KPI would be mature received return rate, with conversion and contribution as guardrails.

### Operational backlog

With immature cohorts included, 363 more shipment lines and 463 more shipped units enter the view. Their observed return rate is not comparable yet: future requests and unreceived returns have not fully matured. At the cutoff these recent cohorts have 16 requested-but-not-received units and $851.40 of recognized refund obligations not yet settled in cash.

## Method and controls

### Grain, dates and policy

- Shipment file: one synthetic shipment line, with a unique line ID and associated single-line order ID. Units may be greater than one. The unit selling price is net of item discounts. All money is stored as integer US cents.
- Returns file: one return ID per partial return, linked to a shipment line. Multiple valid return IDs can refer to the same line. Request, receipt and refund dates are separately represented.
- The assumed return window is 30 days from shipment. A request on or before the cutoff is observed. A return contributes to revenue reversal when received by the cutoff; later receipts remain open. Cash settlement is included only when its refund date is on or before the cutoff.
- The 45-day threshold is a practical cohort comparison rule (month end plus 45 days), **not** a guarantee that every return or refund is complete. Cash obligations and open unit counts remain visible.
- Results are based on effective dates in the simulated extract, rather than a reconstruction of what a historical warehouse knew at a previous ingestion timestamp. No actual source-system history is asserted.

### Financial reconciliation

For each accepted shipment line:

```text
gross revenue = shipped units × discounted unit price
revenue reversal = previously sold units received back × unit price
net revenue = gross revenue − revenue reversal

pre-return contribution = gross revenue − original merchandise cost − outbound allocation

post-return contribution =
    pre-return contribution
    − revenue reversal
    + restockable units × original unit cost
    − direct return processing cost

cash refunded + outstanding refund obligation = revenue reversal
```

Recoverable inventory cost means the original cost of returned units classified as restockable in the sample. It is not revenue and does not guarantee their subsequent sale.

Only direct merchandise cost, outbound fulfillment and return processing are included. Fixed expenses, payment and marketplace fees, taxes, inbound freight, markdowns on returned inventory, and restocking resale timing are excluded. Results should not be called accounting profit.

### Data quality and audit

The deliberately seeded source extract has 2,600 shipment lines and 630 return records. The pipeline:

- removes 23 identical retry rows by return ID;
- excludes 25 request rows dated after the cutoff;
- flags one conflicting return ID rather than choosing an arbitrary version;
- identifies one orphan return and quarantines affected shipment lines for over-return, refund mismatch, invalid policy date, conflicting return and invalid restock quantity;
- excludes the five quarantined shipment lines ($390.40 gross shipment value) from **all** financial and operational metric denominators, leaving 2,595 accepted shipment lines.

A conflicting or implausible return tied to a known shipment makes that line unreliable, even if the original sale was valid. Exclusion avoids overstating contribution through silent partial repair. Orphan returns cannot be assigned to an observed shipment; they are separately reported. The global quality panel remains unchanged by dashboard filters.

The SQL audit independently derives accepted lines and all measure totals from the original CSVs, including its own duplicate, conflict and over-return checks. It reconciles to the Python implementation across every month × category × channel × maturity group at two different cutoffs.

## Use the dashboard

1. Open the standalone HTML file in a modern browser. No internet access or JavaScript library is required.
2. Select month, category or channel. Every visual and table uses the same filtered shipment population.
3. Include immature cohorts only when examining outstanding returns or refund processing. Do not compare their return rates directly with mature cohorts.
4. Export the filtered cohort CSV for further analysis in Excel, Power BI or Tableau. Exported monetary values remain cents to avoid silent rounding; the dashboard formats them in dollars.

## Reproduce the analysis

Python 3.10+ and SQLite (Python standard library) are sufficient for the pipeline and audit; Node.js 18+ runs the dependency-free dashboard logic checks.

```bash
python returns_pipeline.py                # reconcile the included CSVs
python -m unittest -v test_returns.py    # unit tests + independent SQLite audit
python build_dashboard.py                # embed freshly calculated data
node test_dashboard.js                   # DOM contract, filtering, CSV, empty selections
```

To regenerate the deterministic synthetic inputs: `python returns_pipeline.py --generate-inputs`. To change the as-of date: `python returns_pipeline.py --cutoff 2026-06-30`, then rebuild the dashboard. The independent audit test expects the published default input and cutoff; restore the default with `python returns_pipeline.py` before rerunning it.

The optional browser regression script `test_dashboard.py` needs Playwright and its installed Chromium browser. Install it separately if wanted; the core analysis has no browser dependency.

### Data model and output files

| Path | Purpose |
|---|---|
| `data/shipments.csv` | Synthetic shipment lines, discounted selling price, cost, channel, category |
| `data/returns.csv` | Synthetic partial return records, timings, restock status, refund and cost |
| `returns_pipeline.py` | Source validation, integer-cent ledger, cutoff rules, aggregation |
| `reconciliation.sql` | Independent SQLite calculation against the CSV inputs |
| `test_returns.py` | Regression and accounting identities, two-cutoff SQL parity |
| `dashboard-template.html` / `build_dashboard.py` | Responsive HTML/JS dashboard and deterministic data embedding |
| `test_dashboard.js` | Automated dashboard state, chart and CSV checks; exports the static bridge |
| `test_dashboard.py` | Optional real-browser UI regression |
| `outputs/cohort-summary.csv` | Aggregated data at shipment month × category × channel grain |
| `outputs/dashboard-data.json` | Dashboard-ready cube and quality totals |
| `outputs/quarantine.csv` | Exception reason and synthetic identifiers, for review |
| `outputs/validation.json` | Mature-cohort totals and global quality accounting |
| `outputs/contribution-bridge.svg` | Static visual calculated by the dashboard itself |

## Limitations and production extension

This sample intentionally includes no personal information, actual retailers, customer data or proprietary business records. The category and channel return rates were generated to be realistic enough for testing, not calibrated against industry data. No result should be generalized beyond these inputs.

For production, retain time-stamped event versions instead of mutable snapshots, reconcile actual cash settlement to finance, apply jurisdiction-specific refund/tax treatment, track partial shipments and exchange orders, distinguish resellable stock from goods awaiting inspection, and add calibrated SKU-level cohorts. A randomized intervention would be needed to estimate whether new size guidance reduces returns.
