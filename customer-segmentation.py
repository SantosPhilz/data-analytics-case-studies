"""Point-in-time customer segmentation on deterministic sample transaction data."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

CUTOFF = pd.Timestamp("2025-01-01")
WINDOW = 365
FOLLOWUP = 90
FEATURES = ["recency_days", "orders", "net_spend"]
SEED = 84217


def make_transactions(seed=SEED, n_customers=1200):
    """Illustrative mixed shopping behaviour, not observed customer records."""
    rng = np.random.default_rng(seed)
    rows = []
    order = 0
    start = CUTOFF - pd.Timedelta(days=WINDOW)
    # Differences in frequency, ticket size and propensity to stop shopping.
    rates = [1.8, 8.0, 20.0, 4.5]
    tickets = [45, 28, 62, 165]
    weights = [.37, .31, .22, .10]
    for number in range(n_customers):
        customer = f"C{number+1:04d}"
        kind = rng.choice(4, p=weights)
        active_until = int(rng.integers(210, 455)) if rng.random() < .28 else 455
        joined = int(rng.integers(0, 245)) if rng.random() < .30 else 0
        if joined >= active_until:
            continue
        rate = rates[kind] * rng.lognormal(0, .28)
        days = rng.integers(joined, active_until, size=rng.poisson(rate * (active_until-joined)/365))
        for day in sorted(days):
            order += 1
            date = start + pd.Timedelta(days=int(day))
            value = round(float(rng.lognormal(np.log(tickets[kind]), .45)), 2)
            order_id = f"O{order:06d}"
            rows.append((f"P{order_id}", customer, order_id, date, "purchase", value))
            if rng.random() < (.15 if kind == 3 else .07):
                refund_date = date + pd.Timedelta(days=int(rng.integers(1, 25)))
                rows.append((f"R{order_id}", customer, order_id, refund_date, "refund", round(value*rng.choice([.5, 1.]), 2)))
    frame = pd.DataFrame(rows, columns=["event_id","customer_id","order_id","date","event_type","amount"])
    # Simulate repeat ingestion: identical event IDs must not inflate transactions.
    replay = frame.sample(frac=.02, random_state=seed)
    return pd.concat([frame,replay], ignore_index=True).sample(frac=1,random_state=seed).reset_index(drop=True)


def clean_transactions(frame):
    required = {"event_id","customer_id","order_id","date","event_type","amount"}
    if not required.issubset(frame.columns):
        raise ValueError(f"Missing columns: {required-set(frame.columns)}")
    x = frame[list(sorted(required))].copy()
    x["date"] = pd.to_datetime(x["date"], errors="raise")
    x["amount"] = pd.to_numeric(x["amount"], errors="raise")
    if x.isna().any().any() or not np.isfinite(x["amount"]).all() or (x["amount"]<0).any():
        raise ValueError("Null, nonfinite or negative transaction values")
    if not x["event_type"].isin(["purchase","refund"]).all():
        raise ValueError("Unknown event type")
    x = x.drop_duplicates()
    if x["event_id"].duplicated().any():
        raise ValueError("Conflicting repeated event ID")
    purchases = x[x.event_type=="purchase"]
    if purchases.order_id.duplicated().any():
        raise ValueError("Multiple purchases for one order")
    refunds = x[x.event_type=="refund"]
    ref = refunds.merge(purchases[["order_id","customer_id","date","amount"]],on="order_id",how="left",suffixes=("","_purchase"),validate="many_to_one")
    if ref["date_purchase"].isna().any() or (ref.customer_id != ref.customer_id_purchase).any() or (ref.date < ref.date_purchase).any():
        raise ValueError("Refund is orphaned, misattributed or precedes purchase")
    sums = ref.groupby("order_id").amount.sum()
    if (sums > purchases.set_index("order_id").amount.reindex(sums.index)+.0001).any():
        raise ValueError("Refunds exceed original purchase")
    return x.sort_values(["date","event_id"]).reset_index(drop=True)


def rfm_features(frame, as_of=CUTOFF, window=WINDOW):
    """Order-origin lookback; only refunds known before the as-of date count."""
    as_of = pd.Timestamp(as_of)
    # Filter first: future corrections cannot alter an operational snapshot.
    old = clean_transactions(frame.loc[pd.to_datetime(frame.date) < as_of])
    purchase = old[(old.event_type=="purchase") & (old.date >= as_of-pd.Timedelta(days=window))].copy()
    refund = old[old.event_type=="refund"].groupby("order_id").amount.sum()
    purchase["net"] = purchase.amount-purchase.order_id.map(refund).fillna(0)
    # A fully refunded order still counts as a purchase interaction, but net spend is zero.
    f = purchase.groupby("customer_id").agg(last_purchase=("date","max"),orders=("order_id","nunique"),net_spend=("net","sum"))
    f["recency_days"] = (as_of-f.pop("last_purchase")).dt.days
    return f[FEATURES].sort_index()


def transformed(f):
    if (f[FEATURES] < 0).any().any():
        raise ValueError("Expected nonnegative RFM measures")
    return np.log1p(f[FEATURES].astype(float))


def fit_segments(f, seed=SEED):
    """Select k on pre-cutoff features only; resamples score the same customers."""
    if len(f)<25:
        raise ValueError("At least 25 eligible customers required")
    sc = StandardScaler()
    z = sc.fit_transform(transformed(f))
    rng = np.random.default_rng(seed)
    rows = []
    models = {}
    for k in range(2,7):
        model = KMeans(n_clusters=k,n_init=20,random_state=seed).fit(z)
        labels = model.labels_
        scores = []
        for b in range(12):
            idx = rng.choice(len(z),size=len(z),replace=True)
            z_b = z[idx]
            resampled = KMeans(n_clusters=k,n_init=10,random_state=seed+b+1).fit(z_b)
            scores.append(adjusted_rand_score(labels,resampled.predict(z)))
        min_share = float(np.bincount(labels).min()/len(z))
        row = dict(k=k,silhouette=float(silhouette_score(z,labels)),stability=float(np.median(scores)),min_share=min_share)
        rows.append(row)
        models[k] = model
    eligible = [r for r in rows if r["min_share"] >= .05 and r["stability"] >= .7]
    if not eligible:
        raise ValueError("No candidate passed minimum size and stability gates")
    best = max(eligible,key=lambda r:(r["silhouette"],-r["k"]))
    model = models[best["k"]]
    return model, sc, pd.DataFrame(rows), best["k"]


def future_behaviour(frame, customers, as_of=CUTOFF, followup=FOLLOWUP):
    as_of = pd.Timestamp(as_of)
    end = as_of + pd.Timedelta(days=followup)
    x = clean_transactions(frame.loc[pd.to_datetime(frame.date)<end])
    p = x[(x.event_type=="purchase") & (x.date>=as_of)].copy()
    refunds = x[x.event_type=="refund"].groupby("order_id").amount.sum()
    p["net"] = p.amount-p.order_id.map(refunds).fillna(0)
    g = p.groupby("customer_id").agg(future_orders=("order_id","nunique"),future_net=("net","sum"))
    return g.reindex(customers,fill_value=0)


def analyse(frame):
    f = rfm_features(frame)
    model,sc,diagnostics,k = fit_segments(f)
    f["cluster"] = model.predict(sc.transform(transformed(f)))
    # IDs ordered by the median historic net spend, not random k-means IDs.
    ordering = f.groupby("cluster").net_spend.median().sort_values().index
    f["segment"] = f.cluster.map({cid:f"S{i+1}" for i,cid in enumerate(ordering)})
    f = f.join(future_behaviour(frame,f.index))
    f["purchased_again"] = f.future_orders>0
    result = f.groupby("segment").agg(customers=("orders","size"),median_recency=("recency_days","median"),
         median_orders=("orders","median"),median_net=("net_spend","median"),net_total=("net_spend","sum"),
         followup_rate=("purchased_again","mean"),followup_net_per_customer=("future_net","mean"))
    result["customer_share"] = result.customers/len(f)
    result["revenue_share"] = result.net_total/result.net_total.sum()
    # Wilson intervals for observed repurchase proportions, not causal lift.
    p = result.followup_rate
    n = result.customers
    z = 1.96
    center = (p+z*z/(2*n))/(1+z*z/n)
    half = z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    result["followup_low"] = center-half
    result["followup_high"] = center+half
    return f,result,diagnostics,k


def create_chart(summary, path):
    """Produce a compact accessible SVG from the actual output table."""
    labels = [str(x) for x in summary.index]
    height = 145 + 65 * len(labels)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" viewBox="0 0 1000 {height}" role="img" aria-labelledby="title description">',
             '<title id="title">Customer share, net sales share and 90-day repeat purchase</title>',
             '<desc id="description">Synthetic sample. Bars represent proportions, thin range lines show Wilson confidence intervals for repeat purchase.</desc>',
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             '<g font-family="Arial,sans-serif" fill="#192c40">',
             '<text x="34" y="34" font-size="24" font-weight="bold">Customer segmentation | RFM and repeat purchase</text>',
             '<text x="34" y="58" font-size="14">Sample transactions · 365-day historic window · 90-day follow-up</text>']
    cols = [(156,"Customer share","customer_share","#5b7d99"),(434,"Net sales share","revenue_share","#145e75"),(712,"Repeat purchase","followup_rate","#94623b")]
    for x,label,key,color in cols:
        parts.append(f'<text x="{x}" y="91" font-size="16" font-weight="bold">{label}</text>')
        parts.append(f'<text x="{x}" y="112" font-size="12">0%</text><text x="{x+208}" y="112" font-size="12" text-anchor="end">100%</text>')
    for i, (segment,row) in enumerate(summary.iterrows()):
        y=128+65*i
        parts.append(f'<text x="34" y="{y+17}" font-size="18" font-weight="bold">{segment}</text><text x="34" y="{y+35}" font-size="13">n={int(row.customers)}</text>')
        for x,label,key,color in cols:
            value=row[key]
            parts.append(f'<rect x="{x}" y="{y}" width="208" height="16" rx="3" fill="#edf1f3"/>')
            parts.append(f'<rect x="{x}" y="{y}" width="{208*value:.2f}" height="16" rx="3" fill="{color}"/>')
            if key=="followup_rate":
                lo=x+208*row.followup_low
                hi=x+208*row.followup_high
                parts.append(f'<path d="M {lo:.2f} {y+21} H {hi:.2f}" stroke="#192c40" stroke-width="2"/><path d="M {lo:.2f} {y+17} V {y+25} M {hi:.2f} {y+17} V {y+25}" stroke="#192c40" stroke-width="2"/>')
                label=f"{value:.1%} ({row.followup_low:.1%}–{row.followup_high:.1%})"
            else:
                label=f"{value:.1%}"
            parts.append(f'<text x="{x}" y="{y+41}" font-size="14">{label}</text>')
    parts.append('</g></svg>')
    path.write_text("\n".join(parts)+"\n",encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("segmentation-output"))
    parser.add_argument("--input",type=Path,help="CSV with the same event schema; followup must be complete")
    args = parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    frame = pd.read_csv(args.input) if args.input else make_transactions()
    if not args.input:
        frame.to_csv(args.out/"sample_transactions.csv",index=False)
    members, summary, candidates, k = analyse(frame)
    members.to_csv(args.out/"segment_members.csv")
    summary.to_csv(args.out/"segment_summary.csv",float_format="%.8f")
    candidates.to_csv(args.out/"cluster_selection.csv",index=False,float_format="%.8f")
    create_chart(summary,args.out/"customer-segmentation.svg")
    print(summary.round(3).to_string())
    print("\nCandidate diagnostics:\n", candidates.round(3).to_string(index=False))
    print(f"Selected k={k}; eligible customers={len(members)}; raw rows={len(frame)}")


if __name__ == "__main__":
    main()
