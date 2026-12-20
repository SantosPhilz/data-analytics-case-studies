# When the shelf is empty, sales stop measuring demand

A retail replenishment analysis using synthetic data. The question for an inventory planner is whether to exclude stockout days when estimating reorder demand, and which items should move to the new rule first.

**Recommendation:** Test the adjusted rule first on a small group of four- and seven-day lead-time items. Keep two-day items on the current rule while investigating whether a more granular signal, such as when a shelf emptied, would help. Set a holding-cost cap before starting a store pilot.

## Forward backtest

The policies start with the same inventory and follow the same rule for 56 warm-up days. Each then orders against the same 140 future days of demand and promotions for 24 items (3,360 item-days per policy). Orders placed today arrive at opening after a fixed lead time of two, four or seven days. The two policies use the same buffer and visible promotion schedule; what changes is how they estimate demand from prior sales:

- **Observed sales:** averages recorded sales, including days when the product was unavailable.
- **Stockout-adjusted:** excludes days when recorded sales reached opening stock, including zero-stock days. It groups by promotion status first and falls back when the group has fewer than three eligible observations. Selling the last unit is not proof of lost sales; the exclusion is intentionally conservative.

Forecasts never see the day’s actual demand. Simulated demand is used after the decision to score fill rate and lost units. Results compare alternatives on the same demand tape, not sales under one policy against sales under the other.

| Metric, seed 1729 | Observed sales | Stockout-adjusted |
| --- | ---: | ---: |
| Units filled / units demanded | 78.99% | 89.78% |
| Promotion fill rate | 63.08% | 84.69% |
| Units missed | 14,068 | 6,840 |
| Mean ending units per item-day | 4.80 | 7.70 |
| Simulated holding cost | 1,934.52 | 3,103.44 |
| Simulated holding cost + lost margin | 37,104.52 | 20,203.44 |

The pooled result hides the decision that matters: the two-day segment lost 0.41 percentage points of fill rate in the featured run. Across ten fixed seeds, short-lead fill rate fell in all ten (median −1.99 points). For four- and seven-day items it improved in all ten (median +4.80 and +19.28 points). These are sensitivity runs under one generator, not statistical confidence intervals or independent evidence about actual stores.

![Sample fill-rate changes by lead time. Median: −1.99 points at two days, +4.80 at four, +19.28 at seven.](inventory-lead-time.svg)

## Assumptions and next check

The cost trade-off uses 0.12 per unit held per day and 2.50 per missed unit, in illustrative currency units. Quantities are integer units. There are no supplier minimums, spoilage, stock transfers, substitutions, delayed receipts, or terminal inventory valuation. The forecast is a simple rolling average, not a fully specified censored-demand model: discarding censored days can still bias the estimate if high-demand days sell out more often. A real pilot should reconcile shelf availability with transaction and receiving logs, evaluate heterogeneous supplier delays, and compare the adjusted rule to a baseline whose buffer is tuned on a separate validation period. Do not treat these sample results as realized savings.

## Reproduce

Python 3.10+; no third-party packages.
Download the [runnable source, sample outputs, and tests](inventory-replenishment-source.zip), unzip it, and run these commands from the extracted project directory.

```sh
python -m unittest -v
python backtest.py --out output
python sensitivity.py --out output
python chart.py --out output
```

The daily CSV contains the policy, SKU, lead time, observed sales, simulated demand and lost units, and inventory and cost fields. The JSON reports overall, promotional and lead-time segments. The sensitivity CSV shows adjusted-minus-baseline deltas for each seed and lead-time segment; for costs, a negative delta favors the adjusted policy.
