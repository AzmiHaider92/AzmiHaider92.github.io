#!/usr/bin/env python3
"""Collect, merge and score AI papers, articles, tutorials and workshops.

    python collect.py              full run: fetch every source, write ../data/feed.json
    python collect.py --offline    only curated.json + the previous feed (no network)

Standard library only, plus Pillow for pictures. If sentence-transformers is installed, topic matching also
uses embeddings; otherwise it uses the weighted terms in config.json.

What is stored per item:
  rel      topic id -> 0..1, how closely the item matches each interest
  quality  0..1, how much independent evidence says it is worth reading
  evidence the reasons, each with its source link
The page combines these with freshness and whichever interests are switched on.
"""
import datetime as dt, html, json, math, os, re, sys, time
import urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "data" / "feed.json"
CFG = json.loads((HERE / "config.json").read_text())
NOW = dt.datetime.now(dt.timezone.utc)
TEXT = int(os.getenv("TEXT_LIMIT") or 500)       # how much of each abstract the page gets, for matching typed topics
KEEP_DAYS = {"paper": 120, "article": 150, "tutorial": 730, "workshop": 9999}

# ---------- helpers ----------
def get(url, data=None, headers=None, tries=4):
    """HTTP GET/POST with backoff on rate limits and server errors."""
    h = {"User-Agent": "paperpluck/1.0 (personal research feed)", **(headers or {})}
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or n == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
            if n == tries - 1:
                raise
        time.sleep(6 * 2 ** n)

def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def short(s, limit=280):
    """First whole sentences up to the limit."""
    out = ""
    for part in re.split(r"(?<=[.!?])\s+(?=[A-Z])", clean(s)):
        if out and len(out) + len(part) > limit:
            break
        out = (out + " " + part).strip()
    return out if len(out) <= limit + 80 else out[:limit].rsplit(" ", 1)[0] + "…"

CLAIM = re.compile(r"\b(we|this (?:paper|work|article|report|survey)|our (?:method|approach|framework|model|key))\b[^.]{0,60}?\b(introduc|propos|present|show|develop|describ|demonstrat|prov|find|deriv|study|investigat|release|design|build|adapt|argu|learn)", re.I)

def gist(abstract):
    """The one sentence that says what is new, not the background that opens most abstracts."""
    parts = [p for p in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", clean(abstract)) if len(p) > 30]
    if not parts:
        return ""
    strong = re.compile(r"\b(introduc|propos|present)", re.I)
    def score(n):
        p = parts[n]
        return 3 * bool(CLAIM.search(p)) + 1.5 * bool(CLAIM.search(p) and strong.search(p)) - 0.15 * n - (len(p) > 260) - 4 * bool(re.search(r"\b(release|publicly available|open-source (?:the|our|all)|code (?:is|and|will))\b", p, re.I) and re.search(r"\b(code|dataset|weights|project page)\b", p, re.I))
    best = parts[max(range(len(parts)), key=score)]
    best = re.sub(r"^(To (?:address|tackle|overcome|bridge|solve|close|fill)[^,]{0,90}|In this (?:paper|work|article|report)|Here|Specifically|Thus|Therefore|However|Motivated by [^,]{0,80}),\s*", "", best)
    best = best[0].upper() + best[1:]
    return best if len(best) <= 240 else best[:230].rsplit(" ", 1)[0].rstrip(",;:") + "…"

def key(title):
    return re.sub(r"[^a-z0-9]", "", title.lower())[:90]

def arxiv_id(url):
    m = re.search(r"(\d{4}\.\d{4,5})", url or "")
    return m.group(1) if m else None

def day(s):
    return (s or "")[:10]

def web(url):
    return url if re.match(r"https?://", url or "") else None

def item(kind, title, url, date, **k):
    return {"kind": kind, "title": clean(title), "url": url, "date": day(date), "signals": {}, "evidence": [], **k}

# ---------- sources ----------
def hf_daily(days=14):
    """Hugging Face Daily Papers: community votes, code links, stars."""
    out = []
    for n in range(days):
        d = (NOW - dt.timedelta(days=n)).date().isoformat()
        for row in json.loads(get(f"https://huggingface.co/api/daily_papers?date={d}&limit=100")):
            p = row.get("paper") or {}
            if not p.get("id") or not p.get("title"):
                continue
            up, stars = int(p.get("upvotes") or 0), int(p.get("githubStars") or 0)
            it = item("paper", p["title"], f"https://arxiv.org/abs/{p['id']}", p.get("publishedAt") or d,
                      summary=gist(p.get("ai_summary") or p.get("summary")), seen=d, text=clean(p.get("summary")),
                      code=web(p.get("githubRepo")), project=web(p.get("projectPage")), kw=(p.get("ai_keywords") or [])[:20],
                      by=", ".join(a.get("name", "") for a in (p.get("authors") or [])[:3]))
            it["signals"] = {"upvotes": up, "stars": stars}
            it["evidence"] = [{"label": f"{up} upvotes", "source": "Hugging Face", "url": f"https://huggingface.co/papers/{p['id']}"}]
            out.append(it)
        time.sleep(0.4)
    return out

VENUE = re.compile(r"\b(NeurIPS|ICLR|ICML|CVPR|ICCV|ECCV|AISTATS|UAI|ACL|EMNLP|CoRL|SIGGRAPH(?: Asia)?|TMLR|3DV|WACV)\b[\s'’]*(20\d\d)?", re.I)

PROPER = {v.lower(): v for v in ("NeurIPS", "ICLR", "ICML", "CVPR", "ICCV", "ECCV", "AISTATS", "UAI", "ACL", "EMNLP", "CoRL", "SIGGRAPH", "SIGGRAPH Asia", "TMLR", "3DV", "WACV")}

def arxiv(days=14):
    """Newest arXiv papers per topic. The comment field often names the venue."""
    ns, out = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}, []
    todo, missed, last, row = [(t, 0) for t in CFG["topics"]], [], None, 0
    since = (NOW - dt.timedelta(days=days)).date().isoformat()
    while todo:
        t, tried = todo.pop(0)
        q = urllib.parse.urlencode({"search_query": t["arxiv"], "sortBy": "submittedDate", "sortOrder": "descending", "max_results": 60})
        try:
            found = ET.fromstring(get("https://export.arxiv.org/api/query?" + q, tries=1)).findall("a:entry", ns)
        except Exception as e:                   # one refused question must not cost the others: ask again at the end
            last, row = e, row + 1
            if row == 6:                         # it is refusing everything: carry on without it
                missed += [t["name"]] + [x["name"] for x, _ in todo]; break
            if tried < 3: todo.append((t, tried + 1)); time.sleep(45)
            else: missed.append(t["name"])
            continue
        row = 0
        for e in found:
            aid, date = arxiv_id(e.findtext("a:id", "", ns)), day(e.findtext("a:published", "", ns))
            if not aid or date < since:
                continue
            text = clean(e.findtext("a:summary", "", ns))
            it = item("paper", e.findtext("a:title", "", ns), f"https://arxiv.org/abs/{aid}", date, summary=gist(text), text=text,
                      by=", ".join(a.findtext("a:name", "", ns) for a in e.findall("a:author", ns)[:3]))
            note = clean(e.findtext("x:comment", "", ns))
            m = VENUE.search(note)
            if m and re.search(r"accept|appear|publish|oral|spotlight|poster|camera", note, re.I):
                level = next((w for w in ("oral", "spotlight") if w in note.lower()), "accepted")
                it["signals"]["venue"], it["venue"] = level, " ".join(x for x in (PROPER.get(m[1].lower(), m[1]), m[2]) if x)
                it["evidence"].append({"label": f"{level.capitalize()}, {it['venue']}", "source": "authors' note on arXiv", "url": it["url"]})
            out.append(it)
        time.sleep(8)  # arXiv asks for at least 3 seconds between requests
    if missed:
        print("  arXiv gave no answer for:", ", ".join(missed))
        if len(missed) == len(CFG["topics"]):
            raise last
    return out

def complete(items):
    """Whole abstracts from arXiv for papers that have none, or only the start of one."""
    ns, need = {"a": "http://www.w3.org/2005/Atom"}, {}
    for i in items:
        aid = arxiv_id(i["url"]) if "arxiv.org" in i["url"] else i.get("arxiv")
        if i["kind"] == "paper" and aid and (not i.get("text") or len(i["text"]) in (TEXT, 900) or i["text"].endswith("…")):
            need[aid] = i
    ids, n = list(need), 0
    for k in range(0, len(ids), 80):
        q = urllib.parse.urlencode({"id_list": ",".join(ids[k:k + 80]), "max_results": 80})
        for e in ET.fromstring(get("https://export.arxiv.org/api/query?" + q)).findall("a:entry", ns):
            i, text = need.get(arxiv_id(e.findtext("a:id", "", ns))), clean(e.findtext("a:summary", "", ns))
            if i and len(text) > len(i.get("text") or ""):
                i["text"] = text; n += 1
                if not i.get("summary"): i["summary"] = gist(text)
        time.sleep(8)
    print(f"  whole abstracts fetched: {n} of {len(ids)}")

def conferences():
    """Orals, spotlights, highlights and awards of each conference's newest year (see venues.py)."""
    import venues
    path = OUT.with_name("editions.json")
    state = json.loads(path.read_text()) if path.exists() else {}
    out = venues.papers(get, item, gist, CFG["conferences"], state, NOW) + venues.workshops(get, item, short, CFG["conferences"], NOW)
    if not state:
        raise RuntimeError("no conference programme could be read")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(state, indent=1))
    return out

def deadlines():
    import venues
    return venues.deadlines(get, item, CFG["deadlines"], NOW)

TUTORIAL = re.compile(r"\b(tutorials?|guide|introduction to|explained|from scratch|primer|hands-on|course|lecture)\b", re.I)

def blogs():
    """RSS and Atom feeds of blogs worth following."""
    out, failed, atom = [], [], "{http://www.w3.org/2005/Atom}"
    for f in CFG["feeds"]:
        try:
            root = ET.fromstring(get(f["url"], tries=2))
        except Exception as e:
            failed.append(f"{f['name']} ({type(e).__name__})")
            continue
        for e in (root.findall(".//item") or root.findall(f".//{atom}entry"))[:25]:
            g = lambda *names: next((v for v in (e.findtext(n) for n in names) if v), "")
            link = g("link").strip()
            if not link:
                links = e.findall(atom + "link")
                link = next((l.get("href") for l in links if l.get("rel", "alternate") == "alternate"), "")
            raw = g("pubDate", atom + "published", atom + "updated")
            try:
                date = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except ValueError:
                from email.utils import parsedate_to_datetime
                try: date = parsedate_to_datetime(raw)
                except Exception: continue
            title, body = g("title", atom + "title"), clean(g("description", atom + "summary", atom + "content"))
            if not web(link) or not title:
                continue
            it = item("tutorial" if TUTORIAL.search(title) else "article", title, link, date.isoformat(), summary=short(body), text=body[:3000], by=f["name"])
            it["signals"]["followed"] = 1
            it["evidence"].append({"label": "Followed blog", "source": f["name"], "url": link})
            out.append(it)
    if failed:
        print("  feeds skipped:", ", ".join(failed))
    if len(failed) == len(CFG["feeds"]):
        raise RuntimeError("no blog feed could be read")
    return out

# Hacker News also votes for politics, business and product news. This page is for learning.
OFFTOPIC = re.compile(r"\b(senat\w+|congress|lawsuit|sue[sd]?|suing|court|judge|ban(?:s|ned)?|act\b(?=\W|$)|regulat\w+|govern\w+|president|minister|election|police|military|pentagon|cia|nsa|ipo|valuation|billion|stock|shares|layoffs?|fired|resign\w*|ceo|acqui\w+|settlement|copyright|whistleblow\w*|pricing|subscription|musk|altman|amodei|zuckerberg|trump|ask hn|show hn|upload your|sign up|join us|destroy|wants? to)\b", re.I)

def hacker_news(days=45, min_points=60):
    """Articles that many people read and voted for."""
    out, since = [], int((NOW - dt.timedelta(days=days)).timestamp())
    for q in CFG["hn_queries"]:
        args = urllib.parse.urlencode({"query": q, "tags": "story", "hitsPerPage": 50, "numericFilters": f"created_at_i>{since},points>{min_points}"})
        for h in json.loads(get("https://hn.algolia.com/api/v1/search?" + args)).get("hits", []):
            url = web(h.get("url"))
            host = urllib.parse.urlparse(url or "").netloc.removeprefix("www.")
            if not url or any(host == d or host.endswith("." + d) for d in CFG["hn_skip_domains"]):
                continue
            title, aid = h["title"], arxiv_id(url) if "arxiv.org" in host else None
            kind = "paper" if aid else "tutorial" if TUTORIAL.search(title) else "article"
            if OFFTOPIC.search(title):
                continue
            it = item(kind, title, f"https://arxiv.org/abs/{aid}" if aid else url, h["created_at"], summary="", by=host)
            it["signals"]["points"] = h["points"]
            it["evidence"].append({"label": f"{h['points']} points", "source": "Hacker News", "url": f"https://news.ycombinator.com/item?id={h['objectID']}"})
            out.append(it)
        time.sleep(0.5)
    return out

def citations(items):
    """Add Semantic Scholar citation counts to arXiv papers."""
    ids = {arxiv_id(i["url"]): i for i in items if i["kind"] == "paper" and "arxiv.org" in i["url"]}
    ids.pop(None, None)
    names, head = list(ids), {"Content-Type": "application/json"}
    if os.getenv("S2_API_KEY"):
        head["x-api-key"] = os.environ["S2_API_KEY"]
    for n in range(0, len(names), 100):
        batch = names[n:n + 100]
        rows = json.loads(get("https://api.semanticscholar.org/graph/v1/paper/batch?fields=citationCount,url",
                              json.dumps({"ids": ["ARXIV:" + i for i in batch]}).encode(), head))
        for aid, r in zip(batch, rows):
            if r and (r.get("citationCount") or 0) >= 3:
                it = ids[aid]
                it["signals"]["citations"] = r["citationCount"]
                it["evidence"] = [e for e in it["evidence"] if e["source"] != "Semantic Scholar"]
                it["evidence"].append({"label": f"{r['citationCount']} citations", "source": "Semantic Scholar", "url": web(r.get("url")) or it["url"]})
        time.sleep(2)

# ---------- merge ----------
def merge(groups):
    """One entry per work. Later groups refresh numbers; evidence accumulates."""
    seen, out = {}, []
    for it in (i for g in groups for i in g):
        keys = [k for k in (arxiv_id(it["url"]) if "arxiv.org" in it["url"] else None, key(it["title"]), it["url"].rstrip("/")) if k]
        old = next((seen[k] for k in keys if k in seen), None)
        if old is None:
            old = it
            out.append(it)
        else:
            top = max((old["signals"].get("venue"), it.get("signals", {}).get("venue")), key=lambda v: VENUE_W.get(v, 0))
            old["signals"].update(it.get("signals", {}))
            if top:
                old["signals"]["venue"] = top    # an award outranks the oral or spotlight it was also given
            for e in it.get("evidence", []):
                if any(x["label"] == e["label"] and x["url"] != e["url"] for x in old["evidence"]):
                    continue                     # the same reason from the same place, worded once
                old["evidence"] = [x for x in old["evidence"] if (x["source"], x["url"]) != (e["source"], e["url"])] + [e]
            for f in ("summary", "text", "by", "code", "venue", "seen", "project", "arxiv", "img", "tried", "tried3", "asked", "kw", "card", "nocard", "edition"):
                if it.get(f) and not old.get(f):
                    old[f] = it[f]
            if it.get("edition"):
                old["edition"], old["venue"] = it["edition"], it["venue"]
            if len(it.get("text") or "") > len(old.get("text") or ""):
                old["text"] = it["text"]         # the saved feed keeps only the start of an abstract
        for k in keys:
            seen[k] = old
    return out

# ---------- scoring ----------
def term_relevance(it):
    title, body = it["title"].lower(), (it.get("text") or it.get("summary") or "").lower() + " " + it.get("tags", "").lower()
    rel = {}
    for t in CFG["topics"]:
        s = 0
        for term, w in t["terms"].items():
            pat = r"(?<![a-z0-9])" + re.escape(term)
            s += w * (1.0 * bool(re.search(pat, title)) + 0.55 * min(2, len(re.findall(pat, body))) / 1.3)
        rel[t["id"]] = 1 - math.exp(-0.9 * s)
    return rel

def relevance(items):
    rels = [term_relevance(i) for i in items]
    try:
        from sentence_transformers import SentenceTransformer
        m = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        T = m.encode([t["about"] for t in CFG["topics"]], normalize_embeddings=True)
        X = m.encode([f"{i['title']}. {(i.get('text') or i.get('summary') or '')[:1200]}" for i in items], normalize_embeddings=True)
        S = X @ T.T
        A = m.encode(["A technical article explaining a machine learning method, experiment, benchmark or piece of engineering.",
                      "News or opinion about AI companies, politics, law, jobs, business or society."], normalize_embeddings=True)
        for i, x in zip(items, X):
            # only for Hacker News links: followed blogs and hand-picked items are trusted
            if i["kind"] == "article" and "points" in i["signals"] and not i["signals"].keys() & {"editor", "followed"} and "tags" not in i:
                tech, news = (float(v) for v in A @ x)
                i["offtopic"] = news > tech + 0.08
                if i["offtopic"]: print(f"  left out as news or opinion ({news - tech:.2f}): {i['title'][:80]}")
        for r, row in zip(rels, S):
            for t, c in zip(CFG["topics"], row):
                r[t["id"]] = 0.55 * r[t["id"]] + 0.45 * min(1, max(0, (float(c) - 0.15) / 0.4))
        print("  matching: terms + embeddings")
    except Exception as e:
        print(f"  matching: terms only ({type(e).__name__})")
    for i, r in zip(items, rels):
        i["rel"] = {k: round(v, 2) for k, v in r.items() if v >= 0.2}

VENUE_W = {"award": 0.92, "runner-up": 0.85, "oral": 0.72, "candidate": 0.8, "highlight": 0.6, "spotlight": 0.6, "selected": 0.45, "accepted": 0.4}

def quality(it):
    """Noisy-OR over independent evidence: signals add up, a missing one never hurts."""
    s = it["signals"]
    age = max(1, (NOW.date() - dt.date.fromisoformat(it["date"])).days) if it["date"] else 30
    sat = lambda x, half: x / (x + half)
    young = min(1, 0.35 + age / 5)               # a day-old paper has had little time to gather votes
    parts = [
        0.80 * sat(s.get("upvotes", 0), 45 * young),
        0.45 * sat(s.get("stars", 0), 1500),      # stars belong to the repo, which can predate the paper
        0.80 * sat(s.get("points", 0), 220),
        0.75 * sat(s.get("citations", 0) * 60 / max(60, age), 15),
        VENUE_W.get(s.get("venue"), 0),
        0.45 * bool(s.get("followed")),
        0.50 * bool(s.get("editor")),
    ]
    q = 1 - math.prod(1 - p for p in parts)
    return round(max(0.12, q), 3)

def prune(items, wanted=(), editions=()):
    """Drop old and off-topic items; keep unproven arXiv papers only when they match closely."""
    keep, quota, skip = [], {}, set(CFG["exclude_arxiv"])
    for it in sorted(items, key=lambda i: -(max(i["rel"].values(), default=0) * (0.35 + 0.65 * i["quality"]))):
        best = max(it["rel"], key=it["rel"].get, default=None)
        if not it["date"] or arxiv_id(it["url"]) in skip:
            continue
        if it["kind"] != "paper" and (it.pop("offtopic", False) or ("points" in it["signals"] and OFFTOPIC.search(it["title"]))):
            continue
        if it["kind"] == "workshop":
            today = NOW.date().isoformat()
            if it.get("ends", "9999") < today or (it.get("general") and it["due"] < today):
                continue
            if it.get("auto"):                    # listed by a conference: only the ones that match a topic well
                if best is None or it["rel"][best] < 0.5 or quota.get(("workshop", best), 0) >= 4: continue
                quota[("workshop", best)] = quota.get(("workshop", best), 0) + 1
            keep.append(it)
            continue
        if it.get("edition"):                     # conference papers stay while their edition is the newest of its conference
            if it["edition"] not in editions and arxiv_id(it["url"]) not in wanted: continue
        elif (NOW.date() - dt.date.fromisoformat(it["date"])).days > KEEP_DAYS[it["kind"]] and not it["signals"].get("editor"):
            continue
        if arxiv_id(it["url"]) in wanted:         # part of a trending topic
            keep.append(it)
            continue
        if best is None or it["rel"][best] < 0.35:
            continue
        proven = it["quality"] > 0.2 or it["signals"].get("editor")
        slot = (best, proven, it["kind"], it.get("edition"))
        quota[slot] = quota.get(slot, 0) + 1
        if quota[slot] <= (6 if it.get("edition") else 24 if proven else 6) and (proven or it["rel"][best] >= 0.6):
            keep.append(it)
    return keep

def trends(items):
    """What this week's voted papers are about, found from the papers themselves (see trending.py)."""
    week = ([], [])
    for i in items:
        if "upvotes" in i["signals"] and i.get("seen") and arxiv_id(i["url"]):
            n = (NOW.date() - dt.date.fromisoformat(i["seen"])).days // 7
            if n in (0, 1):
                week[n].append({"id": arxiv_id(i["url"]), "title": i["title"], "text": i.get("text"), "kw": i.get("kw"), "votes": i["signals"]["upvotes"]})
    try:
        import trending
        return trending.find(*week)
    except Exception as e:
        print(f"  trends skipped: {type(e).__name__}: {e}")
        return []

INTERNAL = ("signals", "tried", "tried3", "asked", "nocard", "seen", "tags", "auto", "project")

def lean(feed):
    """page.json: the same feed without what only the collector needs, so it loads quickly on a phone."""
    items = []
    for i in feed["items"]:
        n = {k: v for k, v in i.items() if k not in INTERNAL and v not in ("", None)}
        if i.get("img", {}).get("type") == "post" and i.get("project"): n["project"] = i["project"]
        n["rel"] = {k: v for k, v in i["rel"].items() if v >= 0.3} or i["rel"]
        n["text"] = i.get("text", "")[:260]
        if n.get("card"): n.pop("summary", None)
        n["evidence"] = i["evidence"][:1] if len(i["evidence"]) < 2 else i["evidence"]
        items.append(n)
    OUT.with_name("page.json").write_text(json.dumps({**feed, "items": items}, ensure_ascii=False, separators=(",", ":")))

def main():
    offline = "--offline" in sys.argv
    curated = json.loads((HERE / "curated.json").read_text())
    for c in curated:
        c.setdefault("signals", {}); c.setdefault("evidence", [])
    groups = [curated]
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    whole = OUT.with_name("abstracts.json")      # whole abstracts, which the page loads when someone opens one
    whole = json.loads(whole.read_text()) if whole.exists() else {}
    for i in old.get("items", []):
        if len(whole.get(i.get("id"), "")) > len(i.get("text") or ""): i["text"] = whole[i["id"]]
    if old.get("items") and not offline:
        groups.append(old["items"])
    status = {}
    if not offline:
        for name, fn in {"Hugging Face": hf_daily, "arXiv": arxiv, "Conferences": conferences, "Deadlines": deadlines, "Blogs": blogs, "Hacker News": hacker_news}.items():
            try:
                got = fn()
                groups.insert(1, got) if name == "Deadlines" else groups.append(got); status[name] = len(got)
            except Exception as e:
                status[name] = None
                print(f"  {name} failed: {type(e).__name__}: {e}")
            print(f"{name}: {status[name]}")
        if not any(status.values()):
            sys.exit("Every source failed. The previous feed was left as it is.")
    items = merge(groups)
    if not offline:
        try: citations(items); status["Semantic Scholar"] = 1
        except Exception as e: status["Semantic Scholar"] = None; print(f"  citations skipped: {type(e).__name__} {getattr(e, 'code', '')}")
    relevance(items)
    for i in items:
        i["quality"] = quality(i)
    hot = trends(items) or old.get("hot", [])
    for t in hot: print(f"  trending: {t['name']} {t['share']}% ({t['change']:+}), {len(t['papers'])} papers")
    in_hot = {p for t in hot for p in t["papers"]}
    curated_titles = {key(c["title"]) for c in curated}
    for i in items:                              # entries saved by earlier versions opened with background
        if i["kind"] == "paper" and key(i["title"]) not in curated_titles and i.get("text") and i.get("summary", "")[:50] == i["text"][:50]:
            i["summary"] = gist(i["text"])
    editions = OUT.with_name("editions.json")
    items = prune(items, in_hot, json.loads(editions.read_text()) if editions.exists() else ())
    for i in items:
        i.pop("kw", None)
        i["id"] = arxiv_id(i["url"]) if "arxiv.org" in i["url"] else key(i["title"])[:40]
    if not offline:
        import cards, figures
        figures.abstracts(items, get, key, gist)
        try: complete(items)
        except Exception as e: print(f"  abstracts not completed: {type(e).__name__} {getattr(e, 'code', '')}")
        writing = cards.start(items, [p for n in range(5) for t in hot for p in t["papers"][n:n + 1]])
        figures.attach(items, get, key, arxiv_id, NOW.date().isoformat(), CFG["first_topics"], [p for n in range(5) for t in hot for p in t["papers"][n:n + 1]])
        if writing: writing.join()
    OUT.parent.mkdir(exist_ok=True)
    OUT.with_name("abstracts.json").write_text(json.dumps({i["id"]: i["text"] for i in items if i["kind"] == "paper" and i.get("text")}, ensure_ascii=False, indent=0))
    for i in items:
        i["text"] = i.get("text", "")[:TEXT]
    feed = {"updated": NOW.isoformat(timespec="minutes"), "status": status, "hot": hot,
            "areas": CFG["areas"], "topics": [{k: t[k] for k in ("id", "name", "area", "about")} for t in CFG["topics"]], "items": items}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(feed, ensure_ascii=False, indent=1))
    lean(feed)
    print(f"Wrote {len(items)} items to {OUT.name}")

if __name__ == "__main__":
    main()
