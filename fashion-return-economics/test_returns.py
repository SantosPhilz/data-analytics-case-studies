import csv
import json
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from returns_pipeline import (ROOT, CUTOFF, SALE_FIELDS, RETURN_FIELDS, MEASURES,
    reconcile, aggregate, generate, read_csv, month_mature, run)

SHIP = dict(line_id="L1", order_id="O1", ship_date="2026-03-01",
            category="Footwear", channel="Web", units=3, unit_price_cents=8500,
            unit_cost_cents=4000, outbound_cents=500)
RET = dict(return_id="R1", line_id="L1", request_date="2026-03-05",
           received_date="2026-03-08", refund_date="2026-03-10",
           units=1, restock_units=1, refund_cents=8500, processing_cents=500,
           reason="Fit / sizing")

class ReconciliationTests(unittest.TestCase):
    def one(self, events, cutoff=CUTOFF):
        rows, qa, issues = reconcile([SHIP], events, cutoff)
        return rows[0], qa, issues

    def test_no_return(self):
        r, _, _ = self.one([])
        self.assertEqual((r["gross"],r["net"],r["contribution"]), (25500,25500,13000))

    def test_received_return_reverses_revenue_and_recovers_inventory_cost(self):
        r, _, _ = self.one([RET])
        self.assertEqual((r["net"],r["recovered_cost"],r["contribution"]), (17000,4000,8000))
        self.assertEqual(r["refunded"],8500)

    def test_damaged_return_does_not_recover_cost(self):
        r, _, _ = self.one([{**RET,"restock_units":0}])
        self.assertEqual(r["contribution"],4000)

    def test_open_request_not_recognized_yet(self):
        r, _, _ = self.one([RET],date(2026,3,6))
        self.assertEqual((r["returned"],r["open_units"],r["net"],r["refunded"]),(0,1,25500,0))

    def test_received_before_cash_settlement(self):
        r, _, _ = self.one([RET],date(2026,3,9))
        self.assertEqual((r["reversal"],r["refunded"],r["pending_refund"]),(8500,0,8500))

    def test_future_request_ignored(self):
        r, q, _ = self.one([RET],date(2026,3,3))
        self.assertEqual(r["returned"],0)
        self.assertEqual(q["future_return_rows"],1)

    def test_duplicate_retry_once(self):
        r, q, _ = self.one([RET,RET.copy()])
        self.assertEqual(r["returned"],1)
        self.assertEqual(q["return_retries"],1)

    def test_multiple_partial_returns(self):
        r, _, _ = self.one([RET,{**RET,"return_id":"R2","restock_units":0}])
        self.assertEqual((r["returned"],r["restocked"],r["net"]),(2,1,8500))

    def check_quarantine(self, events, reason):
        rows, q, issues = reconcile([SHIP],events)
        self.assertEqual(rows,[])
        self.assertEqual(q["quarantined_sale_lines"],1)
        self.assertIn(reason,[i["reason"] for i in issues])

    def test_conflicting_return(self):
        self.check_quarantine([RET,{**RET,"reason":"Other"}],"conflicting_return_line")

    def test_over_return(self):
        self.check_quarantine([{**RET,"units":4,"refund_cents":34000}],"return_units_exceed_shipment")

    def test_invalid_refund_amount(self):
        self.check_quarantine([{**RET,"refund_cents":8501}],"refund_amount_mismatch")

    def test_invalid_date_order(self):
        self.check_quarantine([{**RET,"refund_date":"2026-03-06"}],"refund_before_receipt")

    def test_policy_window(self):
        self.check_quarantine([{**RET,"request_date":"2026-04-01","received_date":"2026-04-02","refund_date":"2026-04-03"}],"request_outside_30_day_window")

    def test_invalid_restock(self):
        self.check_quarantine([{**RET,"restock_units":2}],"invalid_restock_or_processing")

    def test_orphan_does_not_quarantine_other_sale(self):
        r,q,_=self.one([{**RET,"line_id":"missing"}])
        self.assertEqual(r["net"],25500)
        self.assertEqual(q["orphan_or_unshipped_return"],1)

    def test_maturity_month_end_threshold(self):
        self.assertFalse(month_mature("2026-10",CUTOFF))
        self.assertTrue(month_mature("2026-09",CUTOFF))
        self.assertFalse(month_mature("2026-09",date(2026,11,13)))
        self.assertTrue(month_mature("2026-09",date(2026,11,14)))

    def test_sale_duplicate_and_conflict(self):
        rows,q,_=reconcile([SHIP,SHIP.copy()],[])
        self.assertEqual(len(rows),1)
        self.assertEqual(q["sale_retries"],1)
        with self.assertRaisesRegex(ValueError,"conflicting sale"):
            reconcile([SHIP,{**SHIP,"units":1}],[])

    def test_different_input_order(self):
        events=[RET,{**RET,"return_id":"R2"}]
        self.assertEqual(reconcile([SHIP],events),reconcile([SHIP],events[::-1]))

    def test_bad_integer(self):
        with self.assertRaises(ValueError):
            reconcile([{**SHIP,"units":"1.0"}],[])

    def test_schema_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"bad.csv"; p.write_text("a,b\n1,2\n")
            with self.assertRaises(ValueError):
                read_csv(p,SALE_FIELDS)

    def test_reproducibility(self):
        self.assertEqual(generate(),generate())
        self.assertNotEqual(generate(11),generate(12))

    def test_published_cube_independent_sql_reconciliation(self):
        sales=read_csv(ROOT/"data/shipments.csv",SALE_FIELDS)
        returns=read_csv(ROOT/"data/returns.csv",RETURN_FIELDS)
        with sqlite3.connect(":memory:") as db:
            db.row_factory=sqlite3.Row
            ints=set(("units","unit_price_cents","unit_cost_cents","outbound_cents",
                      "restock_units","refund_cents","processing_cents"))
            for table, fields, records in (("shipments",SALE_FIELDS,sales),("returns",RETURN_FIELDS,returns)):
                db.execute("CREATE TABLE "+table+"("+",".join(k+(" INTEGER" if k in ints else " TEXT") for k in fields)+")")
                db.executemany("INSERT INTO "+table+" VALUES ("+",".join("?" for _ in fields)+")",
                               [tuple(int(r[k]) if k in ints else r[k] for k in fields) for r in records])
            sql=(ROOT/"reconciliation.sql").read_text()
            for cutoff in (date(2026,6,30), CUTOFF):
                with self.subTest(cutoff=cutoff):
                    py=aggregate(reconcile(sales,returns,cutoff)[0])
                    independently=[dict(r) for r in db.execute(sql,{"cutoff":cutoff.isoformat()})]
                    self.assertEqual(independently,[{k:v for k,v in r.items() if k!="reasons"} for r in py])
        fixture=json.loads((ROOT/"outputs/dashboard-data.json").read_text())
        rows,q,_=reconcile(sales,returns,CUTOFF)
        self.assertEqual(fixture["cube"],aggregate(rows))
        self.assertEqual(fixture["quality"],q)

    def test_no_observed_shipments(self):
        rows,q,_=reconcile([SHIP],[RET],date(2025,12,31))
        self.assertEqual(rows,[])
        self.assertEqual(q["future_sales"],1)

    def test_published_totals_conserve_money_and_units(self):
        data=json.loads((ROOT/"outputs/dashboard-data.json").read_text())
        for r in data["cube"]:
            self.assertEqual(r["net"],r["gross"]-r["reversal"])
            self.assertEqual(r["refunded"]+r["pending_refund"],r["reversal"])
            self.assertEqual(r["contribution"],r["pre_contribution"]-r["reversal"]+r["recovered_cost"]-r["processing"])
            self.assertEqual(sum(r["reasons"].values()),r["returned"])
            self.assertLessEqual(r["returned"]+r["open_units"],r["units"])

if __name__=="__main__":
    unittest.main(verbosity=2)
