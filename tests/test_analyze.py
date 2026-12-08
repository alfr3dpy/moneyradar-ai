import unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from analyze import analyze
def record(id,title,kind="GitHub",repo="a/b",date="2026-12-08",query="PDF invoice",comments=0):
    return dict(id=id,title=title,kind=kind,repos=[repo],url="https://github.com/"+repo+"/issues/1",date=date,query=query,comments=comments,signals=9999,desc="Example")
def run(*items):
    return next(x for x in analyze(dict(date="2026-12-08",signals=items))["topics"] if x["id"]=="PDF invoice")
class TestAnalyze(unittest.TestCase):
    def test_noise(self):
        self.assertEqual(run(record("a","Sprint roadmap PDF request",comments=999))["score"],0)
    def test_unrelated(self):
        self.assertEqual(run(record("a","Need quantum geometry",comments=999))["evidence_count"],0)
    def test_repo_is_not_demand(self):
        r=run(record("a","PDF invoice tool","GitHub Deposu"));self.assertEqual(r["score"],0);self.assertEqual(len(r["repos"]),1)
    def test_project_dedup(self):
        r=run(record("a","Need PDF export"),record("b","PDF invoice request"));self.assertEqual(r["evidence_count"],1);self.assertEqual(r["score"],17)
    def test_distinct_projects(self):
        r=run(record("a","Need PDF export"),record("b","PDF invoice request",repo="c/d"));self.assertEqual(r["evidence_count"],2);self.assertEqual(r["score"],29);self.assertFalse(r["payment_verified"])
    def test_stale(self):
        self.assertEqual(run(record("a","Need PDF export",date="2026-11-01"))["evidence_count"],0)
    def test_two_sources(self):
        r=run(record("a","Need PDF export"),record("b","Looking for PDF invoice","Hacker News"));self.assertEqual(r["source_types"],2);self.assertEqual(r["score"],39)
    def test_cap(self):
        r=run(*[record(str(i),"Need PDF export",repo="a/"+str(i)) for i in range(15)]);self.assertLessEqual(r["score"],75)
    def test_show_hn_not_demand(self):
        r=run(record("a","Show HN: alternative to PDF invoice software","Hacker News"));self.assertEqual(r["score"],0);self.assertEqual(r["promotions_excluded"],1)
    def test_fix_not_demand(self):
        self.assertEqual(run(record("a","fix(pdf): missing invoice table borders"))["score"],0)
    def test_export_word_not_demand(self):
        self.assertEqual(run(record("a","PDF export tool"))["score"],0)
    def test_payment_language_not_verified(self):
        r=run(record("a","Would pay for PDF invoice export","Hacker News"));self.assertEqual(r["payment_language_count"],1);self.assertFalse(r["payment_verified"])
    def test_multi_topic(self):
        x=record("a","Need PDF invoice export",query="other");x["queries"]=["other","PDF invoice"];self.assertEqual(run(x)["evidence_count"],1)
if __name__=="__main__":unittest.main()
