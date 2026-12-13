"""Evidence-first scoring. Missing evidence is never treated as verified demand."""
import datetime as dt
from urllib.parse import urlparse

WEIGHTS = {"demand":30,"payment":25,"technical":20,"capital":15,"competition":10}
KINDS = {"buyer_problem","buyer_budget","paid_pilot","competitor_price","repo_license","technical_test","trend"}
def score(evidence, today=None):
    today = today or dt.date.today()
    valid = []
    seen = set()
    for row in evidence:
        try:
            url = urlparse(row["url"])
            age = (today-dt.date.fromisoformat(row["date"])).days
            kind = row["kind"]
            if url.scheme != "https" or not url.hostname or not 0 <= age <= 30 or kind not in KINDS:
                continue
            if not row.get("excerpt") or row.get("reviewed") is not True:
                continue
            key = (row["url"],kind)
            if key in seen:
                continue
            seen.add(key)
            valid.append(row)
        except (KeyError,ValueError,TypeError):
            continue
    def count(kind):
        return len({r.get("independent_source") or urlparse(r["url"]).hostname for r in valid if r["kind"] == kind})
    demand = min(30,10*count("buyer_problem"))
    payment = min(25,10*count("buyer_budget")+15*count("paid_pilot"))
    technical = 20 if count("technical_test") and count("repo_license") else 0
    # Capital and competition require separate reviewed cost and market analysis.
    parts = dict(demand=demand,payment=payment,technical=technical,capital=0,competition=0)
    return dict(score=sum(parts.values()),parts=parts,weights=WEIGHTS.copy(),
                evidence=valid,paid_pilot_reported=bool(count("paid_pilot")),
                stage="pilot-review" if count("paid_pilot") else "research",
                note="Human-reviewed evidence only; this module does not independently verify claims. Missing criteria receive zero.")
