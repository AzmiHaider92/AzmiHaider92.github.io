"""Conference papers and deadlines.

Papers come from the public pages of each conference's own site: its lists of orals, spotlights,
highlights and awards. Pages that robots.txt closes to robots are not read. Only the newest year that
has papers is used, so a conference with nothing for this year shows last year's, and next year's
takes over by itself. An edition is read again once a week.
Deadlines come from the open list at github.com/ccfddl/ccf-deadlines (MIT).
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
        m = re.search(r'<a [^>]*?href="(/virtual/\d+/[^"]*?(?:oral|poster)/\d+)"[^>]*>(.*?)</a>', row, re.S)
        name = re.search(r"<td[^>]*>\s*<div[^>]*>(.*?)</div>", row, re.S)
        if not m or not name or re.search(r"test of time|longuet|mark everingham|koenderink|young|thesis", text(name[1]), re.I):
            continue
        who = re.search(r">([^<>]*(?:⋅|&middot;|·)[^<>]*)<", row)
        about = re.search(r"</summary>\s*<div[^>]*>(.*?)</div>", row, re.S)
        out.append((m[1], text(m[2]), text(who[1]) if who else "", text(about[1]) if about else "", text(name[1])))
    return out

def edition(get, host, year):
    """Every highlighted paper of one year: title -> details, with the strongest distinction kept."""
    base, found, rank = f"https://{host}", {}, ["spotlight", "highlight", "oral", "candidate", "runner-up", "award"]
    def add(path, title, who, about, level, label):
        k = re.sub(r"[^a-z0-9]", "", title.lower())
        p = found.setdefault(k, {"title": title, "url": base + path, "by": ", ".join(re.split(r"\s*[⋅·]\s*", who)[:3]), "text": "", "level": level, "label": label})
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
            if have: break                         # the newest year that has papers is enough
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
        if not 0 < (dt.date(year, c["month"], 15) - now.date()).days <= 200: continue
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
    out, today, home = [], now.date().isoformat(), "https://github.com/ccfddl/ccf-deadlines"
    for n in names:
        try:
            rows = yaml.safe_load(get(f"https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/conference/{n}.yml", tries=2))
        except Exception as e:
            print(f"  deadline {n}: {type(e).__name__} {getattr(e, 'code', '')}"); continue
        best = None
        for r in rows or []:
            for c in r.get("confs") or []:
                for t in c.get("timeline") or []:
                    for k, label in (("abstract_deadline", "Abstracts due"), ("deadline", "Papers due")):
                        day = str(t.get(k) or "")[:10]
                        if re.match(r"20\d\d-\d\d-\d\d$", day) and day >= today and re.match(r"https?://", str(c.get("link"))) and (not best or day < best[0]):
                            best = (day, label, r, c)
        if best:
            day, label, r, c = best
            title = re.sub("^ACM ", "", str(r["title"]))
            it = make("workshop", f"{title} {c['year']}", c["link"], today, summary=str(r.get("description") or ""), text="", venue="Conference", general=1, by="",
                      place=str(c.get("place") or ""), due=day, dueNote=label, when=str(c.get("date") or ""), ends=f"{c['year']}-12-31")
            it["evidence"].append({"label": "Deadline", "source": "CCF Deadlines", "url": home})
            out.append(it)
        time.sleep(0.3)
    return out
