import unittest
from dataclasses import replace
from subscription_bridge import (
    Event, ingest, balances, independent_snapshot, summarize, next_month, synthetic_events
)


def ev(identifier, account, subscription, effective, mrr, known=None, revision=1, annual=False):
    return Event(identifier, account, subscription, effective, known or effective,
                 revision, mrr * (12 if annual else 1), 12 if annual else 1)


class RevenueBridgeTests(unittest.TestCase):
    def compute(self, events, start="2025-01-01", cutoff="2025-02-02"):
        db, qa = ingest(events)
        try:
            rows = balances(db, start, cutoff)
            self.assertEqual(rows, independent_snapshot(events, start, cutoff))
            return rows, summarize(rows), qa
        finally:
            db.close()

    def test_exact_retry_is_idempotent(self):
        e = ev("1","a","s","2024-12-01",1900)
        _, summary, qa = self.compute([e,e])
        self.assertEqual((qa["exact_retries"], summary["closing_cents"]), (1,1900))

    def test_conflicting_event_id_rejected(self):
        e = ev("1","a","s","2024-12-01",1900)
        with self.assertRaisesRegex(ValueError, "Conflicting event_id"):
            ingest([e,replace(e,amount_cents=2000)])

    def test_conflicting_business_revision_rejected(self):
        e = ev("1","a","s","2024-12-01",1900)
        with self.assertRaisesRegex(ValueError, "Conflicting business revision"):
            ingest([e,replace(e,event_id="2")])

    def test_subscription_owner_change_rejected(self):
        with self.assertRaisesRegex(ValueError, "owner changed"):
            ingest([ev("1","a","s","2024-12-01",1000),ev("2","b","s","2025-01-15",1000)])

    def test_annual_normalization(self):
        _, s, _ = self.compute([ev("1","a","s","2024-12-01",1900,annual=True)])
        self.assertEqual(s["opening_cents"],1900)

    def test_fractional_monthly_cents_rejected(self):
        with self.assertRaisesRegex(ValueError, "integer cents"):
            ingest([Event("1","a","s","2025-01-01","2025-01-01",1,1000,12)])

    def test_negative_amount_rejected(self):
        with self.assertRaises(ValueError):
            ingest([ev("1","a","s","2024-12-01",-1)])

    def test_untyped_integer_rejected(self):
        with self.assertRaises(ValueError):
            ingest([replace(ev("1","a","s","2024-12-01",10),amount_cents=10.0)])

    def test_invalid_calendar_date_rejected(self):
        with self.assertRaises(ValueError):
            ingest([ev("1","a","s","2025-02-30",1000)])

    def test_complete_month_only(self):
        db, _ = ingest([ev("1","a","s","2024-12-01",1000)])
        try:
            with self.assertRaises(ValueError):
                balances(db,"2025-01-01","2025-01-30")
            with self.assertRaises(ValueError):
                balances(db,"2025-01-15","2025-02-02")
        finally:
            db.close()

    def test_year_boundary(self):
        self.assertEqual(next_month("2025-12-01"),"2026-01-01")

    def test_revision_and_ingestion_cutoff(self):
        e = [
            ev("1","a","s","2024-12-01",1000),
            ev("2","a","s","2025-01-20",1800),
            ev("3","a","s","2025-01-20",1200,known="2025-02-14",revision=2)
        ]
        _, booked, _ = self.compute(e)
        _, restated, _ = self.compute(e,cutoff="2025-02-28")
        self.assertEqual(booked["expansion_cents"],800)
        self.assertEqual(restated["expansion_cents"],200)

    def test_effective_date_separate_from_known_date(self):
        _, s, _ = self.compute([
            ev("1","a","s","2024-12-01",1500),
            ev("2","a","s","2025-02-01",0,known="2025-01-20")
        ])
        self.assertEqual((s["opening_cents"],s["closing_cents"]),(1500,1500))

    def test_month_start_event_is_closing_not_opening(self):
        _, s, _ = self.compute([ev("1","a","s","2025-01-01",1000)])
        self.assertEqual((s["opening_cents"],s["new_cents"]),(0,1000))
        self.assertIsNone(s["nrr_pct"])
        self.assertIsNone(s["grr_pct"])

    def test_multiple_subscriptions_net_at_customer_grain(self):
        rows, s, _ = self.compute([
            ev("1","a","core","2024-12-01",2000),
            ev("2","a","addon","2024-12-01",1000),
            ev("3","a","core","2025-01-02",3000),
            ev("4","a","addon","2025-01-02",0)
        ])
        self.assertEqual((len(rows),rows[0]["movement"]),(1,"unchanged"))
        self.assertEqual(s["churn_cents"],0)

    def test_partial_cancellation_is_contraction(self):
        _, s, _ = self.compute([
            ev("1","a","s1","2024-12-01",1000),ev("2","a","s2","2024-12-01",1000),
            ev("3","a","s2","2025-01-11",0)
        ])
        self.assertEqual((s["contraction_cents"],s["churn_cents"]),(-1000,0))

    def test_reactivation_not_new(self):
        _, s, _ = self.compute([
            ev("1","a","s","2024-10-01",1000),ev("2","a","s","2024-12-01",0),
            ev("3","a","s","2025-01-15",1000)
        ])
        self.assertEqual((s["new_cents"],s["reactivation_cents"]),(0,1000))

    def test_zero_endpoint_transient_not_counted(self):
        rows,s,_ = self.compute([
            ev("1","a","s","2025-01-02",1000),ev("2","a","s","2025-01-04",0)
        ])
        self.assertEqual(rows,[])
        self.assertEqual(s["closing_accounts"],0)

    def test_nrr_and_grr_exclude_new_and_reactivated_accounts(self):
        e = [
            ev("1","a","a1","2024-12-01",1000),ev("2","a","a1","2025-01-02",1500),
            ev("3","b","b1","2024-12-01",1000),ev("4","b","b1","2025-01-02",0),
            ev("5","c","c1","2025-01-01",5000),
            ev("6","d","d1","2024-10-01",1000),ev("7","d","d1","2024-12-01",0),
            ev("8","d","d1","2025-01-12",2000)
        ]
        _, s, _ = self.compute(e)
        self.assertEqual((s["opening_cents"],s["closing_cents"]),(2000,8500))
        self.assertEqual((s["nrr_pct"],s["grr_pct"]),(75.0,50.0))

    def test_movement_account_counts_reconcile(self):
        e = synthetic_events()
        _, s, _ = self.compute(e, cutoff="2025-07-31")
        self.assertEqual(s["opening_accounts"]+s["new_accounts"]+s["reactivation_accounts"]-
                         s["churn_accounts"],s["closing_accounts"])

    def test_full_fixture_and_reconciliation(self):
        events = synthetic_events()
        db,qa = ingest(events)
        try:
            prev = None
            self.assertEqual(qa, {"raw_rows":2439,"canonical_event_ids":2402,"exact_retries":37,
                                  "accounts":968,"subscriptions":1295})
            for i in range(1,7):
                month=f"2025-{i:02d}-01"
                for cutoff in (next_month(month),"2025-07-31"):
                    rows=balances(db,month,cutoff)
                    self.assertEqual(rows,independent_snapshot(events,month,cutoff))
                s=summarize(balances(db,month,"2025-07-31"))
                if prev is not None:
                    self.assertEqual(prev,s["opening_cents"])
                prev=s["closing_cents"]
            self.assertEqual(prev,7088100)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
