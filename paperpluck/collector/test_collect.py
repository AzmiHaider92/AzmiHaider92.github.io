"""Runs the whole collector against sample API responses. No network needed: python test_collect.py"""
import datetime as dt, json, tempfile
from pathlib import Path
import collect as c

today = c.NOW.isoformat()
HF = [{"paper": {"id": "2612.00001", "title": "Neural fields via flow matching", "summary": "We learn implicit neural representations. It works well.", "upvotes": 80, "publishedAt": today, "githubRepo": "javascript:alert(1)", "githubStars": 10, "authors": [{"name": "A B"}]}}]
AX = f"""<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom"><entry><id>http://arxiv.org/abs/2612.00001v2</id><published>{today}</published><title>Neural fields via flow  matching</title><summary>x</summary><author><name>A B</name></author><arxiv:comment>Accepted to CVPR 2027 (oral)</arxiv:comment></entry>
<entry><id>http://arxiv.org/abs/2612.00002v1</id><published>{today}</published><title>Grain yield statistics</title><summary>Nothing relevant.</summary></entry></feed>"""
OR = {"notes": [{"id": "abc", "pdate": int(c.NOW.timestamp() * 1000), "content": {"title": {"value": "Amortized Bayesian posterior nets"}, "abstract": {"value": "Fast amortized inference."}, "authors": {"value": ["C D"]}}}]}
RSS = f"""<rss><channel><item><title>A tutorial on diffusion models</title><link>https://blog.example/t</link><pubDate>{c.NOW.strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate><description>&lt;b&gt;Hi&lt;/b&gt;</description></item></channel></rss>"""
ATOM = f"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>LLM reasoning notes</title><link rel="self" href="https://x.example/self"/><link href="https://x.example/a"/><published>{today}</published></entry></feed>"""
HN = {"hits": [{"title": "Diffusion model intuition", "url": "https://p.example/d", "points": 300, "created_at": today, "objectID": "1"}, {"title": "LLM", "url": "https://www.nytimes.com/a", "points": 900, "created_at": today, "objectID": "2"}]}

def fake(url, data=None, headers=None, tries=4):
    if "daily_papers" in url: return json.dumps(HF).encode()
    if "export.arxiv" in url: return AX.encode()
    if "openreview" in url: return json.dumps(OR if "oral" in url else {"notes": []}).encode()
    if "algolia" in url: return json.dumps(HN).encode()
    if "semanticscholar" in url: return json.dumps([{"citationCount": 30, "url": "https://s2.example"} for _ in json.loads(data)["ids"]]).encode()
    if "sander" in url: return RSS.encode()
    if "lilian" in url: return ATOM.encode()
    raise TimeoutError(url)

c.get, c.time.sleep = fake, lambda s: None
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
assert p["rel"]["fields"] > .6 and p["rel"]["diffusion"] > .6 and p["quality"] > .85
assert "Grain yield statistics" not in by and "LLM" not in by
assert by["A tutorial on diffusion models"]["kind"] == "tutorial" and by["A tutorial on diffusion models"]["summary"] == "Hi"
assert by["LLM reasoning notes"]["url"] == "https://x.example/a"
assert by["Diffusion model intuition"]["signals"]["points"] == 300
assert "Amortized Bayesian posterior nets" in by
before = c.OUT.read_text()
c.get = lambda *a, **k: (_ for _ in ()).throw(TimeoutError())
try: c.main(); raise AssertionError("should stop")
except SystemExit: pass
assert c.OUT.read_text() == before, "a failed run must keep the old feed"
print("All checks passed")
