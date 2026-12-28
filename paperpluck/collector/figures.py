"""Find a real picture for each item.

Papers    a figure from the arXiv HTML version, only under a Creative Commons licence that
          allows adapted copies. It is resized, stored in ../img and credited on the page.
Others    the preview image (og:image) that a page offers for links to it. It is linked, not copied.
Nothing is taken from pages whose robots.txt says no.
"""
import html, io, json, os, re, time, urllib.parse, urllib.robotparser
from pathlib import Path

IMG = Path(__file__).parent.parent / "img"
MINUTES = float(os.getenv("PICTURE_MINUTES") or 24)           # time per run. arXiv asks for a long gap between requests, so pictures fill in over several runs
AGENT = "paper-pluck"
_robots, _last = {}, {}

def polite(get, url):
    """Fetch a page if robots.txt allows it, leaving a gap between requests to one site."""
    host = urllib.parse.urlparse(url).netloc
    if host not in _robots:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(get(f"https://{host}/robots.txt", tries=1).decode("utf8", "ignore").splitlines())
        except Exception:
            rp.parse([])
        _robots[host] = rp
    rp = _robots[host]
    if not rp.can_fetch(AGENT, url):
        raise PermissionError(f"robots.txt of {host}")
    gap = min(15, max(3.0 if "arxiv" in host else 1.0, float(rp.crawl_delay(AGENT) or 0)))
    time.sleep(max(0, _last.get(host, 0) + gap - time.time()))
    _last[host] = time.time()
    return get(url, tries=2)

def open_image(data):
    from PIL import Image
    im = Image.open(io.BytesIO(data)); im.load()
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA"); bg = Image.new("RGBA", im.size, "white"); bg.alpha_composite(im); im = bg
    return im.convert("RGB")

def trim(im):
    from PIL import Image, ImageChops
    box = ImageChops.difference(im, Image.new("RGB", im.size, "white")).convert("L").point(lambda v: 255 * (v > 12)).getbbox()
    return im.crop(box) if box else None

GOOD = re.compile(r"overview|teaser|pipeline|framework|architecture|illustrat|qualitative|sample|example|visuali|we (?:introduce|present|propose)|our (?:method|approach|model)", re.I)
LICENCE = re.compile(r"License:\s*(CC[^<\n]{0,40})")

def project_link(page):
    """The paper's own project page, from the links near the top of its arXiv version."""
    top = page[:page.find("ltx_bibliography")] if "ltx_bibliography" in page else page
    links = [(html.unescape(u), re.sub(r"<[^>]+>|\s+", " ", t).strip()) for u, t in re.findall(r'<a[^>]+href="(https?://[^"#]+)[^"]*"[^>]*>(.*?)</a>', top[:160000], re.S)]
    links = [(u, t) for u, t in links if not re.search(r"arxiv\.org|doi\.org|github\.com|huggingface\.co|creativecommons|latexml|cornell|orcid", u)]
    named = [u for u, t in links if re.search(r"project|website|webpage|homepage", t, re.I)]
    return next(iter(named + [u for u, t in links if re.search(r"\.github\.io/?", u)][:1]), None)

def paper_figure(get, aid, i=None):
    page = polite(get, f"https://arxiv.org/html/{aid}").decode("utf8", "ignore")
    if i is not None and not i.get("project") and project_link(page):
        i["project"] = project_link(page).replace("http://", "https://")
    m = LICENCE.search(page)
    if not m or "ND" in m[1]:
        return None
    base = urllib.parse.urljoin(f"https://arxiv.org/html/{aid}", (re.search(r'<base[^>]+href="([^"]+)"', page) or [0, ""])[1])
    found = []
    for n, tag in enumerate(re.finditer(r"<img[^>]+>", page)):
        a = dict(re.findall(r'(\w+)="([^"]*)"', tag[0]))
        src = html.unescape(a.get("src", ""))
        if not re.search(r"\.(png|jpe?g|webp)$", src, re.I) or "ltx_graphics" not in a.get("class", ""):
            continue
        w, h = (float(a.get(k) or 0) for k in ("width", "height"))
        cap = re.search(r"ltx_caption[^>]*>(.*?)</figcaption>", page[tag.end():tag.end() + 9000], re.S)
        cap = re.sub(r"<[^>]+>|\s+", " ", cap[1]) if cap else ""
        ratio = w / h if w and h else 1.5
        score = -0.35 * len(found) + 1.2 * bool(GOOD.search(cap[:200])) + (1 if 1.15 <= ratio <= 3 else -2 if ratio > 4.5 or ratio < 0.6 else 0) - 2 * (0 < w < 220)
        found.append((score, urllib.parse.urljoin(base, src)))
        if len(found) == 8:
            break
    for score, src in sorted(found, reverse=True)[:2]:
        if score < -1:
            break
        im = trim(open_image(polite(get, src)))
        if not im or im.width < 380 or im.height < 160 or not 0.6 < im.width / im.height < 5:
            continue
        im.thumbnail((1000, 760))
        IMG.mkdir(exist_ok=True)
        im.save(IMG / f"{aid}.webp", quality=80, method=6)
        return {"src": f"img/{aid}.webp", "type": "figure", "licence": " ".join(m[1].split()), "w": im.width, "h": im.height}

def preview(get, url, post=True):
    page = polite(get, url)[:400000].decode("utf8", "ignore")
    for tag in re.findall(r"<meta[^>]+>", page):
        if re.search(r"""(property|name)=["'](og:image|twitter:image)(:url|:src)?["']""", tag):
            m = re.search(r"""content=["']([^"']+)""", tag)
            if m:
                src = urllib.parse.urljoin(url, html.unescape(m[1])).replace("http://", "https://")
                im = open_image(get(src, tries=1))
                if im.width >= 400 and 1.1 <= im.width / im.height <= 2.8:
                    return {"src": src, "type": "preview", "w": im.width, "h": im.height}
    if not post:
        return None
    # no preview offered: the first real picture in the post, linked from its own site and credited on the page
    start = max(0, page.find("<article"), page.find("<main"))
    for tag in re.findall(r"<img[^>]+>", page[start:])[:8]:
        m = re.search(r"""\s(?:data-)?src=["']([^"']+)""", tag)
        if not m or m[1].startswith("data:") or re.search(r"logo|avatar|icon|author|badge|profile|\.svg|\.gif", tag, re.I):
            continue
        src = urllib.parse.urljoin(url, html.unescape(m[1]))
        if not src.startswith("https://"):
            continue
        try:
            im = open_image(get(src, tries=1))
        except Exception:
            continue
        if im.width >= 450 and 1 <= im.width / im.height <= 3.2:
            return {"src": src, "type": "post", "w": im.width, "h": im.height}
    return None

def find_arxiv(get, title, key):
    rows = json.loads(get("https://huggingface.co/api/papers/search?" + urllib.parse.urlencode({"q": title[:200], "limit": 5}), tries=2))
    for r in rows:
        p = r.get("paper", r)
        if key(p.get("title") or "") == key(title):
            return p

def links(i, p):
    for field, name in (("project", "projectPage"), ("code", "githubRepo")):
        if not i.get(field) and re.match(r"https?://", p.get(name) or ""):
            i[field] = p[name]

def abstracts(items, get, key, gist, limit=200):
    """Conference lists often leave out abstracts. Hugging Face usually has the paper."""
    done = 0
    for i in sorted(items, key=lambda i: -i["quality"]):
        if i["kind"] != "paper" or i.get("summary") or i.get("asked") or done >= limit:
            continue
        done += 1; i["asked"] = 1
        try:
            p = find_arxiv(get, i["title"], key)
        except Exception:
            continue
        if p:
            i["arxiv"], i["text"] = p["id"], p.get("summary") or ""
            links(i, p)
            i["summary"] = gist(p.get("ai_summary") or i["text"])
        time.sleep(0.5)
    print(f"  abstracts filled in: {sum(bool(i.get('summary')) for i in items if i.get('asked'))} of {done} looked up")

def attach(items, get, key, arxiv_id, today, first=(), hot=()):
    """Look up pictures for the items people are most likely to see."""
    strength = lambda i, t: i["rel"].get(t, 0) * (0.35 + 0.65 * i["quality"])
    topics, stop = {t for i in items for t in i["rel"]}, time.time() + MINUTES * 60
    queue, seen = [i for i in items if i["kind"] in ("article", "tutorial")], set()
    def best(group, per, kinds=(True, False)):                        # the strongest papers of each topic in turn
        lists = [sorted((i for i in items if i["kind"] == "paper" and bool(i.get("venue")) == v), key=lambda i: -strength(i, t)) for t in sorted(group) for v in kinds]
        return [l[n] for n in range(per) for l in lists if n < len(l)]
    by_id = {arxiv_id(i["url"]): i for i in items if "arxiv.org" in i["url"]}
    queue += [by_id[p] for p in hot if p in by_id]
    queue += best(first, 5) + best(topics, 8, (True,)) + best(topics, 10)
    queue += sorted((i for i in items if i["kind"] == "paper"), key=lambda i: (not i.get("venue"), -i["quality"]))
    count = {"figure": 0, "preview": 0, "post": 0, "none": 0}; errors = {}
    for i in queue:
        if i["id"] in seen or i.get("img") or i.get("tried3"):
            continue
        if time.time() > stop:
            break
        seen.add(i["id"]); found = None
        def attempt(fn, *a):
            try:
                return fn(get, *a)
            except Exception as e:
                name = f"{type(e).__name__} {getattr(e, 'code', '') or (e if isinstance(e, PermissionError) else '')}".strip()
                errors[name] = errors.get(name, 0) + 1
        aid = arxiv_id(i["url"]) if "arxiv.org" in i["url"] else i.get("arxiv")
        if not aid and i["kind"] == "paper":
            aid = attempt(find_arxiv, i["title"], key)
            if aid:
                links(i, aid); aid = i["arxiv"] = aid["id"]
        if aid:
            found = attempt(paper_figure, aid, i)
        if not found and i.get("project"):
            found = attempt(preview, i["project"], False)
        if not found and i["kind"] != "paper" and "arxiv.org" not in i["url"]:
            found = attempt(preview, i["url"])
        i["tried"] = today; i["tried3"] = 1
        if found: i["img"] = found
        count[found["type"] if found else "none"] += 1
    used = {}                                    # one picture on several items is a site's logo, not a preview
    for i in items:
        if i.get("img"): used.setdefault(i["img"]["src"], []).append(i)
    for same in used.values():
        if len(same) > 1:
            for i in same: del i["img"]
    wanted = {i["img"]["src"].split("/")[-1] for i in items if i.get("img", {}).get("type") == "figure"}
    for f in IMG.glob("*.webp") if IMG.exists() else ():
        if f.name not in wanted: f.unlink()
    print(f"  pictures: {sum(bool(i.get('img')) for i in items)} in all; this run {count}, problems: {errors}")
