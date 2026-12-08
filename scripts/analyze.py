"""Deterministic business discovery triage; no LLM or verified revenue claims."""
import datetime as dt, json, re
from pathlib import Path
from collect import DATA, write_json
PROFILES=[
 ("workflow automation","İş akışı otomasyonu","Küçük işletmeler, operasyon ekipleri","Form → tablo → e-posta otomasyonu","$99–299 / pilot",["workflow","automation","automate","zapier","n8n"],"3 işletmeye bir manuel sürecin süresini sor; tek akışı demo et."),
 ("price monitoring","Rakip fiyat takibi","E-ticaret satıcıları","5 izinli ürün için fiyat değişim bildirimi","$9–29 / ay",["price","pricing","competitor","stock monitor","price tracker"],"5 satıcıya mevcut takip sürecini sor; izinli 5 ürünle örnek bildirim yap."),
 ("PDF invoice","PDF belge dönüştürme","Muhasebe ve küçük işletmeler","PDF faturadan düzenlenebilir CSV / Excel","$10–40 / iş",["pdf","invoice","receipt","bank statement"],"3 anonim veya sentetik belgeyle alan doğruluğunu ölç; ücretli pilot teklif et."),
 ("customer feedback","Müşteri geri bildirimleri","Küçük SaaS ekipleri","Geri bildirimleri tek panelde sınıflandırma","$9–29 / ay",["feedback","survey","feature request","customer complaint"],"3 ekipten mevcut takip yöntemini öğren; örnek rapor hazırla."),
 ("open source alternative","Açık kaynak alternatifleri","Abonelik giderini azaltmak isteyen ekipler","Tek araç için kurulum ve geçiş hizmeti","$49–199 / kurulum",["alternative","open source","self-host","self host","too expensive"],"Bir ücretli aracın kullanıcılarına geçiş engellerini sor; lisansı kontrol et."),
 ("spreadsheet automation","Tablo otomasyonu","Excel ve Sheets kullanan ekipler","Tekrarlanan raporları otomatik hazırlama","$15–49 / şablon",["spreadsheet","excel","google sheets","csv"],"5 kullanıcıya en çok zaman alan tablo işini sor; örnek veriyle şablon test et.")
]
PROMO=re.compile(r"^\s*(?:show hn:|launch hn:|i (?:built|made|launched|created)|we (?:built|made|launched|created)|(?:feat|fix|refactor|chore|docs|test|ci)(?:\([^)]*\))?:)|\b(?:workflow pack contribution|import-ready|release announcement|introducing our)\b",re.I)
PAY=re.compile(r"\b(?:would pay|willing to pay|pay for|budget of|too expensive|can't afford|cannot afford)\b",re.I)
PAIN=re.compile(r"\b(?:need|wish|want|request|missing|cannot|can't|unable|manual|tedious|pain|frustrat\w*|expensive|looking for|how (?:do|can)|feature request|please add|would like|problem|workaround|slow|too expensive)\b",re.I)
NOISE=re.compile(r"\b(?:sprint|roadmap|meeting notes|changelog|release notes|daily log|tracking board|status report|meta issue|implementation plan|internal board|work log|test plan|research\s*\()\b",re.I)
def contains(text,terms):
    return any(re.search(r"(?<!\w)"+re.escape(t)+r"(?!\w)",text,re.I) for t in terms)
def classify(x):
    title=str(x.get("title",""))
    if x.get("kind") not in ("GitHub","Hacker News"): return "solution"
    if PROMO.search(title): return "promotion"
    if NOISE.search(title): return "noise"
    if PAY.search(title): return "payment-language"
    if PAIN.search(title): return "problem"
    return "unclear"
def group_key(s):
    if s.get("kind")=="GitHub":
        return "gh:"+str((s.get("repos") or [s["url"].split("/issues/")[0]])[0]).lower()
    return "hn:"+str(s.get("id"))
def safe_int(x):
    try: return max(0,int(x))
    except (ValueError,TypeError): return 0
def analyze(report):
    try: day=dt.date.fromisoformat(report["date"])
    except (ValueError,KeyError,TypeError): raise ValueError("Geçersiz rapor tarihi")
    records={}
    for x in report.get("signals",[]):
        if not isinstance(x,dict) or not x.get("id") or not x.get("url","").startswith("https://"): continue
        try: age=(day-dt.date.fromisoformat(x.get("date","")[:10])).days
        except (ValueError,TypeError): continue
        if 0<=age<=7: records[x["id"]]=x
    result=[]
    for key,title,buyer,product,price,terms,action in PROFILES:
        relevant=[x for x in records.values() if key in x.get("queries",[x.get("query")]) and contains(str(x.get("title","")),terms)]
        repos=[x for x in records.values() if x.get("kind")=="GitHub Deposu" and contains(str(x.get("title",""))+" "+str(x.get("desc","")),terms) and key in x.get("queries",[x.get("query")])]
        candidates=[x for x in relevant if classify(x) in ("problem","payment-language")]
        candidates.sort(key=lambda x:(min(20,safe_int(x.get("comments"))),min(20,safe_int(x.get("signals"))),x.get("date","")),reverse=True)
        evidence={}
        for x in candidates: evidence.setdefault(group_key(x),x)
        e=list(evidence.values()); sources=len({x["kind"] for x in e}); n=len(e)
        # No score points from repository popularity or unverified willingness to pay.
        score=min(60,12*n)+(15 if sources==2 else 5 if sources==1 else 0)
        # 25 points intentionally reserved for manual buyer validation.
        stage="Görüşme adayı" if n>=2 else "Zayıf sinyal" if n else "Kanıt yok"
        def excerpt(x): return {**{k:x.get(k) for k in ("title","url","date","kind","desc","comments","signals")},"classification":classify(x)}
        result.append(dict(id=key,title=title,buyer=buyer,product=product,price_test=price,next_step=action,score=score,stage=stage,evidence_count=n,source_types=sources,evidence=[excerpt(x) for x in e[:5]],repos=[excerpt(x) for x in sorted(repos,key=lambda x:x.get("date",""),reverse=True)[:5]],payment_verified=False,payment_language_count=sum(classify(x)=="payment-language" for x in e),promotions_excluded=sum(classify(x)=="promotion" for x in relevant),matched=len(relevant),rejected=len([x for x in relevant if x.get("kind")!="GitHub Deposu"])-len(candidates)))
    return dict(schema="moneyradar-analyst-v1",date=str(day),generated_at=report.get("generated_at"),source_count=len(records),topics=sorted(result,key=lambda x:(-x["score"],x["title"])),note="Ürün duyuruları ve kod değişikliği başlıkları talep sayılmaz. Puan, yalnızca yakın tarihli açık problem ifadesi ve kaynak çeşitliliğini ölçen kurallı bir ön elemedir. 25 puan müşteri doğrulamasına ayrılmıştır; otomatik verilmez. Fiyatlar deney hipotezidir; gelir garantisi değildir.")
if __name__=="__main__":
    report=json.loads((DATA/"report.json").read_text(encoding="utf-8"))
    if report.get("generated_at"):
        result=analyze(report);write_json(DATA/"analyst.json",result)
        print(json.dumps({"topics":len(result["topics"]),"evidence":sum(x["evidence_count"] for x in result["topics"]),"source_count":result["source_count"]}))
    else:
        print("Henüz başarılı tarama yok; analiz üretilmedi.")
