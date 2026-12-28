"""Write the short card for each paper: TLDR, problem, solution.

A small open model (Gemma) runs inside the same free GitHub job that collects the papers, through a
local llama.cpp server. No paid service and no key. If the server isn't there, papers keep the
sentence taken from their abstract. It reads only the abstract, and an answer with a number that
the abstract doesn't contain, or a word for a result (increases, outperforms) that it doesn't use, is
thrown away.
"""
import json, os, re, threading, time, urllib.request

URL = "http://127.0.0.1:8080"
MINUTES = float(os.getenv("CARD_MINUTES") or 22)
FIELDS = {"tldr": 34, "problem": 34, "solution": 42}           # most words allowed in each
ASK = """You summarise AI research abstracts for researchers skimming the news. Use only what the abstract says. Write plain, direct sentences with no hype and no opening like "This paper". Keep technical terms that matter. If the abstract doesn't say something, don't guess. If the abstract asks a question, don't turn it into a claim. When you state a result, use the abstract's own words for its direction, such as lowers or increases.
Return JSON with:
tldr: the main result and why it matters, at most 25 words.
problem: what the abstract says was hard, missing or unknown before this work, at most 25 words. Do not mention the paper's own method. If the abstract names no problem, return an empty string and nothing else.
solution: how the method works, concretely, at most 30 words. Name the method if it has a name. Do not repeat the tldr."""
SCHEMA = {"type": "object", "properties": {k: {"type": "string"} for k in FIELDS}, "required": list(FIELDS)}

def call(path, data=None, timeout=300):
    r = urllib.request.Request(URL + path, json.dumps(data).encode() if data else None, {"Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=timeout) as f:
        return json.loads(f.read())

NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

# Small models sometimes flip a result or oversell it. These words count only if the source uses them too.
CLAIMS = re.compile(r"\b(increas|decreas|reduc|lower(?:s|ed|ing)\b|rais(?:e|es|ed|ing)\b|worsen|degrad|doubl|halv|significant|substantial|dramatic|outperform|surpass|state-of-the-art|best\b|first\b|guarantee|prove[sn]?\b|cause[sd]?\b|never\b|always\b|eliminat)", re.I)
STEM = {"lowers": "lower", "lowered": "lower", "lowering": "lower", "raise": "rais", "raises": "rais", "raised": "rais", "raising": "rais", "proves": "prov", "proven": "prov", "prove": "prov", "causes": "caus", "caused": "caus", "cause": "caus"}

FILLER = re.compile(r"\b(the|this) abstract\b|^(none|n/a|not (specified|stated|mentioned))\b", re.I)

# the model writes \times where JSON needs \\times, which would read as a tab and "imes"
BACKSLASH = re.compile(r'(?<!\\)\\(?!u[0-9a-fA-F]{4})(?=[a-zA-Z]{2})')
BROKEN = re.compile(r"[\x00-\x08\x0b\x0c]|\bimes\b|(?<![a-zA-Z])(?:rac|ext|extbf|extit|heta|ho|abla|eta)\b[{$ ]")

def checked(card, source):
    """The card if it holds up against its source, otherwise None."""
    if not isinstance(card, dict) or not all(isinstance(card.get(k), str) for k in FIELDS):
        return None
    if any(BROKEN.search(card[k]) for k in FIELDS):
        return None
    card = {k: re.sub(r"\s+", " ", card[k]).strip() for k in FIELDS}
    if FILLER.search(card["problem"]):
        card["problem"] = ""
    if not card["tldr"] or not card["solution"] or any(len(card[k].split()) > n for k, n in FIELDS.items()):
        return None
    known = set(NUMBER.findall(source))
    if any(n not in known for n in NUMBER.findall(" ".join(card.values()))):
        return None
    low = source.lower()
    if any(STEM.get(w.lower(), w.lower()) not in low for w in CLAIMS.findall(" ".join(card.values()))):
        return None
    return card

def ask(i, call=call):
    source = f"Title: {i['title']}\n\nAbstract: {i['text']}"
    for heat in (0.2, 0.5, 0.8):
        r = call("/v1/chat/completions", {"messages": [{"role": "system", "content": ASK}, {"role": "user", "content": source}],
                 "temperature": heat, "max_tokens": 400, "chat_template_kwargs": {"enable_thinking": False},
                 "response_format": {"type": "json_schema", "json_schema": {"name": "card", "schema": SCHEMA}}})
        try:
            card = checked(json.loads(BACKSLASH.sub(r"\\\\", r["choices"][0]["message"]["content"])), source)
        except (ValueError, KeyError, IndexError):
            card = None
        if card:
            return card

def order(items, hot=()):
    """Papers people are most likely to see come first: trending ones, then the best of each topic in turn."""
    todo = [i for i in items if i["kind"] == "paper" and len(i.get("text") or "") > 250 and len(i["text"]) != 500 and not i.get("card") and not i.get("nocard")]
    strength = lambda i, t: i["rel"].get(t, 0) * (0.35 + 0.65 * i["quality"])
    lists = [sorted((i for i in todo if bool(i.get("venue")) == v), key=lambda i: -strength(i, t)) for t in sorted({t for i in todo for t in i["rel"]}) for v in (True, False)]
    queue = [i for p in hot for i in todo if i["id"] == p] + [l[n] for n in range(10) for l in lists if n < len(l)] + sorted(todo, key=lambda i: -i["quality"])
    return list({id(i): i for i in queue}.values())

def write(queue, call=call, minutes=MINUTES, wait=300):
    stop, ready = time.time() + minutes * 60, time.time() + wait
    while True:
        try:
            call("/health", timeout=5); break
        except Exception as e:
            if time.time() >= ready:
                print(f"  cards skipped: the model isn't running ({type(e).__name__})"); return
            time.sleep(4)
    done = refused = 0
    for i in queue:
        if time.time() > stop:
            break
        try:
            card = ask(i, call)
        except Exception as e:
            print(f"  cards stopped: {type(e).__name__}"); break
        if card: i["card"] = card; done += 1
        else: i["nocard"] = 1; refused += 1
    print(f"  cards: {done} written, {refused} thrown away, {len(queue) - done - refused} left for next time")

def start(items, hot=()):
    """Runs beside the picture search, which mostly waits."""
    if not os.getenv("CARDS"):
        return None
    t = threading.Thread(target=write, args=(order(items, hot),)); t.start()
    return t
