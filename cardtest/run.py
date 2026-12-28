import json,sys,time,re,urllib.request as u
name=sys.argv[1]
def post(d):
    r=u.Request("http://127.0.0.1:8080/v1/chat/completions",json.dumps(d).encode(),{"Content-Type":"application/json"});return json.loads(u.urlopen(r,timeout=600).read())
for _ in range(150):
    try:
        if u.urlopen("http://127.0.0.1:8080/health",timeout=5).status==200:break
    except Exception: time.sleep(4)
SYS="""You summarise AI research abstracts for researchers skimming the news. Use only what the abstract says. Write plain, direct sentences with no hype and no opening like "This paper". Keep technical terms that matter. If the abstract doesn't say something, don't guess.
Return JSON with:
tldr: what is new and why it matters, at most 25 words.
problem: what was hard, missing or broken before this work, at most 25 words. Do not mention the paper's own method here.
solution: what the authors do, concretely, at most 30 words. Name the method if it has a name."""
S={"type":"object","properties":{k:{"type":"string"} for k in("tldr","problem","solution")},"required":["tldr","problem","solution"]}
P=json.load(open("cardtest/papers.json"));out=[]
for p in P:
    try: p["text"]=json.loads(u.urlopen(f"https://huggingface.co/api/papers/{p['arxiv']}",timeout=30).read())["summary"]
    except Exception as e: print("abstract",e)
    t=time.time()
    r=post({"messages":[{"role":"system","content":SYS},{"role":"user","content":f"Title: {p['title']}\n\nAbstract: {p['text']}"}],"temperature":0.2,"max_tokens":400,"response_format":{"type":"json_schema","json_schema":{"name":"card","schema":S}},"chat_template_kwargs":{"enable_thinking":False}})
    try: c=json.loads(r["choices"][0]["message"]["content"])
    except Exception as e: c={"error":str(r)[:300]}
    out.append({**p,"card":c,"seconds":round(time.time()-t,1)});print(out[-1]["seconds"],p["title"][:50],c,flush=True)
json.dump(out,open(f"cardtest/out-{name}.json","w"),ensure_ascii=False,indent=1)
