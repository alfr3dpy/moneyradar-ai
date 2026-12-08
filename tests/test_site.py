import pathlib, re, shutil, subprocess, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
SITE=ROOT/'site'

def scripts(name):
    html=(SITE/name).read_text(encoding='utf-8')
    return re.findall(r'<script(?:\s[^>]*)?>(.*?)</script>',html,re.S|re.I)

@unittest.skipUnless(shutil.which('node'), 'Node.js gerekli')
class TestSite(unittest.TestCase):
    def test_inline_script_syntax(self):
        for name in ('index.html','analyst.html','pipeline.html','discover.html','classic.html'):
            with self.subTest(page=name):
                source=scripts(name)
                self.assertTrue(source)
                for js in source:
                    with tempfile.TemporaryDirectory() as tmp:
                        p=pathlib.Path(tmp)/'check.js';p.write_text(js,encoding='utf-8')
                        subprocess.run(['node','--check',str(p)],check=True,capture_output=True,text=True)
    def test_pipeline_validation(self):
        js=scripts('pipeline.html')[0].split('function tell(msg)')[0]
        assertions="""
const assert=require('node:assert/strict');
const sample={id:'a',name:'A',topic:'PDF',stage:'offer',money:'USD',offer:90.125,received:0,cost:4,due:'2026-12-08',next:'demo'};
assert.equal(valid(sample).offer,90.13);
assert.equal(valid(sample).money,'USD');
assert.throws(()=>valid({...sample,received:-1}));
assert.throws(()=>valid({...sample,money:'GBP'}));
assert.throws(()=>valid({...sample,stage:'__proto__'}));
assert.throws(()=>valid({...sample,name:' '}));
assert.throws(()=>validateBackup({schema:'moneyradar-sales-v1',rows:[sample,sample]}));
assert.equal(validateBackup({schema:'moneyradar-sales-v1',rows:[sample]}).length,1);
"""
        subprocess.run(['node','-e',js+assertions],check=True,capture_output=True,text=True)

class TestNavigation(unittest.TestCase):
    def test_sales_and_analyst_links(self):
        for name,links in [('index.html',['analyst.html','pipeline.html','classic.html']),('discover.html',['index.html','analyst.html','pipeline.html','classic.html']),('classic.html',['index.html','analyst.html','pipeline.html']),('analyst.html',['index.html','pipeline.html']),('pipeline.html',['index.html','analyst.html'])]:
            html=(SITE/name).read_text(encoding='utf-8')
            for link in links:
                self.assertTrue((SITE/link).is_file())
                self.assertIn('href="'+link+'"',html)
    def test_home_is_live_demand_not_static_seeds(self):
        html=(SITE/'index.html').read_text(encoding='utf-8')
        self.assertIn('data/demand.json',html)
        self.assertNotIn('const seed=',html)
        self.assertIn('İlgilenmiyorum',html)
        self.assertEqual(html,(SITE/'discover.html').read_text(encoding='utf-8'))
if __name__=='__main__': unittest.main()
