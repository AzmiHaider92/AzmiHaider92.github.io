"""Runs the whole collector against sample API responses. No network needed: python test_collect.py"""
import datetime as dt, json, tempfile
from pathlib import Path
import collect as c

today = c.NOW.isoformat()
HF = [{"paper": {"id": "2612.00001", "title": "Neural fields via flow matching", "summary": "We learn implicit neural representations. It works well.", "upvotes": 80, "publishedAt": today, "githubRepo": "javascript:alert(1)", "githubStars": 10, "authors": [{"name": "A B"}]}}]
AX = f"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom"><entry><id>http://arxiv.org/abs/2612.00001v2</id><published>{today}</published><title>Neural fields via flow  matching</title><summary>x</summary><author><name>A B</name></author><arxiv:comment>Accepted to CVPR 2027 (oral)</arxiv:comment></entry>
<entry><id>http://arxiv.org/abs/2612.00002v1</id><published>{today}</published><title>Grain yield statistics</title><summary>Nothing relevant.</summary></entry></feed>"""
Y = c.NOW.year
def event(n, title, about, kind="oral", site=""):
    return f'''<div class="event-card touchup-date" id="event-{n}"><h3 class="event-title"> <a href="/virtual/{Y}/{kind}/{n}">{title}</a> </h3><div class="event-speakers"> C D ⋅ E F ⋅ G H ⋅ I J </div>{site}<div class="event-abstract"> <div>{about}</div> <a href="#" class="show-more-btn">Show more</a></div><a href="/virtual/{Y}/{kind}/{n}" class="view-details-link">x</a></div>'''
ORALS = event(1, "Amortized Bayesian posterior nets", "Inference is slow. In this paper, we introduce fast amortized inference for posteriors.") + "".join(event(n, f"Diffusion model number {n}", "We propose flow matching for image generation &amp;amp; editing.") for n in range(2, 7))
AWARDS = f'''<a href="/virtual/{Y}/events/oral">Orals</a><tr><td> <div>Best Paper</div> </td><td><a class="small-title" href="/virtual/{Y}/poster/77">Diffusion model number 3</a><div> C D &middot; E F </div><summary>Abstract</summary> <div>We propose flow …</div></td></tr>
<tr><td><div>Test of Time Award</div></td><td><a href="/virtual/{Y}/poster/78">Old diffusion model</a></td></tr>'''
DL = f"- title: ICML\n  description: Conf\n  confs:\n  - year: {Y + 1}\n    link: https://icml.cc\n    timeline:\n    - abstract_deadline: '{Y + 1}-01-20 23:59:59'\n      deadline: '{Y + 1}-01-28 23:59:59'\n    date: July\n    place: Seoul\n"
RSS = f"""<rss><channel><item><title>A tutorial on diffusion models</title><link>https://blog.example/t</link><pubDate>{c.NOW.strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate><description>&lt;b&gt;Hi&lt;/b&gt;</description></item></channel></rss>"""
ATOM = f"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>LLM reasoning notes</title><link rel="self" href="https://x.example/self"/><link href="https://x.example/a"/><published>{today}</published></entry></feed>"""
HN = {"hits": [{"title": "Diffusion model intuition", "url": "https://p.example/d", "points": 300, "created_at": today, "objectID": "1"}, {"title": "LLM", "url": "https://www.nytimes.com/a", "points": 900, "created_at": today, "objectID": "2"}, {"title": "Senator sues over LLM pricing", "url": "https://p.example/s", "points": 900, "created_at": today, "objectID": "3"}]}

import io
from PIL import Image, ImageDraw
import figures
def png(w, h):
    im = Image.new("RGB", (w, h), "white"); ImageDraw.Draw(im).rectangle((20, 20, w - 20, h - 20), fill="red")
    b = io.BytesIO(); im.save(b, "PNG"); return b.getvalue()
PAGE = """<a>License: CC BY 4.0</a><img class="ltx_graphics" src="2612.00001v1/x1.png" width="60" height="400"><figcaption class="ltx_caption">A legend</figcaption>
<img class="ltx_graphics" src="2612.00001v1/x2.png" width="600" height="300"><figcaption class="ltx_caption">Overview of our method</figcaption>"""

def fake(url, data=None, headers=None, tries=4):
    if "daily_papers" in url: return json.dumps(HF).encode()
    if "export.arxiv" in url: return AX.encode()
    assert "/static/" not in url, "a page closed to robots was read"
    if url.startswith("https://neurips.cc/"):
        if url.endswith("robots.txt"): return b"User-agent: *\nDisallow: /static"
        if f"/{Y}/events/oral" in url: return ORALS.encode()
        if f"/{Y}/awards_detail" in url: return AWARDS.encode()
        if f"/{Y}/index" in url: return b""
    if "ccf-deadlines" in url and "icml" in url: return DL.encode()
    if "algolia" in url: return json.dumps(HN).encode()
    if "semanticscholar" in url: return json.dumps([{"citationCount": 30, "url": "https://s2.example"} for _ in json.loads(data)["ids"]]).encode()
    if "sander" in url: return RSS.encode()
    if "lilian" in url: return ATOM.encode()
    if "papers/search" in url: return json.dumps([{"paper": {"id": "2612.00009", "title": "No abstract here", "summary": "Background first. We propose a thing that helps with it."}}]).encode()
    if url.endswith("robots.txt"): return b"User-agent: *\nDisallow: /private"
    if url.endswith("/html/2612.00001"): return PAGE.encode()
    if url.endswith("/html/2612.00001v1/x2.png"): return png(900, 500)
    if url == "https://p.example/d": return b'<meta property="og:image" content="/card.png">'
    if url == "https://p.example/card.png": return png(1200, 630)
    raise TimeoutError(url)

c.get, c.time.sleep = fake, lambda s: None
figures.IMG = Path(tempfile.mkdtemp()) / "img"
c.OUT = Path(tempfile.mkdtemp()) / "data" / "feed.json"
import sys; sys.argv = ["collect.py"]
c.main(); c.main()                                   # twice: the second run merges with the first
feed = json.loads(c.OUT.read_text())
by = {i["title"]: i for i in feed["items"]}
assert len(by) == len(feed["items"]), "duplicates"
p = by["Neural fields via flow matching"]
assert p["signals"] == {"upvotes": 80, "stars": 10, "venue": "oral", "citations": 30}, p["signals"]
assert {e["source"] for e in p["evidence"]} == {"Hugging Face", "authors' note on arXiv", "Semantic Scholar"} and len(p["evidence"]) == 3
assert not p.get("code"), "unsafe link kept"
assert p["rel"]["rendering"] > .6 and p["rel"]["genmodels"] > .6 and p["quality"] > .85
assert "Grain yield statistics" not in by and "LLM" not in by
assert by["A tutorial on diffusion models"]["kind"] == "tutorial" and by["A tutorial on diffusion models"]["summary"] == "Hi"
assert by["LLM reasoning notes"]["url"] == "https://x.example/a"
assert by["Diffusion model intuition"]["signals"]["points"] == 300
n = by["Amortized Bayesian posterior nets"]
assert n["summary"] == "We introduce fast amortized inference for posteriors." and n["url"].endswith(f"/virtual/{Y}/oral/1") and n["by"] == "C D, E F, G H" and n["edition"] == f"NeurIPS {Y}", n
b = by["Diffusion model number 3"]
assert b["signals"]["venue"] == "award" and b["evidence"][0]["label"] == f"Best Paper, NeurIPS {Y}" and b["text"] == "We propose flow matching for image generation & editing.", b
assert by[f"ICML {Y + 1}"]["due"] == f"{Y + 1}-01-20" and "Old diffusion model" not in by
assert "Senator sues over LLM pricing" not in by
assert {e["label"] for e in p["evidence"]} >= {"Oral, CVPR 2027"}
before = c.OUT.read_text()
c.get = lambda *a, **k: (_ for _ in ()).throw(TimeoutError())
try: c.main(); raise AssertionError("should stop")
except SystemExit: pass
assert c.OUT.read_text() == before, "a failed run must keep the old feed"
assert p["img"]["type"] == "figure" and p["img"]["licence"] == "CC BY 4.0" and (figures.IMG / "2612.00001.webp").exists()
assert by["Diffusion model intuition"]["img"]["src"] == "https://p.example/card.png"
figures._robots.clear(); PAGE_OK = PAGE; PAGE = PAGE.replace("CC BY 4.0", "arXiv.org perpetual non-exclusive license")
assert figures.paper_figure(fake, "2612.00001") is None, "figure taken without a licence"
m = c.merge([[{"title": "T", "url": "u", "signals": {"venue": "award"}, "evidence": []}], [{"title": "T", "url": "u", "signals": {"venue": "oral"}, "evidence": []}]])
assert len(m) == 1 and m[0]["signals"]["venue"] == "award"
z = [{"kind": "paper", "title": "No abstract here", "quality": .5}]
figures.abstracts(z, fake, c.key, c.gist)
assert z[0]["summary"] == "We propose a thing that helps with it." and z[0]["arxiv"] == "2612.00009"
figures._robots.clear()
LINKS = '<a href="https://arxiv.org/x">arXiv</a>License: arXiv.org perpetual<a href="https://other.github.io/x">[3]</a><a href="http://mine.example/city">our <b>website</b></a>'
w = {"title": "x"}
assert figures.paper_figure(lambda u, **k: b"" if "robots" in u else LINKS.encode(), "2612.00001", w) is None and w["project"] == "https://mine.example/city", w
import cards
SRC = "It is 3.5x faster on 12 tasks."
good = {"tldr": "Runs 3.5x faster.", "problem": "", "solution": "Skips steps."}
assert cards.checked(good, SRC) == good
assert cards.checked({**good, "tldr": "Runs 4x faster."}, SRC) is None, "made-up number kept"
assert cards.checked({**good, "tldr": "word " * 60}, SRC) is None and cards.checked({"tldr": "x"}, SRC) is None
assert cards.checked({**good, "solution": "It increases error."}, SRC) is None, "a result the abstract doesn't state"
assert cards.checked({**good, "solution": "It lowers error."}, SRC + " It lowers error.")
assert cards.checked({**good, "problem": "The abstract does not specify a problem."}, SRC)["problem"] == ""
paper = lambda n, **k: {"id": n, "kind": "paper", "title": n, "text": SRC * 10, "rel": {"cv": .9}, "quality": .5, **k}
q = [paper("a"), paper("b"), paper("c", card=good), paper("d", kind="article"), paper("e", text="")]
assert [i["id"] for i in cards.order(q, ["b"])] == ["b", "a"]
def model(path, data=None, timeout=0):
    bad = data and "Title: a" in data["messages"][1]["content"]
    return {"choices": [{"message": {"content": "not json" if bad else json.dumps(good)}}]}
cards.write(cards.order(q, ["b"]), model, 1)
assert q[1]["card"] == good and "card" not in q[0] and q[0]["nocard"]
assert json.loads(cards.BACKSLASH.sub(r"\\\\", r'{"a": "$62\times$ and \"x\" \u00e9"}'))["a"] == '$62\\times$ and "x" é'
assert cards.checked({**good, "solution": "Uses 12\times less."}, SRC) is None
page = json.loads(c.OUT.with_name("page.json").read_text())
assert len(page["items"]) == len(feed["items"]) and all("signals" not in i for i in page["items"])
long = c.merge([[{"title": "T", "url": "u", "signals": {}, "evidence": [], "text": "short"}], [{"title": "T", "url": "u", "signals": {}, "evidence": [], "text": "the whole abstract"}]])
assert long[0]["text"] == "the whole abstract"
asked = []
def flaky(url, *a, **k):                             # arXiv refuses some questions the first time
    asked.append(url)
    if asked.count(url) == 1 and len(set(asked)) % 3: raise TimeoutError()
    return AX.encode()
c.get = lambda url, *a, **k: AX.replace("<summary>x</summary>", "<summary>" + "whole abstract " * 90 + "</summary>").encode()
half = [{"kind": "paper", "url": "https://arxiv.org/abs/2612.00001", "text": "y" * c.TEXT}, {"kind": "paper", "url": "https://arxiv.org/abs/2612.00002", "text": "fine"}]
c.complete(half)
assert len(half[0]["text"]) > 1000 and half[1]["text"] == "fine"
assert json.loads(c.OUT.with_name("abstracts.json").read_text())["2612.00001"]
c.get = flaky
assert len(c.arxiv()) == 2 * len(c.CFG["topics"]), "papers lost when arXiv refuses some questions"
assert {t["area"] for t in c.CFG["topics"]} == {a["id"] for a in c.CFG["areas"]} and len({t["id"] for t in c.CFG["topics"]}) == len(c.CFG["topics"])
print("All checks passed")
