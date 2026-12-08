import datetime as dt, tempfile, unittest, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from collect import collect,save,TOPICS
NOW=dt.datetime(2026,12,8,5,tzinfo=dt.timezone.utc)
def fake(url,p):
    if '/issues' in url: return {'items':[{'id':1,'title':'Feature','html_url':'https://github.com/a/b/issues/1','body':'Need export','comments':4,'created_at':'2026-12-07','repository_url':'https://api.github.com/repos/a/b'}]}
    if '/repositories' in url: return {'items':[{'id':2,'full_name':'a/b','html_url':'https://github.com/a/b','license':{'spdx_id':'MIT'},'stargazers_count':5,'pushed_at':'2026-12-07'}]}
    return {'hits':[{'objectID':'3','title':'Ask HN','points':6,'num_comments':8,'created_at':'2026-12-07'}]}
def bad(*args): raise OSError('offline')
class TestCollect(unittest.TestCase):
    def test_dedup(self):
        r=collect(fake,NOW); self.assertEqual(len(r['signals']),3);self.assertEqual(len(r['status']),len(TOPICS)*4);self.assertEqual(r['opportunities'],[])
    def test_partial(self):
        def f(url,p):
            if 'algolia' in url: return bad()
            return fake(url,p)
        r=collect(f,NOW);self.assertEqual(len(r['signals']),2);self.assertEqual(sum(s['ok'] for s in r['status']),12)
    def test_preserve_on_failure(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);self.assertTrue(save(collect(fake,NOW),p)); before=(p/'report.json').read_bytes();self.assertFalse(save(collect(bad,NOW),p));self.assertEqual(before,(p/'report.json').read_bytes());self.assertFalse(any(x['ok'] for x in json.loads((p/'status.json').read_text())['status']))
    def test_history(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);save(collect(fake,NOW),p);save(collect(fake,NOW+dt.timedelta(days=1)),p);r=json.loads((p/'report.json').read_text());self.assertEqual(len(r['archive_dates']),2);self.assertEqual(len(r['signals']),3)
    def test_empty(self):
        r=collect(lambda u,p:{'hits':[]} if 'algolia' in u else {'items':[]},NOW); self.assertEqual(len(r['signals']),0);self.assertTrue(all(s['ok'] for s in r['status']))
if __name__=='__main__': unittest.main()
