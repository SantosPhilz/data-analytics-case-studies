"""Run with python -m unittest -v test_ticket_competing_risks.py."""
import unittest
import xml.etree.ElementTree as ET
from dataclasses import replace
from datetime import timedelta

from ticket_competing_risks import (
    START, CUTOFF, GROUPS, Ticket, analysis, bootstrap, curve, generate,
    percentile, validate, csv_text,
)


def t(i, duration, outcome, group="Standard"):
    return Ticket(str(i), group, START, START+timedelta(days=duration), outcome)


class CompetingRiskTests(unittest.TestCase):
    def test_tied_events_and_censor_share_risk_set(self):
        rows=[t(1,1,"resolved"),t(2,1,"withdrawn"),t(3,1,"censored"),
              t(4,2,"resolved")]
        c=curve(rows,2)
        self.assertEqual(c[1]["at_risk"],4)
        self.assertAlmostEqual(c[1]["cif_resolved"],.25)
        self.assertAlmostEqual(c[1]["cif_withdrawn"],.25)
        self.assertAlmostEqual(c[1]["event_free"],.50)
        self.assertEqual(c[2]["at_risk"],1)
        self.assertAlmostEqual(c[2]["cif_resolved"],.75)
        self.assertAlmostEqual(c[2]["cif_withdrawn"],.25)
        self.assertAlmostEqual(c[2]["naive_1km"],1.)

    def test_competing_exit_not_censor(self):
        c=curve([t(1,1,"withdrawn"),t(2,2,"resolved")],2)[2]
        self.assertAlmostEqual(c["cif_resolved"],.5)
        self.assertAlmostEqual(c["naive_1km"],1.)

    def test_no_withdrawal_matches_km(self):
        c=curve([t(1,1,"resolved"),t(2,1,"censored"),t(3,2,"resolved")],3)
        for r in c:
            self.assertAlmostEqual(r["cif_resolved"],r["naive_1km"])

    def test_no_censor_matches_simple_fraction(self):
        rows=[t(1,1,"resolved"),t(2,2,"withdrawn"),t(3,3,"resolved")]
        r=curve(rows,2)[2]
        self.assertAlmostEqual(r["cif_resolved"],1/3)
        self.assertAlmostEqual(r["cif_withdrawn"],1/3)

    def test_day_zero_censor_removed_before_day_one(self):
        r=curve([t(1,0,"censored"),t(2,1,"resolved")],1)
        self.assertEqual(r[0]["at_risk"],2)
        self.assertEqual(r[1]["at_risk"],1)
        self.assertAlmostEqual(r[1]["cif_resolved"],1)

    def test_all_censored_and_support_exhaustion(self):
        c=curve([t(1,1,"censored"),t(2,1,"censored")],3)
        self.assertEqual(c[2]["at_risk"],0)
        self.assertEqual(c[3]["cif_resolved"],0)
        self.assertEqual(c[3]["event_free"],1)

    def test_probabilities_partition_mass(self):
        for g in GROUPS:
            c=curve([r for r in generate() if r.group==g])
            for r in c:
                self.assertAlmostEqual(r["event_free"]+r["cif_resolved"]+r["cif_withdrawn"],1)
                self.assertGreaterEqual(r["naive_1km"]+1e-12,r["cif_resolved"])

    def test_monotonic_and_risk_reconciliation(self):
        c=curve(generate())
        for a,b in zip(c,c[1:]):
            self.assertGreaterEqual(b["cif_resolved"]+1e-12,a["cif_resolved"])
            self.assertGreaterEqual(b["cif_withdrawn"]+1e-12,a["cif_withdrawn"])
            self.assertLessEqual(b["event_free"],a["event_free"]+1e-12)
            self.assertEqual(b["at_risk"],a["at_risk"]-a["resolved"]-a["withdrawn"]-a["censored"])

    def test_risk_set_independent_direct_count(self):
        rows=generate()
        for r in curve(rows):
            day=r["day"]
            self.assertEqual(r["at_risk"],sum(t.duration>=day for t in rows))
            for outcome in ("resolved","withdrawn","censored"):
                self.assertEqual(r[outcome],sum(t.duration==day and t.outcome==outcome for t in rows))

    def test_generation_is_deterministic_and_cutoff_safe(self):
        rows=generate()
        self.assertEqual(rows,generate())
        self.assertEqual(len(rows),1400)
        for g in GROUPS:
            self.assertEqual(sum(r.group==g for r in rows),700)
        validate(rows)
        self.assertTrue(all(r.last_observed<=CUTOFF for r in rows))

    def test_duplicate_and_invalid_group_rejected(self):
        rows=generate(n_per_group=2)
        with self.assertRaises(ValueError):
            validate(rows+[rows[0]])
        with self.assertRaises(ValueError):
            validate([replace(rows[0],group="unknown")])

    def test_impossible_dates_and_early_censor_rejected(self):
        with self.assertRaises(ValueError):
            validate([t(1,-1,"resolved")])
        with self.assertRaises(ValueError):
            validate([t(1,1,"censored")])
        with self.assertRaises(ValueError):
            curve([t(1,0,"resolved")])

    def test_seeded_bootstrap_and_interval(self):
        rows=[r for r in generate(n_per_group=20) if r.group=="Standard"]
        a,d=bootstrap(rows,days=(7,),replicates=25)
        b,_=bootstrap(rows,days=(7,),replicates=25)
        self.assertEqual(a,b)
        self.assertEqual(len(d[7]),25)
        self.assertTrue(0<=a[7][0]<=a[7][1]<=1)

    def test_percentile_interpolation(self):
        self.assertEqual(percentile([0,10],.25),2.5)

    def test_cli_writes_expected_artifacts(self):
        import contextlib
        import io
        import sys
        from unittest.mock import patch
        from ticket_competing_risks import main
        out=analysis()
        writes={}
        def capture(path,contents,encoding=None):
            writes[path.name]=contents
            return len(contents)
        with patch.object(sys,"argv",["ticket_competing_risks.py","--output-dir","sample_output"]), \
             patch("pathlib.Path.mkdir"), patch("pathlib.Path.write_text",capture), \
             contextlib.redirect_stdout(io.StringIO()) as log:
            main()
        self.assertEqual(writes["ticket-risk-summary.csv"],csv_text(out["summary"]))
        self.assertEqual(writes["ticket-risk-daily.csv"],csv_text(out["daily"]))
        self.assertEqual(writes["ticket-risk-curves.svg"],out["chart"])
        self.assertIn("day14_priority_minus_standard",log.getvalue())

    def test_reference_estimates_and_visual(self):
        out=analysis()
        a,b=[r for r in out["summary"] if r["horizon_days"]==14]
        self.assertAlmostEqual(a["resolution_cif"],.46645121073678614)
        self.assertAlmostEqual(b["resolution_cif"],.6683045730003299)
        self.assertAlmostEqual(out["comparison"]["day14_priority_minus_standard"], b["resolution_cif"]-a["resolution_cif"])
        self.assertEqual(len(out["daily"]),62)
        doc=ET.fromstring(out["chart"])
        self.assertEqual(doc.tag.split("}")[-1],"svg")
        self.assertEqual(len(doc.findall(".//{http://www.w3.org/2000/svg}path")),8)
        self.assertEqual(len(csv_text(out["summary"]).splitlines()),7)


if __name__=="__main__":
    unittest.main()
