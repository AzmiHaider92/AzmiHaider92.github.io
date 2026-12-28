import json,urllib.request as u,collections,re
def get(x,n=None):
    try:
        with u.urlopen(u.Request(x,headers={"User-Agent":"paperpluck/1.0 (personal research feed)"}),timeout=60) as r: return r.read()
    except Exception as e: return f"{type(e).__name__} {getattr(e,'code','')}"
H={"neurips":"neurips.cc","iclr":"iclr.cc","icml":"icml.cc","cvpr":"cvpr.thecvf.com","iccv":"iccv.thecvf.com","eccv":"eccv.ecva.net","aistats":"virtual.aistats.org","wacv":"wacv.thecvf.com"}
for c,h in H.items():
    print("robots",h,repr((get(f"https://{h}/robots.txt") if isinstance(get(f"https://{h}/robots.txt"),str) else get(f"https://{h}/robots.txt").decode()[:300])))
    for y in(2025,2026,2027):
        b=get(f"https://{h}/static/virtual/data/{c}-{y}-orals-posters.json")
        if isinstance(b,str): print(c,y,b); continue
        try:R=json.loads(b)["results"]
        except Exception as e: print(c,y,"bad",b[:80]); continue
        L=lambda r:next((w for w in("oral","spotlight","highlight","award") if w in f"{r.get('decision')} {r.get('eventtype')}".lower()),None)
        S=[r for r in R if L(r)]
        print("##",c,y,len(R),collections.Counter(str(r.get('decision')) for r in R).most_common(8),collections.Counter(str(r.get('eventtype')) for r in R).most_common(5),"level",collections.Counter(L(r) for r in R),"abs",sum(bool(r.get('abstract')) for r in S),"purl",sum(bool(r.get('paper_url')) for r in S))
        if S: print({k:str(v)[:110] for k,v in S[0].items()})
for x in("https://openaccess.thecvf.com/robots.txt","https://openaccess.thecvf.com/CVPR2026","https://openaccess.thecvf.com/CVPR2026?day=all","https://openaccess.thecvf.com/ICCV2025?day=all","https://iclr.cc/Conferences/2027/Workshops","https://iclr.cc/virtual/2027/events/workshop","https://cvpr.thecvf.com/Conferences/2027/Workshops","https://cvpr.thecvf.com/Conferences/2027/workshop-list","https://icml.cc/Conferences/2027/Workshops","https://iclr.cc/Conferences/2026/Awards","https://iclr.cc/virtual/2026/awards_detail","https://cvpr.thecvf.com/virtual/2026/awards_detail","https://icml.cc/virtual/2026/awards_detail","https://neurips.cc/virtual/2026/awards_detail","https://api.github.com/repos/huggingface/ai-deadlines/contents/src/data/conferences","https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/conference/AI/iclr.yml"):
    b=get(x); print("\n==",x,b if isinstance(b,str) else (len(b),re.sub(r"\s+"," ",re.sub(r"<(script|style).*?</\1>|<[^>]+>"," ",b.decode("utf8","ignore"),flags=re.S))[:900]))
