"""Reconcile synthetic fashion retail shipments and returns as of a cutoff.

Amounts are integers in cents. A received return reverses merchandise revenue
whether or not cash has been refunded; restockable inventory recovers its cost.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import json
import random
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CUTOFF = date(2026, 11, 15)
MATURITY_DAYS = 45
CATEGORIES = ("Dresses", "Footwear", "Outerwear", "Tops", "Accessories")
CHANNELS = ("Web", "Store", "Marketplace")
REASONS = ("Fit / sizing", "Changed mind", "Quality issue", "Not as described", "Other")
SALE_FIELDS = ("line_id", "order_id", "ship_date", "category", "channel", "units",
               "unit_price_cents", "unit_cost_cents", "outbound_cents")
RETURN_FIELDS = ("return_id", "line_id", "request_date", "received_date", "refund_date",
                 "units", "restock_units", "refund_cents", "processing_cents", "reason")
MEASURES = ("lines", "units", "gross", "cogs", "outbound", "returned", "reversal",
            "recovered_cost", "processing", "refunded", "pending_refund",
            "open_units", "restocked", "net", "pre_contribution", "contribution")


def write_csv(path: Path, fields: tuple | list, records: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)


def read_csv(path: Path, fields: tuple) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames or ()) != fields:
            raise ValueError(f"{path.name}: unexpected schema")
        rows = list(reader)
        if any(None in r or None in r.values() for r in rows):
            raise ValueError(f"{path.name}: malformed row")
        return rows


def parse_int(value, label, low=0):
    if isinstance(value, bool):
        raise ValueError(label)
    try:
        n = int(value)
    except (ValueError, TypeError):
        raise ValueError(label) from None
    if str(n) != str(value) or n < low:
        raise ValueError(label)
    return n


def parse_date(value, optional=False):
    if value == "" and optional:
        return None
    try:
        result = date.fromisoformat(value)
        if result.isoformat() != value:
            raise ValueError
        return result
    except (ValueError, TypeError):
        raise ValueError("invalid_date") from None


def normalize_sale(r):
    if not r["line_id"] or not r["order_id"]:
        raise ValueError("missing_sale_id")
    if r["category"] not in CATEGORIES or r["channel"] not in CHANNELS:
        raise ValueError("invalid_dimension")
    return {**r, "ship_date": parse_date(r["ship_date"]),
            "units": parse_int(r["units"], "bad_sale_units", 1),
            "unit_price_cents": parse_int(r["unit_price_cents"], "bad_price", 1),
            "unit_cost_cents": parse_int(r["unit_cost_cents"], "bad_cost"),
            "outbound_cents": parse_int(r["outbound_cents"], "bad_outbound")}


def normalize_return(row, sale):
    if not row["return_id"]:
        raise ValueError("missing_return_id")
    requested = parse_date(row["request_date"])
    received = parse_date(row["received_date"], True)
    refunded = parse_date(row["refund_date"], True)
    units = parse_int(row["units"], "bad_return_units", 1)
    restock = parse_int(row["restock_units"], "bad_restock")
    refund = parse_int(row["refund_cents"], "bad_refund")
    processing = parse_int(row["processing_cents"], "bad_processing")
    if requested < sale["ship_date"] or requested > sale["ship_date"] + timedelta(days=30):
        raise ValueError("request_outside_30_day_window")
    if received is not None and received < requested:
        raise ValueError("receipt_before_request")
    if refunded is not None and (received is None or refunded < received):
        raise ValueError("refund_before_receipt")
    if restock > units or (received is None and (restock or processing or refunded)):
        raise ValueError("invalid_restock_or_processing")
    if refund != units * sale["unit_price_cents"]:
        raise ValueError("refund_amount_mismatch")
    if row["reason"] not in REASONS:
        raise ValueError("invalid_reason")
    return {**row, "request_date": requested, "received_date": received,
            "refund_date": refunded, "units": units, "restock_units": restock,
            "refund_cents": refund, "processing_cents": processing}


def month_mature(month, cutoff):
    y, m = map(int, month.split("-"))
    return date(y, m, calendar.monthrange(y, m)[1]) + timedelta(days=MATURITY_DAYS) <= cutoff


def zero():
    return dict.fromkeys(MEASURES, 0)


def reconcile(sales_raw, returns_raw, cutoff=CUTOFF):
    """Return one reconciled record per accepted shipped line, plus QA.

    Conflicting sale IDs or invalid sales fail closed. Return rows whose request
    date is after cutoff are not observed. Known-line defects quarantine the
    whole line; identical retries are deduplicated; orphans remain separate.
    """
    quality = Counter()
    issues = []
    observed_sales = {}
    seen_sale_ids = {}
    for raw in sales_raw:
        sale = normalize_sale(raw)
        line = sale["line_id"]
        if line in seen_sale_ids:
            if sale != seen_sale_ids[line]:
                raise ValueError(f"conflicting sale line: {line}")
            quality["sale_retries"] += 1
            continue
        seen_sale_ids[line] = sale
        if sale["ship_date"] <= cutoff:
            observed_sales[line] = sale
        else:
            quality["future_sales"] += 1
    quality["observed_sale_lines"] = len(observed_sales)
    quality["raw_return_rows"] = len(returns_raw)
    quarantine = set()
    grouped = defaultdict(list)

    def issue(reason, raw, known=True):
        quality[reason] += 1
        line = raw.get("line_id", "")
        if known and line in observed_sales:
            quarantine.add(line)
        issues.append({"reason": reason, "return_id": raw.get("return_id", ""),
                       "line_id": line})

    for raw in returns_raw:
        try:
            requested = parse_date(raw["request_date"])
        except ValueError:
            issue("invalid_request_date", raw)
            continue
        if requested > cutoff:
            quality["future_return_rows"] += 1
            continue
        grouped[raw["return_id"]].append(raw)
    valid = defaultdict(list)
    for rid, group in sorted(grouped.items()):
        # Duplicate extraction rows must be identical across every source column.
        unique = {tuple(r[k] for k in RETURN_FIELDS) for r in group}
        if len(unique) != 1:
            quality["conflicting_return_ids"] += 1
            for line in sorted({r["line_id"] for r in group}):
                issue("conflicting_return_line", {"return_id": rid, "line_id": line})
            continue
        quality["return_retries"] += len(group) - 1
        raw = group[0]
        if raw["line_id"] not in observed_sales:
            issue("orphan_or_unshipped_return", raw, known=False)
            continue
        try:
            event = normalize_return(raw, observed_sales[raw["line_id"]])
        except ValueError as exc:
            issue(str(exc), raw)
            continue
        valid[raw["line_id"]].append(event)
    for line, events in valid.items():
        if sum(e["units"] for e in events) > observed_sales[line]["units"]:
            issue("return_units_exceed_shipment", {"return_id": "", "line_id": line})
    quality["quarantined_sale_lines"] = len(quarantine)
    quality["quarantined_shipment_value"] = sum(
        observed_sales[i]["units"] * observed_sales[i]["unit_price_cents"] for i in quarantine
    )
    summaries = []
    for line, sale in sorted(observed_sales.items()):
        if line in quarantine:
            continue
        rec = zero()
        rec.update(lines=1, units=sale["units"],
                   gross=sale["units"] * sale["unit_price_cents"],
                   cogs=sale["units"] * sale["unit_cost_cents"],
                   outbound=sale["outbound_cents"])
        reason_units = Counter()
        for event in valid[line]:
            if event["received_date"] is None or event["received_date"] > cutoff:
                rec["open_units"] += event["units"]
                continue
            rec["returned"] += event["units"]
            rec["reversal"] += event["refund_cents"]
            rec["recovered_cost"] += event["restock_units"] * sale["unit_cost_cents"]
            rec["restocked"] += event["restock_units"]
            rec["processing"] += event["processing_cents"]
            if event["refund_date"] is not None and event["refund_date"] <= cutoff:
                rec["refunded"] += event["refund_cents"]
            else:
                rec["pending_refund"] += event["refund_cents"]
            reason_units[event["reason"]] += event["units"]
        rec["net"] = rec["gross"] - rec["reversal"]
        rec["pre_contribution"] = rec["gross"] - rec["cogs"] - rec["outbound"]
        rec["contribution"] = (rec["pre_contribution"] - rec["reversal"]
                               + rec["recovered_cost"] - rec["processing"])
        assert rec["returned"] + rec["open_units"] <= rec["units"]
        assert rec["refunded"] + rec["pending_refund"] == rec["reversal"]
        assert sum(reason_units.values()) == rec["returned"]
        month = sale["ship_date"].strftime("%Y-%m")
        summaries.append({"line_id": line, "month": month, "category": sale["category"],
                          "channel": sale["channel"], "mature": month_mature(month, cutoff),
                          **rec, "reasons": dict(reason_units)})
    quality["accepted_sale_lines"] = len(summaries)
    quality["accepted_return_ids"] = sum(len(valid[r["line_id"]]) for r in summaries)
    if quality["observed_sale_lines"] != quality["accepted_sale_lines"] + len(quarantine):
        raise AssertionError("sale conservation")
    return summaries, dict(sorted(quality.items())), issues


def aggregate(rows, keys=("month", "category", "channel", "mature")):
    groups = {}
    for r in rows:
        key = tuple(r[k] for k in keys)
        group = groups.setdefault(key, {**dict(zip(keys, key)), **zero(),
                                        "reasons": dict.fromkeys(REASONS, 0)})
        for m in MEASURES:
            group[m] += r[m]
        for reason, n in r["reasons"].items():
            group["reasons"][reason] += n
    return [groups[k] for k in sorted(groups)]


def generate(seed=20270102):
    """Create reproducible simulated sales, long-tail returns and QA failures."""
    rng = random.Random(seed)
    sales, returns = [], []
    price = {"Dresses": (4500, 11500), "Footwear": (5000, 16000),
             "Outerwear": (8500, 19500), "Tops": (2200, 7000), "Accessories": (1200, 5500)}
    rate = {"Dresses": .23, "Footwear": .27, "Outerwear": .14, "Tops": .15, "Accessories": .07}
    for i in range(1, 2601):
        m = rng.choices(range(1, 12), [8, 8, 8, 9, 10, 11, 13, 12, 12, 9, 5])[0]
        ship = date(2026, m, rng.randint(1, 10 if m == 11 else calendar.monthrange(2026,m)[1]))
        category = rng.choices(CATEGORIES, [25, 20, 15, 27, 13])[0]
        channel = rng.choices(CHANNELS, [52, 33, 15])[0]
        quantity = rng.choices([1, 2, 3], [77, 20, 3])[0]
        lo, hi = price[category]
        unit_price = rng.randrange(lo // 100, hi // 100 + 1) * 100
        unit_price = unit_price * rng.choice([100, 100, 100, 90, 80, 70]) // 100
        unit_cost = unit_price * rng.randint(37, 61) // 100
        ship_cost = {"Web": 475, "Store": 80, "Marketplace": 550}[channel] + 45*(quantity-1)
        line = f"L{i:05}"
        sales.append(dict(line_id=line, order_id=f"O{i:05}",
                          ship_date=ship.isoformat(), category=category, channel=channel,
                          units=quantity, unit_price_cents=unit_price, unit_cost_cents=unit_cost,
                          outbound_cents=ship_cost))
        probability = rate[category] * {"Web": 1.18, "Store": .66, "Marketplace": 1.32}[channel]
        returned = sum(rng.random() < probability for _ in range(quantity))
        # Some shipments have multiple separately processed partial returns.
        for j in range(returned):
            requested = ship + timedelta(days=rng.randint(1, 30))
            reason = rng.choices(REASONS, [54, 18, 12, 10, 6])[0]
            if category == "Footwear":
                reason = rng.choices(REASONS, [70, 9, 10, 8, 3])[0]
            received = requested + timedelta(days=rng.randint(2, 16))
            refund_date = received + timedelta(days=rng.randint(1, 10))
            restock = int(rng.random() < (.48 if reason == "Quality issue" else .91))
            returns.append(dict(return_id=f"R{i:05}-{j+1}", line_id=line,
                                request_date=requested.isoformat(),
                                received_date=received.isoformat(),
                                refund_date=refund_date.isoformat(), units=1,
                                restock_units=restock, refund_cents=unit_price,
                                processing_cents=rng.randrange(350, 1151, 50), reason=reason))
    # Add exact duplicate export records; retain source rows for audit.
    observed = [r for r in returns if r["request_date"] <= CUTOFF.isoformat()]
    for row in rng.sample(observed, min(23, len(observed))):
        returns.append(dict(row))
    # Deliberate exceptions on known lines and a single orphan. The pipeline
    # excludes affected lines instead of silently publishing overstated margin.
    usable = [s for s in sales if s["ship_date"] < "2026-09-01"
              and all(r["line_id"] != s["line_id"] for r in returns)]
    for k, s in enumerate(rng.sample(usable, 5)):
        ship = date.fromisoformat(s["ship_date"])
        request = ship + timedelta(days=4)
        recv = request + timedelta(days=5)
        item = dict(return_id=f"QA-{k+1}", line_id=s["line_id"],
                    request_date=request.isoformat(), received_date=recv.isoformat(),
                    refund_date=(recv + timedelta(days=2)).isoformat(), units=1,
                    restock_units=1, refund_cents=s["unit_price_cents"],
                    processing_cents=500, reason="Other")
        if k == 0:
            returns += [item, {**item, "reason": "Quality issue"}]
        elif k == 1:
            n = s["units"] + 1
            returns.append({**item, "units": n, "refund_cents": n*s["unit_price_cents"]})
        elif k == 2:
            returns.append({**item, "refund_cents": s["unit_price_cents"] - 100})
        elif k == 3:
            returns.append({**item, "request_date": (ship - timedelta(days=1)).isoformat()})
        else:
            returns.append({**item, "restock_units": 2})
    returns.append({**returns[0], "return_id": "QA-ORPHAN", "line_id": "L99999",
                    "request_date": "2026-07-01", "received_date": "2026-07-06",
                    "refund_date": "2026-07-08"})
    rng.shuffle(returns)
    return sales, returns


def run(root=ROOT, cutoff=CUTOFF, generate_inputs=False):
    data, output = root / "data", root / "outputs"
    data.mkdir(exist_ok=True, parents=True)
    output.mkdir(exist_ok=True, parents=True)
    if generate_inputs:
        sales, returns = generate()
        write_csv(data/"shipments.csv", SALE_FIELDS, sales)
        write_csv(data/"returns.csv", RETURN_FIELDS, returns)
    sales = read_csv(data/"shipments.csv", SALE_FIELDS)
    returns = read_csv(data/"returns.csv", RETURN_FIELDS)
    rows, quality, issues = reconcile(sales, returns, cutoff)
    cube = aggregate(rows)
    totals = (aggregate([r for r in rows if r["mature"]], ()) or [{**zero(), "reasons":dict.fromkeys(REASONS,0)}])[0]
    by_category = aggregate([r for r in rows if r["mature"]], ("category",))
    by_channel = aggregate([r for r in rows if r["mature"]], ("channel",))
    by_month = aggregate([r for r in rows if r["mature"]], ("month",))
    report = {"cutoff": cutoff.isoformat(), "maturity_days": MATURITY_DAYS,
              "currency": "USD", "sample": "Synthetic fashion retail sample",
              "quality": quality, "categories": list(CATEGORIES), "channels": list(CHANNELS),
              "reasons": list(REASONS), "cube": cube}
    (output/"dashboard-data.json").write_text(json.dumps(report, separators=(",", ":"), ensure_ascii=False)+"\n", encoding="utf-8")
    (output/"validation.json").write_text(json.dumps({"quality":quality,"mature_totals":totals},
                                                      indent=2, ensure_ascii=False)+"\n", encoding="utf-8")
    write_csv(output/"quarantine.csv", ["reason","return_id","line_id"], issues)
    write_csv(output/"cohort-summary.csv", ["month","category","channel","mature",*MEASURES,*REASONS],
              [{**{k:v for k,v in x.items() if k != "reasons"}, **x["reasons"]} for x in cube])
    print(json.dumps({"quality":quality,"mature_totals":totals,"category":by_category,
                      "channel":by_channel,"month":by_month}, indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate-inputs", action="store_true", help="regenerate synthetic source CSVs")
    parser.add_argument("--cutoff", type=date.fromisoformat, default=CUTOFF)
    args = parser.parse_args()
    run(cutoff=args.cutoff, generate_inputs=args.generate_inputs)
