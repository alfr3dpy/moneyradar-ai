"""Demand-first research. Public sources, bounded requests, no invented demand."""
import datetime as dt, hashlib, json, re, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo
from collect import DATA, get, write_json, clean, url_ok

# Broad buyer-language searches: results determine the subject, not the reverse.
SEARCHES=[
 "looking for software","looking for a tool","recommend a tool","would pay",
 "too expensive","manual process","how do you manage","how do you track",
 "software for small business","spreadsheet alternative","looking for a service",
 "any recommendations"
]
# Exact sector terms used only for a small, rotating GitHub cross-check.
SECTORS=[
 ("Lojistik","shipping label","returns management"),
 ("Sağlık yönetimi","clinic scheduling","patient intake"),
 ("İnşaat","job costing","change orders"),
 ("Eğitim","attendance tracking","course scheduling"),
 ("Gayrimenkul","lease renewal","maintenance requests"),
 ("Gıda","menu costing","supplier orders"),
 ("Profesyonel hizmet","client onboarding","proposal approval"),
 ("Üretim","quality inspection","inventory reconciliation"),
 ("Erişilebilirlik","caption editing","accessible forms"),
 ("Perakende","barcode scanning","stock count"),
 ("Saha hizmeti","service dispatch","work orders"),
 ("Uyum","document retention","audit trail"),
 ("İçerik","royalty tracking","content approval"),
 ("Dernekler","donor reporting","volunteer scheduling")
]
PAY=re.compile(r"\b(?:would pay|willing to pay|paying (?:for|\$)|budget (?:of|is)|too expensive|can(?:not|'t) afford)\b",re.I)
WANT=re.compile(r"\b(?:looking for|need(?:s|ed)?|recommend(?:ation[s]?)?|would like|wish there|any (?:tool|software|service)|how (?:do|can) (?:you|we|i)|struggl\w*|time.consuming|manual(?:ly)?|tedious|frustrat\w*)\b",re.I)
CONTEXT=re.compile(r"\b(?:business|customer|client|shop|store|team|company|agency|restaurant|school|clinic|warehouse|inventory|supplier|invoice|orders?|shipment|booking|appointment|contract|reporting|compliance|work orders|production|accounting|billing|operations?|employees?|workflow|freelanc\w*|nonprofit|sales|marketing|merchant|retail|property|tenant|construction|accessibility|researcher|document|spreadsheet|records?|scheduling|tracking|project management|software|tool|service)\b",re.I)
HARD_NO=re.compile(r"\b(?:deterministic witness|competing acquisition|mutex|deadlock|race condition|rust preview|segfault|stack trace|test case|unit test|sprint|roadmap|changelog|benchmark|pull request|release notes|sentry|fixme|acceptance criteria|user story|log out securely|stack overflow|coding interview|career advice|job interview|hiring thread|who is hiring|what are you working on|what are you building)\b",re.I)
PROMO=re.compile(r"^\s*(?:show hn:|launch hn:|i (?:built|made|launched|created)|we (?:built|made|launched|created)|(?:feat|fix|refactor|chore|docs|test|ci)(?:\([^)]*\))?:|(?:us|story|task)[\s-]*\d+[\d.:]*\s*:)",re.I)
GH_STORY=re.compile(r"\bas (?:an?|the) .{1,80},?\s+i want\b",re.I)
# A request for an existing forum to implement a feature is not demand for
# independently purchasable software. Match a platform as the subject, not
# every mention of that platform (e.g. buyers seeking mention tracking).
PLATFORM=r"(?:hacker news|hn|reddit|github|stackoverflow|stack overflow|discord|linkedin|twitter)"
PLATFORM_FEATURE=re.compile(
    r"^\s*(?:ask hn:\s*)?(?:why\s+(?:doesn['’]t|won['’]t|can['’]t)\s+)?"+PLATFORM+
    r"\s+(?:(?:needs? to|should|must|ought to|has to|would benefit from)\s+(?:[a-z]+ly\s+)*|(?:please\s+))"
    r"(?:add|implement|support|enable|offer|provide|fix|remove|introduce|have)\b"
    r"|^\s*(?:ask hn:\s*)?why\s+(?:doesn['’]t|won['’]t|can['’]t)\s+"+PLATFORM+
    r"\s+(?:add|implement|support|enable|offer|provide|fix|remove|introduce|have)\b",re.I)
OLD=re.compile(r"\b(?:pdf (?:invoice|converter|export)|workflow automation|price monitor(?:ing)?|customer feedback|spreadsheet automation|open.source alternative)\b",re.I)
STOP=set("a an the for to in of is are i we you my our with and or on at by from can do how ask hn need needs looking want would like please add request feature support issue tool app software new make use using unable cannot missing manual recommend recommendations best any what about should could".split())
GENERIC=set("software tool service business company team small customer client manage tracking process alternative".split())
def words(text):
    return set(re.findall(r"[a-z0-9]{3,}",str(text).lower()))-STOP
def normalized(text):
    return " ".join(sorted(words(text)))
def fingerprint(text):
    return hashlib.sha256(normalized(text).encode()).hexdigest()[:20]
def similar(a,b):
    a,b=words(a),words(b)
    if not a or not b:return False
    common=len(a&b)
    return common>=2 and (common/len(a|b)>=.60 or (min(len(a),len(b))>=3 and common/min(len(a),len(b))>=.85))
def parse_day(value):
    try:return dt.date.fromisoformat(str(value)[:10])
    except (TypeError,ValueError):return None
def exact_term(title,term):
    # Require every meaningful token, not just one overlapping word.
    target=words(term)
    return bool(target) and target<=words(title)
def qualify(row,day):
    title=row.get("title",""); body=row.get("desc",""); source=row.get("kind")
    if not isinstance(title,str) or not title.strip() or not url_ok(row.get("url","")):return "invalid"
    created=parse_day(row.get("date"))
    if not created or not 0<=(day-created).days<=30:return "stale"
    if PROMO.search(title) or HARD_NO.search(title) or GH_STORY.search(title):return "technical_or_promo"
    if OLD.search(title):return "old_theme"
    text=title+" "+body
    if source=="GitHub":
        if not exact_term(title,row.get("term","")) or not CONTEXT.search(text):return "irrelevant"
        # A generic feature ticket is not a buyer. Require explicit spending/friction.
        if not (PAY.search(title) or (WANT.search(title) and re.search(r"\b(?:manual(?:ly)?|hours? (?:a|per|each)|every day|time.consuming|tedious)\b",text,re.I))):return "weak_intent"
    elif source=="Hacker News":
        if PLATFORM_FEATURE.search(title):return "platform_feature"
        if not (PAY.search(title) or WANT.search(title)):return "weak_intent"
        if not CONTEXT.search(text):return "irrelevant"
        if len(words(title)-GENERIC)<2:return "generic"
    else:return "invalid"
    return "eligible"
def make_jobs(day):
    start=int(dt.datetime.combine(day-dt.timedelta(days=30),dt.time(),tzinfo=dt.timezone.utc).timestamp())
    queries=SEARCHES + [f"{term} {intent}" for _, *terms in SECTORS for term in terms for intent in ("looking for","manual","too expensive")]
    jobs=[("Hacker News",q,"Serbest keşif","https://hn.algolia.com/api/v1/search_by_date",{"query":q,"tags":"ask_hn","hitsPerPage":30,"numericFilters":"created_at_i>="+str(start)},"hits") for q in queries]
    recent=(day-dt.timedelta(days=14)).isoformat()
    for i in range(4):
        sector,*terms=SECTORS[(day.toordinal()*2+i)%len(SECTORS)]
        for q in terms:
            jobs.append(("GitHub",q,sector,"https://api.github.com/search/issues",{"q":f'"{q}" in:title is:issue is:open created:>={recent} -label:bug',"sort":"created","order":"desc","per_page":20},"items"))
    return jobs
def get_candidates(day,fetch=get,workers=4,stats=None):
    def run(job):
        source,term,sector,base,params,key=job
        out=[];rejected={};seen=set()
        try:
            response=fetch(base,params)
            if not isinstance(response.get(key),list):raise ValueError("API shape")
            for x in response[key]:
                if not isinstance(x,dict):continue
                if source=="GitHub":
                    oid=str(x.get("id",""))
                    if oid.isdigit():seen.add("gh-"+oid)
                    row=dict(id="gh-"+str(x.get("id","")),url=x.get("html_url",""),title=clean(x.get("title"),300),desc=clean(x.get("body"),650),date=str(x.get("created_at",""))[:10],project=x.get("repository_url","").split("/repos/")[-1],comments=x.get("comments",0))
                else:
                    oid=str(x.get("objectID",""))
                    if not oid.isdigit():continue
                    seen.add("hn-"+oid)
                    row=dict(id="hn-"+oid,url="https://news.ycombinator.com/item?id="+oid,title=clean(x.get("title"),300),desc=clean(x.get("story_text"),650),date=str(x.get("created_at",""))[:10],project="",comments=x.get("num_comments",0))
                row.update(kind=source,term=term,sector=sector)
                reason=qualify(row,day)
                if reason=="eligible":out.append(row)
                else:rejected[reason]=rejected.get(reason,0)+1
            return out,dict(source=source,term=term,ok=True,scanned=len(response[key]),eligible=len(out),rejected=rejected),seen
        except Exception as e:return [],dict(source=source,term=term,ok=False,scanned=0,eligible=0,error=type(e).__name__+(" HTTP "+str(e.code) if hasattr(e,"code") else "")),set()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        batches=list(ex.map(run,make_jobs(day)))
    rows={}; statuses=[]; unique=set()
    for batch,status,ids in batches:
        statuses.append(status);unique.update(ids)
        for x in batch:rows.setdefault(x["id"],x)
    if stats is not None:
        stats["unique_scanned"]=len(unique)
    return list(rows.values()),statuses
def related(a,b):
    if "url_hash" in b:
        if hashlib.sha256(str(a.get("url","")).encode()).hexdigest()==b["url_hash"]:return True
        left={hashlib.sha256(t.encode()).hexdigest() for t in words(a["title"])}
        right=set(b.get("token_hashes",[]))
        if not left or not right:return False
        common=len(left&right)
        return common>=2 and (common/len(left|right)>=.60 or (min(len(left),len(right))>=3 and common/min(len(left),len(right))>=.85))
    return a.get("url")==b.get("url") or fingerprint(a["title"])==fingerprint(b.get("title","")) or similar(a["title"],b.get("title",""))
def rank(row):
    try:comments=min(12,max(0,int(row.get("comments") or 0)))
    except (TypeError,ValueError):comments=0
    return (bool(PAY.search(row["title"])),bool(PAY.search(row["desc"])),row["kind"]=="Hacker News",row["date"],comments)
def enrich(x):
    pay=bool(PAY.search(x["title"]+" "+x["desc"]))
    terms=sorted(words(x["title"])-GENERIC)
    query=" ".join(terms[:5]) or x["term"]
    return {**x,"payment_language":pay,"payment_verified":False,
            "type":"Maliyet/ödeme ifadesi" if pay else "Çözüm arayışı",
            "repo_search":"https://github.com/search?type=repositories&q="+urllib.parse.quote(query),
            "competition_search":"https://www.google.com/search?q="+urllib.parse.quote(query+" software pricing"),
            "validation":"Önce kaynak sahibinin anlattığı işi ve mevcut çözümünü doğrula; sonra aynı sorunu yaşayan 3 kişiyle görüş. Ücretli pilot olmadan ürün geliştirme."}
def select(candidates,day,history,legacy=()):
    recent=[]
    for x in history:
        date=parse_day(x.get("published"))
        if date and 0<=(day-date).days<365:recent.append(x)
    old=[x for x in legacy if (parse_day(x.get("published")) and 0<=(day-parse_day(x.get("published"))).days<365)]
    # Same-day reruns must not resurrect an invalid older candidate.
    selected=[x["candidate"] for x in recent if x.get("published")==str(day) and isinstance(x.get("candidate"),dict) and qualify(x["candidate"],day)=="eligible"]
    recent=[x for x in recent if x.get("published")!=str(day) or any(x.get("url")==y["url"] for y in selected)]
    duplicates=0; limited=0; projects={x["project"] for x in selected if x.get("project")}
    for row in sorted(candidates,key=rank,reverse=True):
        if qualify(row,day)!="eligible":continue
        if any(related(row,x) for x in recent+old) or any(related(row,x) for x in selected):
            duplicates+=1;continue
        if len(selected)>=5 or (row.get("project") and row["project"] in projects):
            limited+=1;continue
        x=enrich(row);selected.append(x)
        if x.get("project"):projects.add(x["project"])
        recent.append(dict(published=str(day),url=x["url"],title=x["title"],candidate=x))
    return selected,recent,duplicates,limited
def read_list(path):
    if not path.exists():return []
    d=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(d,list):raise ValueError("history invalid")
    return d
def main():
    now=dt.datetime.now(ZoneInfo("Europe/Istanbul"));day=now.date()
    stats={};rows,status=get_candidates(day,stats=stats)
    write_json(DATA/"demand-status.json",dict(date=str(day),checked_at=now.isoformat(),status=status))
    if not any(x["ok"] for x in status):
        print("All demand queries failed; last successful report preserved");return
    selected,history,dupes,limited=select(rows,day,read_list(DATA/"demand-history.json"),read_list(DATA/"discovery-history.json")+read_list(DATA/"reddit-history.json"))
    rejected={}
    for s in status:
        for k,n in s.get("rejected",{}).items():rejected[k]=rejected.get(k,0)+n
    report=dict(schema="moneyradar-demand-v1",date=str(day),generated_at=now.isoformat(),candidates=selected,
      scanned=sum(x["scanned"] for x in status),unique_scanned=stats["unique_scanned"],eligible=len(rows),duplicates=dupes,limited=limited,rejected=rejected,
      history_count=len(history),status=status,note="Gerçek kaynak ifadeleri, ticari talep veya doğrulanmış ödeme değildir. Başlıklar kaynak dilindedir. Yeni kanıt yoksa liste boş kalır.")
    write_json(DATA/"demand-history.json",history);write_json(DATA/"demand.json",report)
    print(json.dumps({**{k:report[k] for k in ("date","scanned","unique_scanned","eligible","duplicates","limited","rejected")},"published":len(selected),"queries_ok":sum(x["ok"] for x in status)},ensure_ascii=False))
if __name__=="__main__":
    try:
        import world
        world.main()
    except Exception as exc:
        print("Dünya gündemi yenilenemedi:",type(exc).__name__)
    main()

