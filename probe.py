import re,time,urllib.request as u,urllib.robotparser as rp,urllib.parse as up
def get(x):
    try:
        with u.urlopen(u.Request(x,headers={"User-Agent":"paperpluck/1.0 (personal research feed)"}),timeout=60) as r: return r.read().decode("utf8","ignore")
    except Exception as e: return f"!{type(e).__name__} {getattr(e,'code','')} {str(e)[:60]}"
R={}
def ok(x):
    h=up.urlparse(x).netloc
    if h not in R:
        t=get(f"https://{h}/robots.txt");R[h]=rp.RobotFileParser();R[h].parse([] if t[0:1]=="!" else t.splitlines());print("robots",h,repr(t[:160]))
    return R[h].can_fetch("paperpluck",x)
L="""https://jmlr.org/tmlr/papers/
https://jmlr.org/tmlr/papers/index.html
https://jmlr.org/tmlr/
https://www.auai.org/uai2026/accepted_papers
https://www.auai.org/uai2026/
https://www.auai.org/uai2026/oral_slides
https://www.auai.org/uai2025/accepted_papers
https://proceedings.mlr.press/
https://3dvconf.github.io/2026/
https://3dvconf.github.io/2026/accepted-papers/
https://3dvconf.github.io/2026/program/
https://3dvconf.github.io/2026/awards/
https://3dvconf.github.io/2027/
https://s2026.siggraph.org/
https://s2026.siggraph.org/program/technical-papers/
https://s2026.siggraph.org/full-program/
https://www.siggraph.org/siggraph-2026-technical-papers-best-papers-honorable-mentions-and-test-of-time/
https://blog.siggraph.org/2026/06/siggraph-2026-technical-papers-awards-best-papers-honorable-mentions-and-test-of-time.html/
https://asia.siggraph.org/2026/
https://asia.siggraph.org/2026/program/technical-papers/
https://www.realtimerendering.com/kesen/sig2026.html
https://www.realtimerendering.com/kesen/siga2026.html
https://kesen.realtimerendering.com/sig2026.html
https://kesen.realtimerendering.com/siga2026.html
https://history.siggraph.org/conference/siggraph-2026/""".split()
for x in L:
    if not ok(x): print("\n==",x,"NOT ALLOWED");continue
    b=get(x);time.sleep(2)
    if b[:1]=="!": print("\n==",x,b);continue
    t=re.sub(r"\s+"," ",re.sub(r"<(script|style).*?</\1>|<[^>]+>"," ",b,flags=re.S))
    print("\n==",x,len(b),{k:len(re.findall(k,b,re.I)) for k in("abstract","oral","best paper","honorable","featured cert","outstanding cert","journal.to.conference","arxiv.org/abs","openreview.net/forum")})
    print("LINKS",[l for l in dict.fromkeys(re.findall(r'href="([^"]+)"',b)) if re.search(r"paper|accept|oral|award|program|v3\d\d",l,re.I)][:14])
    print("TEXT",t[:250]); m=re.search(r"honorable|featured cert|\boral\b|best paper|<h3|<dt|abstract",b[3000:],re.I)
    if m: p=3000+m.start();print("RAW",re.sub(r"\s+"," ",b[max(0,p-700):p+1100]))
