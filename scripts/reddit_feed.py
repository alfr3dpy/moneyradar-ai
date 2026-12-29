"""Approved, read-only Reddit integration; never scrape unauthenticated endpoints.
Raw post bodies are processed in memory only. Daily display is a Pages artifact,
not a Git archive; long-term duplicate memory stores only irreversible digests.
"""
import datetime as dt
import hashlib
import itertools
import json
import os
import re
from zoneinfo import ZoneInfo

from collect import DATA, clean, write_json
from demand import (CONTEXT, GENERIC, GH_STORY, HARD_NO, OLD, PAY, PROMO, WANT,
                    enrich, parse_day, rank, read_list, related, words)

GROUPS = (
    ("Küçük işletmeler", "smallbusiness+Entrepreneur"),
    ("E-ticaret", "shopify+EtsySellers+ecommerce"),
    ("Serbest çalışma", "freelance+Upwork"),
    ("İşletme yazılımları", "SaaS+microsaas"),
    ("Üretim", "3Dprinting+woodworking"),
    ("Tasarım ve içerik", "graphic_design+photography"),
    ("Saha hizmetleri", "construction+HVAC"),
    ("Ofis ve operasyon", "Accounting+sysadmin"),
)
QUERIES = ('"looking for" OR "recommend"', '"too expensive" OR "would pay"',
           '"manual" OR "time consuming"', '"how do you" OR "struggling"')
ID = re.compile(r"^[a-z0-9]{3,15}$")
PROMOTIONAL = re.compile(r"\b(?:i (?:built|launched|created|made) (?:an? |my |this )|we (?:built|launched|created)|sign up|dm me for|check out my|looking for beta testers|market research|validate my idea)\b", re.I)

def config(env):
    return (env.get("REDDIT_APPROVED", "").casefold() == "true"
            and all(env.get(key, "").strip() for key in
                    ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET", "REDDIT_USER_AGENT")))

def build_client(env):
    import praw
    return praw.Reddit(client_id=env["REDDIT_CLIENT_ID"],
                       client_secret=env["REDDIT_CLIENT_SECRET"],
                       user_agent=env["REDDIT_USER_AGENT"],
                       ratelimit_seconds=0, timeout=10)

def jobs(day):
    start = day.toordinal() % len(GROUPS)
    return [(sector, communities, term)
            for sector, communities in (GROUPS[(start+i)%len(GROUPS)] for i in range(3))
            for term in QUERIES]

def normalize(post, sector, term):
    """Accept only public, current self-posts with a canonical Reddit link."""
    # PRAW may fetch additional data on attribute access. Read listing fields only.
    data = vars(post)
    pid = str(data.get("id", ""))
    body = str(data.get("selftext", "") or "")
    if (not ID.fullmatch(pid) or not data.get("is_self", False)
            or data.get("over_18", True) or data.get("stickied", False)
            or data.get("removed_by_category")
            or body.strip() in ("[deleted]", "[removed]")):
        return None
    try:
        date = dt.datetime.fromtimestamp(float(data["created_utc"]), dt.timezone.utc).date().isoformat()
    except (KeyError, ValueError, TypeError, OverflowError, OSError):
        return None
    return dict(id="reddit-"+pid, url="https://www.reddit.com/comments/"+pid+"/",
                title=clean(data.get("title", ""), 300), desc=clean(body, 650),
                date=date, kind="Reddit", term=term, sector=sector,
                project="", community=clean(str(data.get("subreddit", "")), 80),
                comments=data.get("num_comments", 0))

def qualify_reddit(row, day):
    if not row or not row["title"]:
        return "invalid"
    created = parse_day(row["date"])
    if not created or not 0 <= (day-created).days <= 7:
        return "stale"
    title, body = row["title"], row["desc"]
    text = title+" "+body
    if PROMO.search(title) or HARD_NO.search(title) or GH_STORY.search(title) or PROMOTIONAL.search(text):
        return "technical_or_promo"
    if OLD.search(title):
        return "old_theme"
    if not CONTEXT.search(text) or len(words(title)-GENERIC) < 2:
        return "irrelevant"
    if not (WANT.search(text) or PAY.search(text)):
        return "weak_intent"
    return "eligible"

def collect(day, env=None, client_factory=build_client):
    env = os.environ if env is None else env
    if not config(env):
        return [], [dict(source="Reddit", term="OAuth", ok=False, state="approval_required",
                         scanned=0, eligible=0, error="Onaylı API erişimi / Secrets bekleniyor.")]
    try:
        client = client_factory(env)
    except Exception as exc:
        return [], [dict(source="Reddit", term="OAuth", ok=False, state="error",
                         scanned=0, eligible=0, error=type(exc).__name__)]
    rows, statuses = {}, []
    for sector, communities, term in jobs(day):
        scanned, accepted, rejected = 0, 0, {}
        try:
            for post in itertools.islice(client.subreddit(communities).search(term, sort="new", time_filter="week", limit=20),20):
                scanned += 1
                row = normalize(post, sector, term)
                reason = qualify_reddit(row, day)
                if reason == "eligible":
                    rows.setdefault(row["id"], row)
                    accepted += 1
                else:
                    rejected[reason] = rejected.get(reason, 0) + 1
            statuses.append(dict(source="Reddit", term=communities+" / "+term,
                                 ok=True, state="ok", scanned=scanned, eligible=accepted, rejected=rejected))
        except Exception as exc:
            # Stop rather than repeatedly hitting an auth/rate/network failure.
            statuses.append(dict(source="Reddit", term=communities+" / "+term, ok=False,
                                 state="error", scanned=scanned, eligible=accepted,
                                 rejected=rejected, error=type(exc).__name__))
            break
    return list(rows.values()), statuses

def digest(value):
    return hashlib.sha256(str(value).encode()).hexdigest()

def memory(row, day):
    return dict(published=str(day), url_hash=digest(row["url"]),
                token_hashes=sorted(digest(t) for t in words(row["title"])))

def matches(row, entries, day):
    for x in entries:
        if x.get("url_hash") == digest(row["url"]) and x.get("published") == str(day):
            # Same-day rerun may publish the exact same still-live source.
            continue
        if related(row, x):
            return True
    return False

def select_reddit(rows, day, history, other):
    history = [x for x in history if parse_day(x.get("published")) and
               0 <= (day-parse_day(x["published"])).days < 365]
    other = [x for x in other if parse_day(x.get("published")) and
             0 <= (day-parse_day(x["published"])).days < 365]
    candidates, counts, dupes, limited = [], {}, 0, 0
    for row in sorted(rows, key=rank, reverse=True):
        if qualify_reddit(row, day) != "eligible":
            continue
        if matches(row, history, day) or any(related(row, x) for x in other+candidates):
            dupes += 1
            continue
        community = row["community"]
        if len(candidates) >= 5 or counts.get(community, 0) >= 2:
            limited += 1
            continue
        item = enrich(row)
        # Display source title/link only; no user names or post bodies.
        item.pop("desc", None)
        candidates.append(item)
        counts[community] = counts.get(community, 0) + 1
        entry = memory(row, day)
        if entry not in history:
            history.append(entry)
    return candidates, history, dupes, limited

def main():
    now = dt.datetime.now(ZoneInfo("Europe/Istanbul"))
    day = now.date()
    rows, status = collect(day)
    # A full outage yields no current posts; partial success is labeled by the UI.
    if not any(s["ok"] for s in status):
        rows = []
    history_path = DATA/"reddit-history.json"
    selected, history, dupes, limited = select_reddit(
        rows, day, read_list(history_path),
        read_list(DATA/"demand-history.json")+read_list(DATA/"discovery-history.json"))
    write_json(history_path, history)
    report = dict(schema="reddit-demand-v1", date=str(day), checked_at=now.isoformat(),
                  candidates=selected, status=status, scanned=sum(s["scanned"] for s in status),
                  duplicates=dupes, limited=limited,
                  note="Kaynak sinyali; doğrulanmış ödeme değildir.")
    write_json(DATA/"reddit-report.json", report)
    print(json.dumps(dict(reddit_queries_ok=sum(s["ok"] for s in status),
                          reddit_queries_attempted=len(status), reddit_scanned=report["scanned"],
                          reddit_published=len(selected),
                          reddit_state="ok" if all(s["ok"] for s in status) else status[-1]["state"]),
                     ensure_ascii=False))

if __name__ == "__main__":
    main()
