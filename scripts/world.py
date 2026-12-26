"""MoneyRadar daily job. World Monitor catalogs + first-party RSS."""
import json, subprocess, datetime as dt, xml.etree.ElementTree as ET, concurrent.futures as cf
from pathlib import Path
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
BASE='https://raw.githubusercontent.com/koala73/worldmonitor/main/scripts/shared/'

def get(url):
    return subprocess.check_output(['curl','-fsSL','--proto','=https','--max-time','18','--max-filesize','4000000','-A','MoneyRadar/1.0 (+https://github.com/alfr3dpy/moneyradar-ai)',url])

def feed(pair):
    name,url=pair
    try:
        root=ET.fromstring(get(url))
        if root.tag != 'rss' or root.find('channel') is None:
            raise ValueError('Invalid RSS feed')
        rows=[]
        for it in root.findall('.//item')[:55]:
            try:
                title=it.findtext('title','').strip()
                link=it.findtext('link','').strip()
                t=parsedate_to_datetime(it.findtext('pubDate')).timestamp()
                if title and link.startswith('https://') and 0<=now.timestamp()-t<259200:
                    rows.append(dict(source=name,title=title[:240],url=link,time=int(t*1000)))
            except Exception:continue
        return rows, dict(state='ok-with-items' if rows else 'ok-empty',count=len(rows))
    except Exception as exc:
        return [],dict(state='failed',count=0,error=type(exc).__name__)

def write(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
    tmp.replace(path)

def collect(path):
    cat=json.loads(get(BASE+'news-catalog.json'))['feeds']
    hosts={'www.hurriyet.com.tr','feeds.bbci.co.uk','rss.dw.com','www.birgun.net','www.cumhuriyet.com.tr','www.evrensel.net'}
    feeds={x['name']:x['url'] for x in cat if x.get('lang')=='tr' and urlsplit(x['url']).hostname in hosts}
    feeds['TRT Ekonomi']='https://www.trthaber.com/ekonomi_articles.rss'
    metals={x['display']:x['symbol'] for x in json.loads(get(BASE+'commodities.json'))['commodities'] if x['display'] in ('GOLD','SILVER')}
    goods={x['id']:x['hs4'] for x in json.loads(get(BASE+'supply-vulnerability-commodities.json'))['commodities']}
    with cf.ThreadPoolExecutor(8) as pool: results=list(pool.map(feed,feeds.items()))
    groups=[rows for rows,_ in results]
    outcomes={name:result[1] for name,result in zip(feeds,results)}
    rows=sorted({x['url']:x for group in groups for x in group}.values(),key=lambda x:-x['time'])
    failures=sum(v['state']=='failed' for v in outcomes.values())
    print(outcomes,metals,len(goods))
    # An empty response from every successful feed is a valid empty archive.
    # If some feeds fail and none has data, retain the previous archive instead.
    if failures and not rows:
        return 'failed',outcomes
    write(path,dict(at=now.isoformat(),sources={k:v['count'] for k,v in outcomes.items()},metals=metals,goods=goods,rows=rows))
    return ('partial' if failures else 'success'),outcomes

def main():
    global now
    now=dt.datetime.now(dt.timezone.utc)
    path=ROOT/'site/data/world.json'
    status_path=path.with_name('world-status.json')
    last=None
    try: last=json.loads(path.read_text(encoding='utf8')).get('at')
    except (OSError, ValueError, AttributeError): pass
    attempt=dict(checked_at=now.isoformat(),last_success_at=last,feeds={})
    try:
        state,outcomes=collect(path)
        attempt.update(state=state,feeds=outcomes)
        if state!='failed': attempt['last_success_at']=now.isoformat()
    except Exception as exc:
        attempt.update(state='failed',error=type(exc).__name__)
        print('Dünya gündemi yenilenemedi:',type(exc).__name__)
    write(status_path,attempt)

if __name__=='__main__':main()
