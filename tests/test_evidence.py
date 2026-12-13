import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from evidence import score

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.day=dt.date(2026,12,13)
    def row(self,kind,**kw):
        return dict(url="https://example.org/a",date=str(self.day),kind=kind,excerpt="Example evidence",reviewed=True,**kw)
    def test_trend_is_not_demand(self):
        self.assertEqual(score([self.row("trend")],self.day)["score"],0)
    def test_duplicates(self):
        row=self.row("buyer_problem")
        self.assertEqual(score([row,row],self.day)["score"],10)
    def test_unreviewed(self):
        row=self.row("buyer_budget");row["reviewed"]=False
        self.assertEqual(score([row],self.day)["score"],0)
    def test_technical_requires_license(self):
        self.assertEqual(score([self.row("technical_test")],self.day)["score"],0)
        self.assertEqual(score([self.row("technical_test"),self.row("repo_license")],self.day)["score"],20)
    def test_budget_is_not_paid_pilot(self):
        self.assertFalse(score([self.row("buyer_budget")],self.day)["paid_pilot_reported"])
    def test_stale(self):
        row=self.row("buyer_problem");row["date"]="2025-01-01"
        self.assertEqual(score([row],self.day)["score"],0)

if __name__=="__main__": unittest.main()
