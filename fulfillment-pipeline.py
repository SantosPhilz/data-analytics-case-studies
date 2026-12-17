"""Reproducible, dependency-free fulfillment analytics on synthetic data."""
import csv
import json
import random
import sqlite3
from pathlib import Path
from datetime import date, timedelta

HERE = Path(__file__).parent
REGIONS = ("North", "Central", "South")
QUERY = """
SELECT substr(order_date, 1, 7) AS month, region, COUNT(*) AS orders,
       SUM(delivered) AS delivered, SUM(on_time) AS on_time,
       SUM(units) AS units, SUM(revenue_cents) AS revenue_cents
FROM orders GROUP BY 1, 2 ORDER BY 1, 2
"""

def generate():
    rng = random.Random(5217)
    for i in range(1800):
        day = date(2025, 1, 1) + timedelta(days=rng.randrange(365))
        region = rng.choice(REGIONS)
        units = rng.randrange(1, 18)
        delivered = int(rng.random() >= .045)
        risk = .27 if region == "South" and day.month >= 8 else .095
        on_time = int(delivered and rng.random() >= risk)
        yield (i + 1, day.isoformat(), region, delivered, on_time,
               units, units * rng.randrange(185, 1400))

def aggregate(rows):
    with sqlite3.connect(":memory:") as db:
        db.execute("""CREATE TABLE orders(
          order_id INTEGER PRIMARY KEY,
          order_date TEXT NOT NULL CHECK(length(order_date)=10),
          region TEXT NOT NULL CHECK(region IN ('North','Central','South')),
          delivered INTEGER NOT NULL CHECK(delivered IN (0,1)),
          on_time INTEGER NOT NULL CHECK(on_time IN (0,1) AND on_time <= delivered),
          units INTEGER NOT NULL CHECK(units > 0),
          revenue_cents INTEGER NOT NULL CHECK(revenue_cents >= 0))""")
        db.executemany("INSERT INTO orders VALUES(?,?,?,?,?,?,?)", rows)
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(QUERY)]

def write(output):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    records = aggregate(generate())
    with (output / "monthly_kpis.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    page = (HERE / "dashboard.template.html").read_text(encoding="utf-8")
    (output / "dashboard.html").write_text(
        page.replace("__KPI_DATA__", json.dumps(records, separators=(",",":"))),
        encoding="utf-8"
    )
    return records

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="output")
    args = parser.parse_args()
    print(f"Wrote {len(write(args.out))} month-region rows")
