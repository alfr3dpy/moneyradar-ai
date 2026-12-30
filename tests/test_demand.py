import datetime as dt, sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from demand import qualify,select,get_candidates,make_jobs,exact_term
DAY=dt.date(2026,12,8)
def row(i=1,title="Ask HN: Looking for software to reconcile warehouse inventory",body="Our warehouse team spends hours on inventory",kind="Hacker News",term="looking for software",project="",date="2026-12-08"):
    return dict(id=str(i),title=title,desc=body,kind=kind,term=term,project=project,date=date,sector="Serbest keşif",url="https://news.ycombinator.com/item?id="+str(i),comments=2)
class DemandTests(unittest.TestCase):
    def test_two_real_false_positives(self):
        a=row(title="Renewal cannot resurrect an expired lease: deterministic witness with a competing acquisition",kind="GitHub",term="lease renewal")
        b=row(title="US1.4.3: As an LPG Retailer, I want to log out securely from my retailer order-management workspace",kind="GitHub",term="supplier orders")
        self.assertNotEqual(qualify(a,DAY),"eligible");self.assertNotEqual(qualify(b,DAY),"eligible")
    def test_exact_term(self):
        self.assertFalse(exact_term("Orders on a website","supplier orders"))
        self.assertTrue(exact_term("Need supplier orders in batches","supplier orders"))
    def test_no_buyer_signal_in_bug(self):
        self.assertNotEqual(qualify(row(title="Missing supplier orders button",kind="GitHub",term="supplier orders",body="UI ticket"),DAY),"eligible")
    def test_real_buyer_language(self):
        self.assertEqual(qualify(row(),DAY),"eligible")
        x=row(title="Would pay for supplier orders software",kind="GitHub",term="supplier orders",body="My store needs a tool")
        self.assertEqual(qualify(x,DAY),"eligible")
        self.assertFalse(select([x],DAY,[])[0][0]["payment_verified"])
    def test_platform_feature_requests_not_business_opportunities(self):
        # Public HN post 51107971 (Dec 29); title/body paraphrase as a regression.
        mfa=row(51107971,title="Hacker News needs to urgently implement multifactor authentication",
            body="Other corporations mandate MFA for their employees. HN should implement it.",term="would pay",date="2026-12-29")
        day=dt.date(2026,12,30)
        self.assertEqual(qualify(mfa,day),"platform_feature")
        self.assertEqual(select([mfa],day,[])[0],[])
        # An invalid earlier publication must not survive a re-run that day.
        previous=dict(published=str(day),url=mfa["url"],title=mfa["title"],candidate=mfa)
        self.assertEqual(select([],day,[previous])[:2],([],[]))
        dark=row(title="Ask HN: Hacker News needs to add dark mode",
            body="Our company team uses it every day.")
        self.assertEqual(qualify(dark,DAY),"platform_feature")

    def test_platform_filter_preserves_buyer_and_pain(self):
        detailing=row(title="Ask HN: Looking for software to track per-job profit",
            body="I run a detailing shop and would pay for a tool to track labor and material costs.")
        restaurant=row(2,title="Ask HN: How do you reconcile supplier orders manually?",
            body="Our restaurant spends hours each week reconciling spreadsheets.")
        external=row(3,title="Ask HN: Looking for a tool to track Hacker News mentions",
            body="Our agency would pay for a separate tool to track customer mentions.")
        for x in (detailing,restaurant,external):
            self.assertEqual(qualify(x,DAY),"eligible")
        selected=select([detailing,restaurant,external],DAY,[])[0]
        found={x["title"]:x for x in selected}
        self.assertTrue(found[detailing["title"]]["payment_language"])
        self.assertFalse(found[restaurant["title"]]["payment_language"])
        self.assertFalse(found[detailing["title"]]["payment_verified"])
    def test_promo_stale_legacy(self):
        for x in [row(title="Show HN: I built inventory software"),row(date="2026-10-01"),row(title="Looking for PDF invoice software")]:
            self.assertNotEqual(qualify(x,DAY),"eligible")
    def test_90_day_memory(self):
        x=row(date="2026-12-08");a,h,_,_=select([x],DAY,[]);self.assertEqual(len(a),1)
        new=row(2,title="Need software to reconcile warehouse inventory",date="2026-12-28")
        a,_,d,_=select([new],DAY+dt.timedelta(days=20),h);self.assertEqual(a,[]);self.assertEqual(d,1)
    def test_same_day_preserved(self):
        a,h,_,_=select([row()],DAY,[]);b,_,_,_=select([],DAY,h);self.assertEqual(a,b)
    def test_legacy_block(self):
        x=row();a,_,d,_=select([x],DAY,[],[dict(published=str(DAY),url=x["url"],title=x["title"])]);self.assertEqual(a,[]);self.assertEqual(d,1)
    def test_invalid_old_same_day_not_republished(self):
        x=row(title="Show HN: inventory software")
        a,h,_,_=select([],DAY,[dict(published=str(DAY),url=x["url"],title=x["title"],candidate=x)]);self.assertEqual(a,[]);self.assertEqual(h,[])
    def test_bounded_and_failure(self):
        def bad(*args):raise OSError("offline")
        a,s=get_candidates(DAY,bad);self.assertEqual(a,[]);self.assertEqual(len(s),104);self.assertFalse(any(x["ok"] for x in s))
    def test_empty_success(self):
        a,s=get_candidates(DAY,lambda u,p:{"hits":[]} if "algolia" in u else {"items":[]});self.assertEqual(a,[]);self.assertTrue(all(x["ok"] for x in s))
    def test_raw_hits_are_not_unique_posts(self):
        def repeated(url,params):
            if "algolia" in url:
                return {"hits":[{"objectID":"101","title":"Ask HN: Looking for software to reconcile warehouse inventory","story_text":"Our warehouse works manually","created_at":"2026-12-08"}]}
            return {"items":[{"id":101,"html_url":"https://github.com/a/b/issues/1","title":"Bug","created_at":"2026-12-08"}]}
        stats={}
        _,statuses=get_candidates(DAY,repeated,stats=stats)
        self.assertEqual(sum(x["scanned"] for x in statuses),104)
        # Same numerical ID in different sources denotes different posts.
        self.assertEqual(stats["unique_scanned"],2)
    def test_rotation(self):
        self.assertNotEqual(make_jobs(DAY)[-4:],make_jobs(DAY+dt.timedelta(days=1))[-4:])
if __name__=="__main__":unittest.main()
