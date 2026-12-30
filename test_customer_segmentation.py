import importlib.util
import unittest
from pathlib import Path
import numpy as np
import pandas as pd

spec=importlib.util.spec_from_file_location("customer_segmentation",Path(__file__).with_name("customer-segmentation.py"))
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def fixture():
    return pd.DataFrame([
        ("1","A","A1","2024-01-01","purchase",80.),
        ("2","A","A2","2024-12-01","purchase",100.),
        ("3","A","A2","2024-12-03","refund",25.),
        ("4","A","A2","2025-01-02","refund",75.),
        ("5","B","B1","2024-12-25","purchase",50.),
        ("6","B","B1","2024-12-26","refund",50.),
        ("7","B","B2","2025-01-01","purchase",30.),
        ("8","B","B2","2025-01-03","refund",10.),
        ("9","B","B3","2025-04-01","purchase",100.),
        ("10","C","C1","2025-01-04","purchase",95.)
    ],columns=["event_id","customer_id","order_id","date","event_type","amount"])

class TransactionTests(unittest.TestCase):
    def test_exact_replay_removed(self):
        x=fixture()
        self.assertEqual(len(m.clean_transactions(pd.concat([x,x]))),len(x))
    def test_conflicting_event_rejected(self):
        x=fixture()
        replay=x.iloc[[0]].copy();replay["amount"]=90
        with self.assertRaises(ValueError): m.clean_transactions(pd.concat([x,replay]))
    def test_negative_amount_rejected(self):
        x=fixture();x.loc[0,"amount"]=-1
        with self.assertRaises(ValueError): m.clean_transactions(x)
    def test_orphan_refund_rejected(self):
        x=fixture();x.loc[2,"order_id"]="missing"
        with self.assertRaises(ValueError):m.clean_transactions(x)
    def test_overrefund_rejected(self):
        x=fixture();x.loc[2,"amount"]=101
        with self.assertRaises(ValueError):m.clean_transactions(x)
    def test_wrong_customer_rejected(self):
        x=fixture();x.loc[2,"customer_id"]="C"
        with self.assertRaises(ValueError):m.clean_transactions(x)
    def test_refund_before_purchase_rejected(self):
        x=fixture();x.loc[2,"date"]="2024-11-30"
        with self.assertRaises(ValueError):m.clean_transactions(x)
    def test_time_bounds_and_refunds(self):
        f=m.rfm_features(fixture())
        self.assertEqual(list(f.index),["A","B"])
        self.assertEqual(f.loc["A","orders"],1)
        self.assertEqual(f.loc["A","net_spend"],75)
        self.assertEqual(f.loc["B","net_spend"],0)
        self.assertEqual(f.loc["B","orders"],1)
        self.assertEqual(f.loc["B","recency_days"],7)
    def test_future_events_cannot_change_snapshot(self):
        x=fixture()
        pd.testing.assert_frame_equal(m.rfm_features(x),m.rfm_features(x[x.date<"2025-01-01"]))
    def test_followup_includes_cutoff_excludes_end(self):
        f=m.future_behaviour(fixture(),["A","B"])
        self.assertEqual(f.loc["A","future_orders"],0)
        self.assertEqual(f.loc["B","future_orders"],1)
        self.assertEqual(f.loc["B","future_net"],20)

class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.x=m.make_transactions()
        cls.f,cls.summary,cls.diag,cls.k=m.analyse(cls.x)
    def test_population_reconciles(self):
        self.assertEqual(self.summary.customers.sum(),len(self.f))
        self.assertEqual(len(self.f),1091)
        self.assertAlmostEqual(self.summary.customer_share.sum(),1)
        self.assertAlmostEqual(self.summary.revenue_share.sum(),1)
    def test_k_selection_and_validity(self):
        self.assertEqual(self.k,2)
        candidates=self.diag.query("min_share >= 0.05 and stability >= 0.7")
        self.assertEqual(self.k,int(candidates.sort_values("silhouette").iloc[-1].k))
        self.assertTrue((self.summary.followup_low<=self.summary.followup_rate).all())
        self.assertTrue((self.summary.followup_high>=self.summary.followup_rate).all())
    def test_revenue_reconciles_and_no_event_id_leak(self):
        self.assertAlmostEqual(self.summary.net_total.sum(),self.f.net_spend.sum(),places=6)
        self.assertEqual(list(m.rfm_features(self.x).columns),m.FEATURES)
    def test_generator_is_repeatable(self):
        pd.testing.assert_frame_equal(self.x,m.make_transactions())
    def test_features_are_permutation_invariant(self):
        pd.testing.assert_frame_equal(m.rfm_features(self.x),m.rfm_features(self.x.sample(frac=1,random_state=10)))

if __name__=="__main__":
    unittest.main()
