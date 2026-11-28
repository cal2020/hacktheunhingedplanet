import json,tempfile,unittest
from pathlib import Path
from engine import parse,merge,make,run,FEEDS
RSS=b'''<rss><channel><item><title>Medicare fraud risk</title><link>https://www.gao.gov/products/example</link><description>Risk assessment gaps</description><pubDate>2026-11-20</pubDate></item><item><title>Office opening</title><link>https://www.gao.gov/example2</link></item><item><title>Fraud risk</title><link>https://evil.example/x</link></item></channel></rss>'''
class EngineTest(unittest.TestCase):
 def test_filter(self):
  items,skipped=parse(RSS,'GAO','gao.gov'); self.assertEqual((len(items),skipped),(1,2)); self.assertEqual(items[0]['category'],'Health')
 def test_duplicates(self):
  items,_=parse(RSS,'GAO','gao.gov'); self.assertEqual(merge(items,items)[1:],(0,0))
 def test_revision(self):
  items,_=parse(RSS,'GAO','gao.gov'); changed={**items[0],'summary':'new'}; self.assertEqual(merge(items,[changed])[1:],(0,1))
 def test_untrusted_xml(self):
  with self.assertRaises(ValueError):parse(b'<!DOCTYPE rss [<!ENTITY a "bad">]><rss/>','GAO','gao.gov')
 def test_atom(self):
  x=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Risk warning</title><link href="https://www.ftc.gov/test"/><updated>2026-11-20</updated></entry></feed>'; self.assertEqual(len(parse(x,'FTC','ftc.gov')[0]),1)
 def test_failure_retention(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'x.json'; items,_=parse(RSS,'GAO','gao.gov');p.write_text(json.dumps({'items':items,'runs':[]}))
   def fail(*a):raise OSError('offline')
   result=run(p,fail);self.assertEqual(len(json.loads(p.read_text())['items']),1); self.assertTrue(all(x['status']=='error' for x in result['sources']))
 def test_partial(self):
  with tempfile.TemporaryDirectory() as d:
   def f(url,domain):
    if domain=='gao.gov':return RSS
    raise OSError('offline')
   p=Path(d)/'x.json';r=run(p,f);self.assertEqual(r['added'],1);self.assertEqual(run(p,f)['added'],0)
 def test_snapshot_preserved(self):
  x=make('risk','https://www.gao.gov/a','2026-01-01','GAO','gao.gov','checked','source-checked snapshot');y={**x,'origin':'feed','summary':'new'};self.assertEqual(merge([x],[y])[0][0]['summary'],'checked')
if __name__=='__main__':unittest.main()
