import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from discover import eligible,shortlist,sector_plan,fetch_candidates
DAY=dt.date(2026,12,8)
def item(i=1,title="Looking for shipping label software for batch printing",sector="logistics",term="shipping label",project="",date="2026-12-08"):
    return dict(id=str(i),title=title,url="https://news.ycombinator.com/item?id="+str(i),date=date,kind="Hacker News",sector=sector,term=term,project=project,comments=2,desc="")
class TestDiscovery(unittest.TestCase):
    def test_rotation(self):
        self.assertNotEqual(sector_plan(DAY),sector_plan(DAY+dt.timedelta(days=1)))
    def test_promo(self):
        self.assertFalse(eligible(item(title="Show HN: I built shipping label software"),DAY))
    def test_old(self):
        self.assertFalse(eligible(item(date="2026-11-01"),DAY))
    def test_generic(self):
        self.assertFalse(eligible(item(title="Need PDF invoice workflow automation",term="PDF invoice"),DAY))
    def test_relevance(self):
        self.assertFalse(eligible(item(title="Need better coffee"),DAY))
    def test_repeat_source(self):
        x=item();a,h,_,_=shortlist([x],DAY,[]);self.assertEqual(len(a),1)
        a,h,d,_=shortlist([x],DAY+dt.timedelta(days=1),h);self.assertEqual(len(a),0);self.assertEqual(d,1)
    def test_near_duplicate(self):
        a,h,_,_=shortlist([item()],DAY,[])
        a,h,d,_=shortlist([item(2,title="Need shipping label software for batch printing")],DAY+dt.timedelta(days=1),h);self.assertEqual(len(a),0);self.assertEqual(d,1)
    def test_same_day(self):
        a,h,_,_=shortlist([item()],DAY,[]);b,_,_,_=shortlist([],DAY,h);self.assertEqual(a,b)
    def test_empty(self):
        self.assertEqual(shortlist([],DAY,[])[0],[])
    def test_diversity(self):
        items=[item(i,title="Need shipping label "+t) for i,t in enumerate(["batch printing","printer integration","warehouse routing","supplier packing","thermal calibration"],1)]
        a,_,_,_=shortlist(items,DAY,[]);self.assertLessEqual(len(a),3)
    def test_source_failure(self):
        def bad(*args):raise OSError("offline")
        a,s=fetch_candidates(DAY,bad);self.assertEqual(a,[]);self.assertEqual(len(s),16);self.assertFalse(any(x["ok"] for x in s))
if __name__=="__main__":unittest.main()
