import re,time,urllib.request as u
def get(x):
    with u.urlopen(u.Request(x,headers={"User-Agent":"paperpluck/1.0 (personal research feed)"}),timeout=90) as r: return r.read().decode("utf8","ignore")
for h in("cvpr.thecvf.com","iccv.thecvf.com"):
    b=get(f"https://{h}/virtual/2025/awards_detail");m=[x.start() for x in re.finditer(r"/virtual/2025/poster/\d+",b)]
    print(h,"trs",b.count("<tr"),len(m),"<<<",re.sub(r"\s+"," ",b[m[0]-900:m[0]+300]),">>> <<<",re.sub(r"\s+"," ",b[m[200]-700:m[200]+1700]),">>>");time.sleep(3)
    print(sorted(set(re.findall(r'href="(/virtual/2025/[\w./-]*(?:vents|wards)[\w./-]*)"',b))))
