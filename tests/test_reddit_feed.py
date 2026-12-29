import datetime as dt
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import reddit_feed as r
from demand import related,select

DAY=dt.date(2026,12,30)
ENV={"REDDIT_APPROVED":"true","REDDIT_CLIENT_ID":"test-id","REDDIT_CLIENT_SECRET":"test-secret","REDDIT_USER_AGENT":"test-agent"}
def post(id="abc123",title="Looking for software to reconcile warehouse inventory",body="My warehouse team is paying for software that is too expensive.",date=DAY,**kwargs):
    data=dict(id=id,title=title,selftext=body,created_utc=dt.datetime.combine(date,dt.time(12),tzinfo=dt.timezone.utc).timestamp(),
              over_18=False,is_self=True,stickied=False,removed_by_category=None,subreddit="smallbusiness",num_comments=3)
    data.update(kwargs)
    return SimpleNamespace(**data)
def row(**kwargs):return r.normalize(post(**kwargs),"İşletme","looking for")

class FakeClient:
    def __init__(self,posts,fail=False):self.posts=posts;self.calls=[];self.fail=fail
    def subreddit(self,communities):self.communities=communities;return self
    def search(self,term,**kwargs):
        self.calls.append((self.communities,term,kwargs))
        if self.fail:raise PermissionError("secret must not be logged")
        return iter(self.posts)

class RedditTests(unittest.TestCase):
    def test_no_approval_never_calls_api(self):
        a,s=r.collect(DAY,{},lambda env:self.fail("Should not connect"))
        self.assertEqual(a,[]);self.assertEqual(s[0]["state"],"approval_required")
    def test_no_secret_never_calls_api(self):
        a,s=r.collect(DAY,{**ENV,"REDDIT_CLIENT_SECRET":""},lambda env:self.fail("Should not connect"))
        self.assertFalse(s[0]["ok"]);self.assertEqual(a,[])
    def test_rotation_and_limits(self):
        self.assertEqual(len(r.jobs(DAY)),12);self.assertNotEqual(r.jobs(DAY),r.jobs(DAY+dt.timedelta(days=1)))
        c=FakeClient([post()]);a,s=r.collect(DAY,ENV,lambda env:c)
        self.assertEqual(len(a),1);self.assertEqual(len(s),12);self.assertEqual(len(c.calls),12)
        self.assertTrue(all(q[2]==dict(sort="new",time_filter="week",limit=20) for q in c.calls))
    def test_filters(self):
        for p in [post(over_18=True),post(stickied=True),post(is_self=False),post(body="[removed]"),post(removed_by_category="moderator")]:
            self.assertIsNone(r.normalize(p,"a","b"))
        for x in [row(date=DAY-dt.timedelta(days=8)),row(title="I built an inventory tool")]:
            self.assertNotEqual(r.qualify_reddit(x,DAY),"eligible")
        self.assertEqual(r.qualify_reddit(row(),DAY),"eligible")
        self.assertNotEqual(r.qualify_reddit(row(title="Office inventory news",body="Annual report published"),DAY),"eligible")
    def test_failure_stops_and_does_not_leak_secret(self):
        c=FakeClient([],True);a,s=r.collect(DAY,ENV,lambda env:c)
        self.assertEqual(a,[]);self.assertEqual(len(c.calls),1)
        self.assertEqual(s[0]["state"],"error");self.assertNotIn("secret",json.dumps(s))
    def test_no_raw_bodies_or_urls_in_history(self):
        a,h,_,_=r.select_reddit([row()],DAY,[],[])
        self.assertEqual(len(a),1);self.assertTrue(a[0]["payment_language"]);self.assertFalse(a[0]["payment_verified"])
        self.assertNotIn("desc",a[0]);self.assertNotIn("warehouse",json.dumps(h));self.assertNotIn("reddit.com",json.dumps(h))
        self.assertTrue(related(row(),h[0]))
    def test_duplicate_next_day_and_same_day(self):
        a,h,_,_=r.select_reddit([row()],DAY,[],[])
        a2,_,_,_=r.select_reddit([row()],DAY,h,[]);self.assertEqual(a2,a)
        a3,_,d,_=r.select_reddit([row(id="def456",title="Need software to reconcile warehouse inventory")],DAY+dt.timedelta(days=1),h,[])
        self.assertEqual(a3,[]);self.assertEqual(d,1)
    def test_cross_source_memory(self):
        a,h,_,_=r.select_reddit([row()],DAY,[],[])
        hn={**row(),"kind":"Hacker News","title":"Looking for software to reconcile warehouse inventory","url":"https://news.ycombinator.com/item?id=1"}
        a,_,d,_=select([hn],DAY+dt.timedelta(days=1),[],h)
        self.assertEqual(a,[]);self.assertEqual(d,1)
    def test_no_results_does_not_republish(self):
        _,h,_,_=r.select_reddit([row()],DAY,[],[])
        a,_,_,_=r.select_reddit([],DAY,h,[]);self.assertEqual(a,[])
    def test_site_does_not_anonymously_fetch_reddit(self):
        root=Path(__file__).resolve().parents[1]
        html=(root/"site/index.html").read_text()
        self.assertIn("data/reddit-report.json",html);self.assertIn("approval_required",html)
        self.assertNotIn("reddit.com/r/",html);self.assertEqual(html,(root/"site/discover.html").read_text())
        self.assertIn("site/data/reddit-report.json",(root/".gitignore").read_text())

if __name__=="__main__":unittest.main()
