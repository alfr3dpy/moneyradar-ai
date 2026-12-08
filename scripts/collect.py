"""Collect public discovery signals, not verified business opportunities. Python standard library only."""
import datetime as dt, json, math, os, re, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'site'/'data'
TOPICS=['workflow automation','price monitoring','PDF invoice','customer feedback','open source alternative','spreadsheet automation']
SCHEMA='moneyradar-report-v1'
def get(base, params):
    headers={'Accept':'application/json','User-Agent':'MoneyRadar-public-research/2.0'}
    if base.startswith('https://api.github.com/') and os.getenv('GITHUB_TOKEN'):
        headers['Authorization']='Bearer '+os.environ['GITHUB_TOKEN']
    req=urllib.request.Request(base+'?'+urllib.parse.urlencode(params),headers=headers)
    with urllib.request.urlopen(req,timeout=18) as r:
        return json.loads(r.read(5_000_000))
def clean(x, n=420):
    return re.sub(r'\s+',' ',re.sub(r'<[^>]*>',' ',str(x or ''))).strip()[:n]
def count(x):
    try: return max(0,int(x or 0))
    except (ValueError,TypeError): return 0
def url_ok(s):
    try: return urllib.parse.urlparse(s).scheme=='https' and bool(urllib.parse.urlparse(s).hostname)
    except (ValueError,TypeError): return False
def item(id,title,desc,url,date,kind,query,signals=0,comments=0,repos=None):
    return dict(id=str(id),title=clean(title,300),desc=clean(desc) or 'Açıklama yok; kaynağı incele.',url=url,date=str(date or '')[:10],kind=kind,query=query,signals=count(signals),comments=count(comments),repos=repos or [],cat='Hizmet',rating=[0]*5,cost=0,model='Müşteri talebi ve ödeme isteği ayrıca doğrulanmalı.')
def rank(x): return 20*math.log2(1+x['comments'])+12*math.log2(1+x['signals'])
def collect(fetch=get,now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    day=now.astimezone(ZoneInfo('Europe/Istanbul')).date().isoformat()
    cutoff=now-dt.timedelta(days=7); recent=cutoff.date().isoformat(); items={}; status=[]
    def run(name,topic,base,params,key,convert):
        try:
            result=fetch(base,params)
            if not isinstance(result.get(key),list): raise ValueError('API şeması geçersiz')
            found=[]
            for x in result[key]:
                y=convert(x,topic)
                if y['title'] and url_ok(y['url']): found.append(y);y['queries']=sorted(set(items.get(y['id'],{}).get('queries',[])+[topic]));items[y['id']]=y
            status.append(dict(source=name,topic=topic,ok=True,count=len(found),partial=bool(result.get('incomplete_results',False))))
        except Exception as e:
            status.append(dict(source=name,topic=topic,ok=False,count=0,error=type(e).__name__+(' HTTP '+str(e.code) if hasattr(e,'code') else '')))
    for q in TOPICS:
        run('GitHub Issues',q,'https://api.github.com/search/issues',dict(q=f'"{q}" in:title is:issue is:open created:>={recent}',sort='created',order='desc',per_page=20),'items',lambda x,q:item('gh-'+str(x['id']),x['title'],x.get('body'),x['html_url'],x.get('created_at'),'GitHub',q,x.get('reactions',{}).get('total_count'),x.get('comments'),[x['repository_url'].split('/repos/')[-1]] if '/repos/' in x.get('repository_url','') else []))
        run('GitHub Depoları',q,'https://api.github.com/search/repositories',dict(q=f'"{q}" in:name,description pushed:>={recent}',sort='updated',order='desc',per_page=8),'items',lambda x,q:item('repo-'+str(x['id']),x['full_name'],str(x.get('description') or '')+' | Lisans: '+str((x.get('license') or {}).get('spdx_id','Belirsiz'))+' | Son kod gönderimi: '+str(x.get('pushed_at',''))[:10],x['html_url'],x.get('pushed_at'),'GitHub Deposu',q,x.get('stargazers_count'),0,[x['full_name']]))
        run('Hacker News',q,'https://hn.algolia.com/api/v1/search',dict(query=q,tags='story',hitsPerPage=12,numericFilters='created_at_i>='+str(int(cutoff.timestamp()))),'hits',lambda x,q:item('hn-'+str(x['objectID']),x.get('title'),x.get('story_text'), 'https://news.ycombinator.com/item?id='+urllib.parse.quote(str(x['objectID']),safe=''),x.get('created_at'),'Hacker News',q,x.get('points'),x.get('num_comments')))
        run('Ask HN',q,'https://hn.algolia.com/api/v1/search_by_date',dict(query=q,tags='ask_hn',hitsPerPage=20,numericFilters='created_at_i>='+str(int(cutoff.timestamp()))),'hits',lambda x,q:item('hn-'+str(x['objectID']),x.get('title'),x.get('story_text'), 'https://news.ycombinator.com/item?id='+urllib.parse.quote(str(x['objectID']),safe=''),x.get('created_at'),'Hacker News',q,x.get('points'),x.get('num_comments')))
    selected=[]
    for kind in ('GitHub','Hacker News','GitHub Deposu'):
        group=[x for x in items.values() if x['kind']==kind]
        for q in TOPICS:
            matching=[x for x in group if q in x.get('queries',[x['query']])]
            selected.extend(sorted(matching,key=rank,reverse=True)[:12])
    selected=list({x['id']:x for x in selected}.values())
    return dict(schema=SCHEMA,date=day,generated_at=now.isoformat(),mode='public-source-signals',status=status,signals=selected,opportunities=[],note='Etkileşim ve lisans bilgileri kaynak sinyalidir; ödeme isteği veya ticari kullanım izni doğrulanmadı. ChatGPT raporu değildir.')
def write_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');tmp.replace(path)
def save(report,folder=DATA):
    folder.mkdir(parents=True,exist_ok=True)
    write_json(folder/'status.json',{'date':report['date'],'generated_at':report['generated_at'],'status':report['status']})
    if not any(x['ok'] for x in report['status']): return False
    archive=folder/'archive'; archive.mkdir(exist_ok=True)
    daily=archive/(report['date']+'.json')
    if daily.exists():
        previous=json.loads(daily.read_text(encoding='utf-8'))
        report={**report,'signals':list({x['id']:x for x in previous.get('signals',[])+report['signals']}.values())[:300]}
    write_json(daily,report)
    files=sorted(archive.glob('????-??-??.json'),reverse=True)
    for old in files[30:]: old.unlink()
    history=[json.loads(p.read_text(encoding='utf-8')) for p in files[:30]]
    merged={}
    for doc in history:
        for x in doc['signals']: merged.setdefault(x['id'],x)
    write_json(folder/'report.json',{**report,'signals':list(merged.values())[:500],'archive_dates':[x['date'] for x in history]})
    return True
if __name__=='__main__':
    report=collect();ok=save(report)
    print(json.dumps({'date':report['date'],'successful_queries':sum(s['ok'] for s in report['status']),'queries':len(report['status']),'signals':len(report['signals']),'report_updated':ok},ensure_ascii=False))
    if not ok: raise SystemExit(1)
