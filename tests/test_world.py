import datetime as dt
import json
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import world

class WorldTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.data=self.root/'site/data'
        self.data.mkdir(parents=True)
        self.archive=self.data/'world.json'
        self.old=dict(at='2026-12-25T09:43:56+00:00',rows=[{'title':'Old'}])
        self.archive.write_text(json.dumps(self.old))
        self.mockroot=patch.object(world,'ROOT',self.root)
        self.mockroot.start()
        self.addCleanup(self.mockroot.stop)

    def status(self):return json.loads((self.data/'world-status.json').read_text())
    def catalogs(self,url):
        if url.endswith('news-catalog.json'):
            return json.dumps({'feeds':[{'lang':'tr','name':'Test','url':'https://feeds.bbci.co.uk/test'}]}).encode()
        if url.endswith('commodities.json') or url.endswith('supply-vulnerability-commodities.json'):
            return b'{"commodities":[]}'
        raise RuntimeError('feed failed')

    def test_catalog_error_preserves_archive_and_record_attempt(self):
        with patch.object(world,'get',side_effect=RuntimeError('catalog failed')):
            world.main()
        self.assertEqual(json.loads(self.archive.read_text()),self.old)
        self.assertEqual(self.status()['state'],'failed')
        self.assertEqual(self.status()['last_success_at'],self.old['at'])
        self.assertIn('checked_at',self.status())

    def test_total_feed_error_preserves_old(self):
        with patch.object(world,'get',side_effect=self.catalogs):
            world.main()
        self.assertEqual(json.loads(self.archive.read_text()),self.old)
        self.assertEqual(self.status()['state'],'failed')
        self.assertTrue(all(x['state']=='failed' for x in self.status()['feeds'].values()))

    def test_partial_success_and_empty_distinct(self):
        mockrow={'source':'Test','title':'News','url':'https://example.com/new','time':1}
        def fetch(pair):
            return ([mockrow],{'state':'ok-with-items','count':1}) if pair[0]=='Test' else ([],{'state':'failed','count':0})
        with patch.object(world,'get',side_effect=self.catalogs),patch.object(world,'feed',side_effect=fetch):
            world.main()
        a=json.loads(self.archive.read_text());s=self.status()
        self.assertEqual(s['state'],'partial')
        self.assertEqual(s['last_success_at'],a['at'])
        self.assertEqual(a['rows'],[mockrow])
        self.assertEqual(s['feeds']['TRT Ekonomi']['state'],'failed')

    def test_successful_empty_feed_is_not_error(self):
        def fetch(url):
            if url.endswith('.json'):return self.catalogs(url)
            return b'<rss><channel></channel></rss>'
        with patch.object(world,'get',side_effect=fetch):
            world.main()
        a=json.loads(self.archive.read_text());s=self.status()
        self.assertEqual(s['state'],'success')
        self.assertEqual(a['rows'],[])
        self.assertTrue(all(x['state']=='ok-empty' for x in s['feeds'].values()))

    def test_ui_freshness_labels(self):
        html=(Path(__file__).resolve().parents[1]/'site/world.html').read_text()
        fn=next(l for l in html.splitlines() if l.startswith('function newsFreshness('))
        cases=fn+'''
const d={at:'2026-12-25T09:43:56+00:00'};
Date.now=()=>Date.parse('2026-12-26T10:00:00Z');
const a={last_success_at:d.at,checked_at:'2026-12-25T12:09:00Z',state:'failed'};
if (!newsFreshness(d,a).label.includes('Son güncelleme başarısız') || !newsFreshness(d,a).warn) throw Error('failed');
if (!newsFreshness(d,null).label.includes('doğrulanamadı')) throw Error('unknown');
if (!newsFreshness(d,{...a,last_success_at:'wrong'}).warn) throw Error('mismatch');
if (!newsFreshness(d,{...a,state:'success'}).label.includes('Eski arşiv')) throw Error('stale');
Date.now=()=>Date.parse('2026-12-25T14:00:00Z');
if (newsFreshness(d,{...a,state:'success'}).warn) throw Error('fresh');
if (!newsFreshness(d,{...a,state:'partial'}).warn) throw Error('partial');
'''
        subprocess.run(['node','-e',cases],check=True)

    def test_invalid_xml_is_failure(self):
        with patch.object(world,'get',return_value=b'<html></html>'):
            rows,s=world.feed(('Test','https://example.com'))
        self.assertEqual(rows,[])
        self.assertEqual(s['state'],'failed')

if __name__=='__main__':unittest.main()
