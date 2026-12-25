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
        items=ET.fromstring(get(url)).findall('.//item')
        rows=[]
        for it in items[:55]:
            try:
                title=it.findtext('title','').strip()
                link=it.findtext('link','').strip()
                t=parsedate_to_datetime(it.findtext('pubDate')).timestamp()
                if title and link.startswith('https://') and 0<=now.timestamp()-t<259200:
                    rows.append(dict(source=name,title=title[:240],url=link,time=int(t*1000)))
            except Exception:continue
        return rows
    except Exception:return []
def main():
    global now
    now=dt.datetime.now(dt.timezone.utc)
    cat=json.loads(get(BASE+'news-catalog.json'))['feeds']
    hosts={'www.hurriyet.com.tr','feeds.bbci.co.uk','rss.dw.com','www.birgun.net','www.cumhuriyet.com.tr','www.evrensel.net'}
    feeds={x['name']:x['url'] for x in cat if x.get('lang')=='tr' and urlsplit(x['url']).hostname in hosts}
    feeds['TRT Ekonomi']='https://www.trthaber.com/ekonomi_articles.rss'
    metals={x['display']:x['symbol'] for x in json.loads(get(BASE+'commodities.json'))['commodities'] if x['display'] in ('GOLD','SILVER')}
    goods={x['id']:x['hs4'] for x in json.loads(get(BASE+'supply-vulnerability-commodities.json'))['commodities']}
    with cf.ThreadPoolExecutor(8) as pool: groups=list(pool.map(feed,feeds.items()))
    status=dict(zip(feeds,map(len,groups)))
    print(status,metals,len(goods))
    if not any(groups):return
    rows=sorted({x['url']:x for group in groups for x in group}.values(),key=lambda x:-x['time'])
    path=ROOT/'site/data/world.json'
    path.write_text(json.dumps(dict(at=now.isoformat(),sources=status,metals=metals,goods=goods,rows=rows),ensure_ascii=False),encoding='utf8')
if __name__=='__main__':main()
