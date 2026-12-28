"""Conference papers and deadlines.

Papers come from the public pages of each conference's own site: its lists of orals, spotlights,
highlights and awards. Pages that robots.txt closes to robots are not read. The two newest editions
that have papers are used, so a conference that hasn't published this year's still shows last year's,
and next year's appears by itself. An edition is read again once a week.
Deadlines come from the open list at github.com/huggingface/ai-deadlines (MIT).
"""
import datetime as dt, html, json, re, time, urllib.parse, urllib.robotparser

LISTS = re.compile(r"/events/[\w-]*(oral|spotlight|highlight|awardcandidate)[\w-]*$", re.I)
AWARD = re.compile(r"best|outstanding|award|honou?rable|runner", re.I)
LEVEL = {"oral": "Oral", "spotlight": "Spotlight", "highlight": "Highlight", "candidate": "Award candidate"}
_rules = {}

def text(s):
    return re.sub(r"\s+", " ", html.unescape(html.unescape(re.sub(r"<[^>]+>", " ", s or "")))).strip()

def page(get, url):
    host = urllib.parse.urlparse(url).netloc
    if host not in _rules:
        r = urllib.robotparser.RobotFileParser()
        r.parse(get(f"https://{host}/robots.txt", tries=2).decode("utf8", "ignore").splitlines())
        _rules[host] = r
    if not _rules[host].can_fetch("paperpluck", url):
        raise PermissionError(url)
    time.sleep(3)
    return get(url, tries=2).decode("utf8", "ignore")

def cards(source, kind="oral|poster|spotlight|highlight"):
    """Papers on an /events/ page: (path, title, authors, abstract)."""
    out = []
    for part in re.split(r'<div class="event-card\b', source)[1:]:
        m = re.search(r'<h3[^>]*event-title[^>]*>\s*<a href="(/virtual/\d+/[^"]*?(?:%s)/\d+)"[^>]*>(.*?)</a>' % kind, part, re.S | re.I)
        if not m:
            continue
        who = re.search(r'event-speakers"[^>]*>(.*?)</div>', part, re.S)
        about = re.search(r'event-abstract"[^>]*>(.*?)(?:<a [^>]*(?:show-more|view-details)|$)', part, re.S)
        site = re.search(r"""href=['"](https?://[^'"]+)""", part)
        out.append((m[1], text(m[2]), text(who[1]) if who else "", re.sub(r"^Abstract:?\s+", "", text(about[1])) if about else "", site and html.unescape(site[1])))
    return out

def awards(source):
    """Papers on an awards page: (path, title, authors, abstract, award)."""
    out = []
    for row in re.split(r"<tr\b", source)[1:]:
        m = re.search(r'<a href="(/virtual/\d+/[^"]*?(?:oral|poster)/\d+)"[^>]*>(.*?)</a>', row, re.S)
        name = re.search(r"<td[^>]*>\s*<div[^>]*>(.*?)</div>", row, re.S)
        if not m or not name or re.search(r"test of time|longuet|mark everingham|koenderink|young|thesis", text(name[1]), re.I):
            continue
        who = re.search(r">([^<>]*⋅[^<>]*)<", row)
        about = re.search(r"</summary>\s*<div[^>]*>(.*?)</div>", row, re.S)
        out.append((m[1], text(m[2]), text(who[1]) if who else "", text(about[1]) if about else "", text(name[1])))
    return out

def edition(get, host, year):
    """Every highlighted paper of one year: title -> details, with the strongest distinction kept."""
    base, found, rank = f"https://{host}", {}, ["spotlight", "highlight", "oral", "candidate", "runner-up", "award"]
    def add(path, title, who, about, level, label):
        k = re.sub(r"[^a-z0-9]", "", title.lower())
        p = found.setdefault(k, {"title": title, "url": base + path, "by": ", ".join(re.split(r"\s*⋅\s*", who)[:3]), "text": "", "level": level, "label": label})
        whole = lambda s: (not s.endswith("…"), len(s))
        if whole(about) > whole(p["text"]): p["text"] = about
        if rank.index(level) > rank.index(p["level"]): p["level"], p["label"], p["url"] = level, label, base + path
    try:
        front = page(get, f"{base}/virtual/{year}/awards_detail")
    except Exception:
        return {}
    home = page(get, f"{base}/virtual/{year}/index.html")
    links = {l for l in re.findall(r'href="(/virtual/%d/[\w./-]+)"' % year, front + home) if LISTS.search(l)} | {f"/virtual/{year}/events/oral"}
    places = set(re.findall(r"/virtual/%d/loc/([\w-]+)" % year, front + home))
    links |= {re.sub(r"/loc/[\w-]+/", f"/loc/{p}/", l) for l in links for p in places}
    links = {l.replace("/events/Oral", "/events/oral") for l in links}
    for path, title, who, about, name in awards(front):
        level = "highlight" if re.search("highlight", name, re.I) else "candidate" if re.search("candidate|finalist", name, re.I) else "runner-up" if re.search("honou?rable|runner", name, re.I) else "award" if AWARD.search(name) else None
        if level: add(path, title, who, about, level, name if level in ("award", "runner-up") else LEVEL[level])
    for l in sorted(links):
        level = re.sub("award", "", LISTS.search(l)[1].lower())
        try:
            for path, title, who, about, _ in cards(page(get, base + l)):
                add(path, title, who, about, level, LEVEL[level])
        except Exception as e:
            print(f"    {l}: {type(e).__name__} {getattr(e, 'code', '')}")
    return found

def papers(get, make, gist, cfg, state, now):
    """New or re-read editions as items. `state` remembers what was read and is updated in place."""
    out = []
    for c in cfg:
        have = []
        for year in range(now.year + 1, now.year - 2, -1):
            name = f"{c['name']} {year}"
            old = state.get(name)
            if len(have) == 2: break
            if old and (now.date() - dt.date.fromisoformat(old["read"])).days < 7:
                have.append(name); continue
            try:
                got = edition(get, c["host"], year)
            except Exception as e:
                print(f"  {name}: {type(e).__name__} {getattr(e, 'code', '')}"); got = {}
            if len(got) < 5:
                if old: have.append(name)
                continue
            have.append(name); state[name] = {"read": now.date().isoformat(), "papers": len(got)}
            print(f"  {name}: {len(got)} papers, {sum(len(p['text']) > 250 for p in got.values())} with an abstract")
            for p in got.values():
                it = make("paper", p["title"], p["url"], f"{year}-{c['month']:02}-15", summary=gist(p["text"]), text=p["text"], venue=name, edition=name, precision="month", by=p["by"])
                it["signals"]["venue"] = p["level"]
                it["evidence"].append({"label": f"{p['label']}, {name}", "source": name, "url": p["url"]})
                out.append(it)
        for name in [n for n in state if n.startswith(c["name"] + " ") and n not in have]:
            del state[name]
    return out

def workshops(get, make, short, cfg, now):
    """Workshops of the coming editions, once a conference lists them."""
    out = []
    for c in cfg:
        year = now.year + (now.month > c["month"])
        if (dt.date(year, c["month"], 15) - now.date()).days > 200: continue
        try:
            got = cards(page(get, f"https://{c['host']}/virtual/{year}/events/workshop"), "workshop")
        except Exception:
            continue
        for path, title, who, about, site in got:
            if site and c["host"] in site: site = None
            it = make("workshop", title, site or f"https://{c['host']}{path}", now.date().isoformat(), summary=short(about, 180), text=about, venue=f"{c['name']} {year}", place="", auto=1, ends=f"{year}-{c['month']:02}-28",
                      when=dt.date(year, c["month"], 1).strftime("%B %Y"), by="")
            it["evidence"].append({"label": f"Workshop at {c['name']} {year}", "source": c["host"], "url": f"https://{c['host']}{path}"})
            out.append(it)
    return out

def deadlines(get, make, names, now):
    """The next submission date of each conference."""
    import yaml
    out, today = [], now.date().isoformat()
    for n in names:
        try:
            rows = yaml.safe_load(get(f"https://raw.githubusercontent.com/huggingface/ai-deadlines/main/src/data/conferences/{n}.yml", tries=2))
        except Exception as e:
            print(f"  deadline {n}: {type(e).__name__}"); continue
        for r in rows or []:
            ds = [(str(d.get("date"))[:10], d["type"]) for d in r.get("deadlines") or [] if d.get("type") in ("submission", "paper", "abstract")]
            if not ds and r.get("deadline"): ds = [(str(r["deadline"])[:10], "submission")]
            ds = sorted(d for d in ds if today <= d[0] < "2100")
            if not ds or not re.match(r"https?://", str(r.get("link"))): continue
            it = make("workshop", f"{r['title']} {r['year']}", r["link"], today, summary=str(r.get("full_name") or ""), text="", venue="Conference", general=1, by="",
                      place=str(r.get("city") or ""), due=ds[0][0], dueNote="Abstracts due" if ds[0][1] == "abstract" else "Papers due", when=str(r.get("date") or ""), ends=str(r.get("end") or ds[0][0])[:10])
            it["evidence"].append({"label": "Deadline", "source": "AI Deadlines", "url": "https://github.com/huggingface/ai-deadlines"})
            out.append(it); break
    return out
