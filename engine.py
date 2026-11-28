"""Deterministic source discovery. Run from the repository root. No API key."""
import argparse, datetime as dt, hashlib, html, json, os, re, tempfile
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent
DEST=ROOT/'data'/'discoveries.json'
FEEDS=[('GAO reports','https://www.gao.gov/rss/reports.xml','gao.gov'),('FTC consumer protection','https://www.ftc.gov/feeds/press-release-consumer-protection.xml','ftc.gov'),('FTC competition','https://www.ftc.gov/feeds/press-release-competition.xml','ftc.gov')]
CAP=500
RULES={'Health':r'\b(medicare|medicaid|health|hospital|medical|patient|fda)\b','Environment':r'\b(climate|water|pollution|waste|energy|environment|agriculture)\b','Technology':r'\b(cyber\w*|software|technology|artificial intelligence|data|digital|accessibility)\b','Economy':r'\b(competition|consumer|price|cost|market|financial|payment|housing)\b'}
SIGNAL=r'\b(risk\w*|fraud|fail\w*|shortage\w*|gap\w*|improv\w*|underutiliz\w*|enforc\w*|violat\w*|lawsuit\w*|settle\w*|challenge\w*|recommend\w*|protect\w*|need\w*|should|inconsisten\w*|decept\w*|anticompetitive|waste|alleg\w*)\b'
def now(): return dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
def clean(s): return re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',s or ''))).strip()
def canonical(url, domain):
    p=urlsplit(url.strip()); host=p.hostname or ''
    if p.scheme!='https' or p.username or p.password or p.port not in (None,443) or not (host==domain or host.endswith('.'+domain)): raise ValueError('Untrusted source URL')
    return urlunsplit(('https',host,p.path.rstrip('/') or '/',p.query,''))
def make(title,url,date,source,domain,summary='',mode='feed'):
    url=canonical(url,domain); title=clean(title)[:300]; summary=clean(summary)[:1200]
    if not title: raise ValueError('Missing title')
    category=next((k for k,v in RULES.items() if re.search(v,title,re.I)), 'Governance')
    return {'id':'AUTO-'+hashlib.sha256(url.encode()).hexdigest()[:16], 'title':title,'url':url,'published':clean(date)[:100] or 'Unknown','source':source,'category':category,'summary':summary,'origin':mode,'discovered_at':now(),'signal':bool(re.search(SIGNAL,title+' '+summary,re.I))}
def parse(raw,source,domain):
    if len(raw)>5_000_000 or re.search(br'<!\s*(DOCTYPE|ENTITY)',raw,re.I): raise ValueError('Unsafe or oversized XML')
    root=ET.fromstring(raw); out=[]; skipped=0
    def local(t):return t.rsplit('}',1)[-1]
    if local(root.tag) not in ('rss','feed','RDF'):raise ValueError('Not RSS/Atom')
    for node in root.iter():
        if local(node.tag) not in ('item','entry'):continue
        fields={local(c.tag):''.join(c.itertext()) for c in node}
        link=next((c.get('href') or c.text or '' for c in node if local(c.tag)=='link' and c.get('rel','alternate')=='alternate'),'')
        try:
            item=make(fields.get('title',''),link,fields.get('pubDate') or fields.get('published') or fields.get('updated') or '',source,domain,fields.get('description') or fields.get('summary') or '')
            if item['signal']:out.append(item)
            else:skipped+=1
        except (ValueError,TypeError):skipped+=1
    return out,skipped

def fetch(url,domain):
    canonical(url,domain)
    # Refuse redirects to avoid following arbitrary destinations.
    from urllib.request import build_opener, HTTPRedirectHandler
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*a,**kw): return None
    with build_opener(NoRedirect()).open(Request(url,headers={'User-Agent':'HTUP source monitor/0.3 (public RSS reader)','Accept':'application/rss+xml, application/atom+xml, application/xml, text/xml'}),timeout=15) as r:
        return r.read(5_000_001)
def merge(old,items):
    result={x['id']:x for x in old}; added=0; revised=0
    for item in items:
        prior=result.get(item['id'])
        if prior:
            # Do not overwrite a manually source-checked bootstrap summary with a feed excerpt.
            if prior['origin']=='source-checked snapshot':continue
            keys=('title','summary','published')
            if any(prior.get(k)!=item.get(k) for k in keys):
                result[item['id']]={**item,'discovered_at':prior['discovered_at'],'updated_at':now()};revised+=1
        else:result[item['id']]=item;added+=1
    return list(result.values())[-CAP:],added,revised

def run(dest=DEST,fetcher=fetch):
    old=json.loads(dest.read_text()) if dest.exists() else {'items':[],'runs':[]}
    statuses=[]; fresh=[]
    for source,url,domain in FEEDS:
        try:
            items,skipped=parse(fetcher(url,domain),source,domain); fresh.extend(items)
            statuses.append({'source':source,'url':url,'status':'ok','candidates':len(items),'skipped':skipped})
        except Exception as e:statuses.append({'source':source,'url':url,'status':'error','error':str(e)[:240]})
    items,added,revised=merge(old['items'],fresh)
    record={'at':now(),'mode':'live feed attempt','added':added,'revised':revised,'sources':statuses}
    result={'schema':1,'items':items,'runs':([record]+old.get('runs',[]))[:30]}
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',dir=dest.parent,delete=False) as f:json.dump(result,f,indent=2,ensure_ascii=False);tmp=f.name
    os.replace(tmp,dest)
    return record
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=DEST);args=p.parse_args();record=run(args.output);print(json.dumps(record,indent=2));raise SystemExit(0 if any(s['status']=='ok' for s in record['sources']) else 1)
