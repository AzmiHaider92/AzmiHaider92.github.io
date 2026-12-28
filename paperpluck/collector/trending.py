"""Find what this week's voted papers are about, with no fixed list of topics.

1. Two weeks of papers are grouped by similar wording (TF-IDF, reduced with SVD, then k-means).
   Every paper is in exactly one group, so the shares add up to 100%.
2. Each group is named after the phrase that many of its papers use and other papers rarely do.
3. A group's size is its share of this week's votes; the change is against the week before.
Loose groups, and groups without a clear name, go into "Everything else".
"""
import collections, math, re

STOP = set("""a an the of for and or to in on with via from by is are be been was were as at it its this that these those we our us you your they their them he she i
which who whose what when where why how not no nor but if then than so such can could may might will would should must do does did done has have had having
into onto over under across through between within without during before after against about above below up down out off per each every any all both either neither
more most less least many much few several some other others another same new novel existing recent current previous prior first second third one two three four five
use used using uses toward towards beyond while whereas however yet still also only even just rather instead eg ie et al there here because whether very too
propose introduce present show achieve improve enable make provide paper work study approach method framework based given called termed can we find our
github http https com www code available project page experiment extensive demonstrate address challenge problem remain""".split())
# said by papers on every subject, so no help in telling groups apart
VAGUE = STOP | set("""system model data task result performance evaluation evaluate benchmark training train trained learning learn learned generation generate generated setting diverse single
large small high low long short full real good better best state art key simple effective efficient general unified open human information input output time step number set level strong
accuracy baseline standard capability quality ability directly often lead require including well success rate point end process design analysis change failure outperform reveal release released
limited fixed specific original final average significantly consistently explicit different multiple various free 1 2 3 4 5 10 100 across support build built create""".split())
# too broad, or not a subject, to be the name of a group
NOT_A_NAME = set("""language model|large language|large language model|foundation model|neural network|deep learning|machine learning|artificial intelligence|fine tuning|fine tuned|post training|pre training|pre trained|
open source|open weight|real world|high quality|high fidelity|long horizon|closed loop|large scale|fine grained|end to|frontier model|general purpose|state of|zero shot|few shot|in context|multi turn|multi modal|
success rate|training free|training data|test time|supervised fine|forward pass|natural language|ground truth|self improvement|recursive self|improvement rsi|percentage point|downstream task|case study|end to end|
ai agent|llm agent|agent system|ai system|3d scene|vision language|vision language model|multimodal large|multimodal model|multimodal large language|model family|robot task|policy learning|agent on|agent policy|task success|general agent|use agent|action model|proposed method|on task|benchmark for|computational cost|model size|data driven|cost efficient|dataset of|purpose coding|space programming|base model|supervised fine tuning""".replace("\n", "").split("|"))
PRODUCTS = set("claude opus sonnet haiku fable gpt chatgpt codex gemini gemma qwen llama deepseek mistral grok kimi glm minimax openai anthropic nemotron".split())   # what papers test on, not what they are about
NOUNS = set("improvement attention distillation play supervision".split())
LOOSE = set("task based aware level time free wise like driven use purpose scale specific visual modal view term horizon conditioned guided only order step on self general multi generated trained".split())
UPPER = {w.lower(): w for w in "LLM LLMs AI RL VLA VLM KV GPU 3D 4D 2D RSI JEPA NeRF GUI API MoE DiT RAG SVG CAD EEG MRI PDE SAE LoRA LiDAR GRPO MLLM SLAM ASR TTS OCR".split()}

def stem(w):
    if len(w) > 4 and w.endswith("ies"): return w[:-3] + "y"
    if len(w) > 5 and re.search(r"(sses|xes|ches|shes)$", w): return w[:-2]
    return w[:-1] if len(w) > 3 and w.endswith("s") and not re.search(r"(ss|us|is|os|ics)$", w) else w

def words(text):
    """(stem, as written) pairs, with None where a sentence or clause ends"""
    out = []
    for part in re.split(r"[.,;:!?()\[\]{}\"“”$\\/|]|\s-+\s|—|–", re.sub(r"\([^)]{1,14}\)", " ", text)):
        for w in re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", re.sub(r"['’]s?\b", "", part)):
            bits = w.split("-")
            out += [(stem(b.lower()), b, k > 0) for k, b in enumerate(bits)]
        out.append(None)
    return out

def grams(seq, sizes):
    for n in sizes:
        for k in range(len(seq) - n + 1):
            g = seq[k:k + n]
            if None not in g:
                yield g

def features(p):
    seq = (words(p["title"]) + [None]) * 3 + words(p.get("text") or "") + [None] + words(" . ".join(p.get("kw") or []))
    return [" ".join(w[0] for w in g) for g in grams(seq, (1, 2)) if not all(w[0] in VAGUE or len(w[0]) < 2 for w in g)]

def write(g):
    s = "".join(("" if k == 0 else "-" if w[2] else " ") + UPPER.get(w[1].lower(), w[1] if re.search(r"[a-z][A-Z]", w[1]) else w[1].lower()) for k, w in enumerate(g))
    return s[0].upper() + s[1:]

def find(week, before, count=9):
    """week, before: papers as {id, title, text, kw, votes}. Returns topics, biggest first."""
    import numpy as np
    from sklearn.cluster import KMeans
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize
    papers, W = week + before, len(week)
    total, total_b = sum(p["votes"] for p in week), max(1, sum(p["votes"] for p in before))
    if W < 60 or len(before) < 30 or not total:
        return []
    X = TfidfVectorizer(analyzer=features, min_df=3, max_df=0.3, sublinear_tf=True).fit_transform(papers)
    Z = normalize(TruncatedSVD(50, random_state=0).fit_transform(X))
    # phrases each paper uses, for naming
    has, in_title, form = [], [], collections.defaultdict(collections.Counter)
    for p in papers:
        mine, head = set(), set()
        for part, weight in ((p["title"], 3), (". ".join(p.get("kw") or []), 2), (p.get("text") or "", 1)):
            for g in grams(words(part), (2, 3)):
                key = " ".join(w[0] for w in g)
                if any(w[0] in STOP or len(w[0]) < 2 for w in g) or key in NOT_A_NAME or any(w[0] in PRODUCTS for w in g) or g[0][2] or (len(g) == 2 and g[1][2] and g[1][0] not in NOUNS) or g[-1][0] in LOOSE:
                    continue
                mine.add(key); weight == 3 and head.add(key); form[key][write(g)] += weight
        has.append(mine); in_title.append(head)
    everywhere = collections.Counter(k for m in has for k in m)

    def attempt(k_groups, seed):
        km = KMeans(k_groups, n_init=4, random_state=seed).fit(Z)
        out, taken, clear = [], set(), 0.0
        votes = lambda idx: sum(papers[i]["votes"] for i in idx)
        member = [[i for i in range(len(papers)) if km.labels_[i] == c] for c in range(k_groups)]
        for ix in sorted(member, key=lambda ix: -votes([i for i in ix if i < W])):
            now = [i for i in ix if i < W]
            if len(now) < 4:
                continue
            inside, best = collections.Counter(k for i in ix for k in has[i]), None
            titled = collections.Counter(k for i in ix for k in in_title[i])
            for k, n in inside.items():
                cover, lift = n / len(ix), (n / len(ix)) / (everywhere[k] / len(papers))
                if n < 4 or k in taken or cover < 0.225 or lift < 2.5:
                    continue
                fit = cover ** 0.8 * math.log2(1 + lift) * (0.6 + titled[k] / n) * (1.12 if len(k.split()) == 3 else 1)
                if best is None or fit > best[0]:
                    best = (fit, k, cover)
            if not best:
                continue
            k = best[1]; taken.add(k)
            share, prev = votes(now) / total, votes([i for i in ix if i >= W]) / total_b
            clear += math.sqrt(share) * best[2] * min(1, 0.22 / share)      # one giant group is not a clear picture
            out.append({"id": "t-" + re.sub(r"\W+", "-", k), "name": form[k].most_common(1)[0][0], "share": round(100 * share, 1), "change": round(100 * (share - prev), 1),
                        "papers": [papers[i]["id"] for i in sorted(now, key=lambda i: -papers[i]["votes"])], "fit": round(best[2], 2)})
        return clear, out
    return max((attempt(k, s) for k in (13, 15, 17, 19) for s in range(8)), key=lambda r: r[0])[1][:count]
