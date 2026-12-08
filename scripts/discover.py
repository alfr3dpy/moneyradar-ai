"""Daily novelty-first opportunity shortlist. No generated evidence or revenue claims."""
import datetime as dt, hashlib, json, re
from collect import DATA, get, write_json, clean, url_ok
from analyze import classify
from zoneinfo import ZoneInfo

# Rotating search vocabulary, not a catalogue of products to recommend.
SECTORS=[
 ("logistics","shipping label","returns management","customs documents","delivery scheduling"),
 ("healthcare administration","appointment reminders","clinic scheduling","insurance billing","patient intake"),
 ("construction","job costing","change orders","site inspection","material estimates"),
 ("education","attendance tracking","course scheduling","grading workflow","school administration"),
 ("property management","tenant screening","maintenance requests","lease renewal","inspection checklist"),
 ("food service","food waste","menu costing","supplier orders","allergen management"),
 ("professional services","time tracking","client onboarding","proposal approval","contract renewal"),
 ("manufacturing","quality inspection","inventory reconciliation","production scheduling","equipment maintenance"),
 ("accessibility","screen reader","caption editing","accessible forms","document accessibility"),
 ("small retail","barcode scanning","stock count","purchase orders","supplier catalog"),
 ("field service","route planning","service dispatch","work orders","equipment inspection"),
 ("compliance","audit trail","document retention","consent management","policy tracking"),
 ("creator operations","subtitle translation","licensing assets","content approval","royalty tracking"),
 ("nonprofits","donor reporting","volunteer scheduling","grant reporting","membership renewal")
]
LEGACY=re.compile(r"\b(?:pdf (?:invoice|export|converter)|workflow automation|price monitor(?:ing)?|customer feedback|spreadsheet automation|open.source alternative)\b",re.I)
NOISE=re.compile(r"\b(?:roadmap|sprint|benchmark|test case|pull request|internal|release notes|changelog|sentry|crash|stack trace|exception|regression|segfault|bug report|tutorial|contribution|fixme|as a user|as a customer)\b",re.I)
BUY=re.compile(r"\b(?:would pay|willing to pay|paid tool|budget|too expensive|cannot afford|can't afford|paying for)\b",re.I)
NEED=re.compile(r"\b(?:looking for|need(?:s|ed)?|wish|would like|cannot|can't|unable|missing|manual|tedious|time.consuming|frustrat\w*|how (?:can|do)|request|please add|workaround|struggl\w*)\b",re.I)
STOP=set("a an the for to in of is are i we you my our with and or on at by from can do how ask hn need needs looking want would like please add request feature support issue tool app software new make use using unable cannot missing manual".split())
def words(s): return set(re.findall(r"[a-z0-9]{3,}",str(s).lower()))-STOP
def similarity(a,b):
    a,b=words(a),words(b)
    return len(a&b)/len(a|b) if a and b else 0.0
def fingerprint(title):
    return hashlib.sha256(" ".join(sorted(words(title))).encode()).hexdigest()[:20]
def date_ok(s,day):
    try:return 0<=(day-dt.date.fromisoformat(str(s)[:10])).days<=7
    except (TypeError,ValueError):return False
def sector_plan(day):
    start=(day.toordinal()*2)%len(SECTORS)
    return [SECTORS[(start+i)%len(SECTORS)] for i in range(2)]
def eligible(x,day):
    title=x.get("title",""); term=x.get("term","")
    if not isinstance(title,str) or not title or not term or not url_ok(x.get("url","")) or not date_ok(x.get("date"),day):return False
    if LEGACY.search(title) or NOISE.search(title):return False
    if classify(x) in ("promotion","noise","solution"):return False
    if not (BUY.search(title) or NEED.search(title)):return False
    # Require a meaningful match in the title, rather than an unrelated body mention.
    target=words(term)
    return bool(target and len(words(title)&target)>=max(1,len(target)-1))
def fetch_candidates(day,fetch=get):
    records=[]; status=[]
    since=(day-dt.timedelta(days=7)).isoformat()
    cutoff=int(dt.datetime.combine(day-dt.timedelta(days=7),dt.time(),tzinfo=dt.timezone.utc).timestamp())
    for sector,*terms in sector_plan(day):
        for term in terms:
            jobs=[("GitHub","https://api.github.com/search/issues",{"q":f'"{term}" in:title is:issue is:open created:>={since}',"sort":"created","order":"desc","per_page":15},"items"),
                  ("Hacker News","https://hn.algolia.com/api/v1/search_by_date",{"query":term,"tags":"ask_hn","hitsPerPage":20,"numericFilters":"created_at_i>="+str(cutoff)},"hits")]
            for kind,base,params,key in jobs:
                try:
                    raw=fetch(base,params)
                    if not isinstance(raw.get(key),list):raise ValueError("invalid response")
                    count=0
                    for x in raw[key]:
                        if kind=="GitHub":
                            y=dict(id="gh-"+str(x["id"]),url=x.get("html_url",""),title=clean(x.get("title"),300),desc=clean(x.get("body"),300),date=str(x.get("created_at",""))[:10],project=x.get("repository_url","").split("/repos/")[-1],comments=x.get("comments",0))
                        else:
                            y=dict(id="hn-"+str(x["objectID"]),url="https://news.ycombinator.com/item?id="+str(x["objectID"]),title=clean(x.get("title"),300),desc=clean(x.get("story_text"),300),date=str(x.get("created_at",""))[:10],project="",comments=x.get("num_comments",0))
                        y.update(kind=kind,term=term,sector=sector)
                        if eligible(y,day):records.append(y);count+=1
                    status.append(dict(source=kind,term=term,ok=True,eligible=count))
                except Exception as e:
                    status.append(dict(source=kind,term=term,ok=False,error=type(e).__name__))
    return records,status
def shortlist(candidates,day,history):
    # A published source and near-duplicate title may not reappear for 30 days.
    recent=[]
    for x in history:
        try: age=(day-dt.date.fromisoformat(x["published"])).days
        except (ValueError,KeyError,TypeError):continue
        if 0<=age<30:recent.append(x)
    def match(x,y):
        return x["url"]==y.get("url") or fingerprint(x["title"])==y.get("fingerprint") or similarity(x["title"],y.get("title",""))>=0.65
    today=[x for x in recent if x["published"]==str(day)]
    # Same-day reruns preserve already published shortlist, not replace it.
    selected=[x["candidate"] for x in today if isinstance(x.get("candidate"),dict)]
    counts={}; projects=set()
    for x in selected:
        counts[x["sector"]]=counts.get(x["sector"],0)+1
        if x.get("project"):projects.add(x["project"])
    duplicate=0; filtered=0
    def rank(x):
        return (bool(BUY.search(x["title"])),x["kind"]=="Hacker News",x.get("date",""),min(10,max(0,int(x.get("comments") or 0))))
    for x in sorted((x for x in candidates if eligible(x,day)),key=rank,reverse=True):
        if any(match(x,y) for y in recent) or any(match(x,y) for y in selected):duplicate+=1;continue
        if len(selected)>=5 or counts.get(x["sector"],0)>=3 or (x.get("project") and x["project"] in projects):filtered+=1;continue
        y={**x,"payment_language":bool(BUY.search(x["title"])),"payment_verified":False,
           "validation":"Kaynağı oku; sorunun kimde ve ne sıklıkla oluştuğunu, mevcut çözümü ve ücretli pilot isteğini doğrula.",
           "repo_search":"https://github.com/search?type=repositories&q="+__import__("urllib.parse",fromlist=["quote"]).quote(x["term"])}
        selected.append(y);counts[x["sector"]]=counts.get(x["sector"],0)+1
        if x.get("project"):projects.add(x["project"])
        recent.append(dict(published=str(day),url=x["url"],title=x["title"],fingerprint=fingerprint(x["title"]),candidate=y))
    return selected,recent,duplicate,filtered
def main():
    day=dt.datetime.now(ZoneInfo("Europe/Istanbul")).date()
    candidates,status=fetch_candidates(day)
    if not any(x["ok"] for x in status):
        print("Discovery unavailable; previous shortlist preserved")
        write_json(DATA/"discovery-status.json",{"date":str(day),"status":status})
        return
    ledger=DATA/"discovery-history.json"
    history=json.loads(ledger.read_text(encoding="utf-8")) if ledger.exists() else []
    selected,history,duplicates,filtered=shortlist(candidates,day,history)
    write_json(ledger,history)
    write_json(DATA/"discovery-status.json",{"date":str(day),"status":status})
    result=dict(schema="moneyradar-discovery-v1",date=str(day),sectors=[x[0] for x in sector_plan(day)],status=status,candidates=selected,eligible_count=len(candidates),duplicates=duplicates,diversity_filtered=filtered,history_count=len(history),note="Yeni kaynaklara dayalı problem adaylarıdır; satış fikri ve ödeme isteği henüz doğrulanmamıştır. Yeterli kanıt yoksa liste boş kalır.")
    write_json(DATA/"discovery.json",result)
    print(json.dumps({k:result[k] for k in ("date","eligible_count","duplicates","diversity_filtered","history_count")},ensure_ascii=False))
if __name__=="__main__":main()
