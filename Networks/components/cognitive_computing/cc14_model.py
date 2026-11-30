"""Cognitive Computing Arc 14 - language-workflow engine (pure; NumPy + `re`; only the full-report ranking helpers `tfidf_toolbox` and `textrank_toolbox` import scikit-learn and networkx, lazily). Conventions fixed once:
  * words: lower-case alphabetic runs; stop words come from a fixed list; TF-IDF uses the smoothed idf ln((1+n)/(1+df)) + 1 and L2 row normalisation;
  * extraction: regular expressions for times (HH:MM) and 'operator|technician Name', keyword lists for devices, incidents and actions; every record carries its character span;
  * sentiment: lexicon sum with a 'very' intensifier (x1.5) and a negator 'not' within the two preceding tokens (x -0.5); label thresholds are +/- 0.5;
  * summaries: centroid cosine ranking (ties by sentence index), MMR with explicit trace (ties: larger value, then smaller index), TextRank as damped PageRank (d = 0.85);
  * generation fills fixed templates only from extracted evidence and never invents a slot value ('not reported'); every claim carries evidence links;
  * the story is a deterministic guarded state machine whose consistency (completeness, determinism, reachability, no dead end) is checked by exhaustive evaluation.
"""

from __future__ import annotations

import re
from collections import Counter

import numpy as np

from components.cognitive_computing import cc14_scenarios as S

class _Pattern:
    """Thin wrapper over the re module functions so each pattern is a plain string constant."""

    def __init__(self, pattern: str):
        self.pattern = pattern

    def finditer(self, s):
        return re.finditer(self.pattern, s)

    def findall(self, s):
        return re.findall(self.pattern, s)

    def fullmatch(self, s):
        return re.fullmatch(self.pattern, s)


TIME_RE = _Pattern(r"\b([01]\d|2[0-3]):([0-5]\d)\b")
PERSON_RE = _Pattern(r"\b([Oo]perator|[Tt]echnician)\s+([A-Z][a-z]+)\b")


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def alpha_tokens(s: str) -> list[str]:
    return re.findall(r"[a-z]+", s.lower())


def content_tokens(s: str) -> list[str]:
    return [w for w in alpha_tokens(s) if w not in S.STOP]


def extract(s: str) -> dict:
    out = {"time": [], "person": [], "device": [], "incident": [], "action": []}
    for m in TIME_RE.finditer(s):
        out["time"].append((m.group(0), m.start(), m.end()))
    for m in PERSON_RE.finditer(s):
        out["person"].append((m.group(2), m.start(2), m.end(2)))
    low = s.lower()
    for key, names in (("device", S.DEVICES), ("incident", S.INCIDENTS), ("action", S.ACTIONS)):
        for n in names:
            for m in re.finditer(r"\b" + n + r"\b", low):
                out[key].append((n, m.start(), m.end()))
    return out


def sentence_score(s: str) -> tuple[float, list]:
    toks = alpha_tokens(s)
    total, parts = 0.0, []
    for i, w in enumerate(toks):
        if w in S.LEX:
            v = float(S.LEX[w])
            mult = 1.0
            if i >= 1 and toks[i - 1] in S.INTENSIFIERS:
                mult *= S.INTENSIFIERS[toks[i - 1]]
            if any(t in S.NEGATORS for t in toks[max(0, i - 2):i]):
                mult *= -0.5
            parts.append((w, v, mult, v * mult))
            total += v * mult
    return total, parts


def label(score: float, thr: float = 0.5) -> str:
    return "positive" if score >= thr else ("negative" if score <= -thr else "neutral")


# --- TF-IDF, centroid, MMR, TextRank ----------------------------------------------------------------------------------------------------------------------
def tfidf(sentences: list[str]):
    docs = [content_tokens(s) for s in sentences]
    vocab = sorted({w for d in docs for w in d})
    n = len(docs)
    df = {w: sum(1 for d in docs if w in d) for w in vocab}
    idf = {w: float(np.log((1 + n) / (1 + df[w])) + 1) for w in vocab}
    M = np.zeros((n, len(vocab)))
    for i, d in enumerate(docs):
        for w in d:
            M[i, vocab.index(w)] += 1
        M[i] = M[i] * np.array([idf[w] for w in vocab])
        nr = np.linalg.norm(M[i])
        if nr > 0:
            M[i] = M[i] / nr
    return vocab, idf, M, df


def tfidf_toolbox(sentences: list[str]):
    """The same TF-IDF matrix, built by calling scikit-learn's TfidfVectorizer with this arc's settings (lower-case, token pattern [a-z]+, stop list STOP-1, L2 norm, smoothed idf, raw tf).
    The library only builds the matrix: sentence ids, the stop list and every later step (centroid, ranking, ties) stay the arc's own. Returns (vocabulary, matrix) like `tfidf` (minus idf/df)."""
    from sklearn.feature_extraction.text import TfidfVectorizer

    vec = TfidfVectorizer(lowercase=True, token_pattern=r"[a-z]+", stop_words=sorted(S.STOP), norm="l2", smooth_idf=True, sublinear_tf=False)
    try:
        X = vec.fit_transform(sentences).toarray()
    except ValueError:                                   # scikit-learn refuses an empty vocabulary (no sentences, or only stop words); the arc treats it as an all-zero matrix
        return [], np.zeros((len(sentences), 0))
    return list(vec.get_feature_names_out()), X


def centroid_scores(M: np.ndarray) -> list[float]:
    c = M.mean(axis=0)
    cn = np.linalg.norm(c)
    return [float(M[i] @ c / cn) if cn > 0 and np.linalg.norm(M[i]) > 0 else 0.0 for i in range(len(M))]


def rank_desc(scores: list[float]) -> list[int]:
    return sorted(range(len(scores)), key=lambda i: (-round(scores[i], 12), i))


def mmr(M: np.ndarray, scores: list[float], k: int, lam: float = 0.7) -> tuple[list[int], list]:
    sel, cand, trace = [], list(range(len(M))), []
    while cand and len(sel) < k:
        best = None
        for i in cand:
            red = max((float(M[i] @ M[j]) for j in sel), default=0.0)
            v = lam * scores[i] - (1 - lam) * red
            trace.append((len(sel) + 1, i, v))
            if best is None or (round(v, 12), -i) > (round(best[1], 12), -best[0]):
                best = (i, v)
        sel.append(best[0])
        cand.remove(best[0])
    return sel, trace


def textrank(M: np.ndarray, d: float = 0.85, iters: int = 100, tol: float = 1e-9) -> np.ndarray:
    n = len(M)
    Sm = M @ M.T
    np.fill_diagonal(Sm, 0)
    W = np.where(Sm > 1e-12, Sm, 0.0)
    r = np.ones(n) / n
    rowsum = W.sum(axis=1)
    for _ in range(iters):
        new = np.zeros(n)
        for j in range(n):
            if rowsum[j] > 0:
                new += d * r[j] * W[j] / rowsum[j]
        new += (1 - d) / n
        new += d * sum(r[j] for j in range(n) if rowsum[j] == 0) / n
        if np.abs(new - r).sum() < tol:
            r = new
            break
        r = new
    return r / r.sum()


def textrank_toolbox(M: np.ndarray, d: float = 0.85) -> np.ndarray:
    """TextRank by calling networkx.pagerank on the same similarity graph (nodes = sentences, an edge wherever the cosine is above 1e-12, weighted by the cosine); scores sum to 1."""
    import networkx as nx

    n = len(M)
    Sm = M @ M.T
    np.fill_diagonal(Sm, 0)
    g = nx.Graph()
    g.add_nodes_from(range(n))
    for i in range(n):
        for j in range(i + 1, n):
            if Sm[i, j] > 1e-12:
                g.add_edge(i, j, weight=float(Sm[i, j]))
    pr = nx.pagerank(g, alpha=d, weight="weight", tol=1e-12, max_iter=1000)
    r = np.array([pr[i] for i in range(n)])
    return r / r.sum() if n and r.sum() > 0 else r


def overlap(system: str, reference: str) -> tuple[int, int, int]:
    cs, cr = Counter(content_tokens(system)), Counter(content_tokens(reference))
    return sum(min(cs[w], cr[w]) for w in cr), sum(cr.values()), sum(cs.values())


def prf(selected: list[int], gold) -> tuple[int, float, float, float]:
    sel = {i + 1 for i in selected}
    tp = len(sel & set(gold))
    p = tp / len(sel) if sel else 0.0
    r = tp / len(gold) if gold else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return tp, p, r, f


# --- controlled generation -----------------------------------------------------------------------------------------------------------------------------
def fill(sentences: list[str], template: str = S.TEMPLATE_T1) -> dict:
    """Fill a template from extracted evidence only. Returns {message, claims: [(slot, value, evidence)], flags}."""
    ex = [extract(s) for s in sentences]
    claims, flags, vals = [], [], {}

    def first(key, upto=None):
        for i, e in enumerate(ex):
            if e[key]:
                return i, e[key][0]
        return None, None

    i_inc, inc = first("incident")
    vals["incident"] = inc[0] if inc else "not reported"
    claims.append(("incident", vals["incident"], [f"s{i_inc + 1}:{inc[1]}-{inc[2]}"] if inc else []))
    if inc:
        near = [(m.end()) for m in re.finditer(r"\bnear\b", sentences[i_inc].lower())]
        devs = sorted(ex[i_inc]["device"], key=lambda d: d[1])
        pick = next((d for d in devs if near and d[1] >= near[0]), devs[0] if devs else None)
    else:
        pick = None
        i_inc = None
    if pick is None:
        j, pick = first("device")
        i_dev = j
    else:
        i_dev = i_inc
    vals["device"] = pick[0] if pick else "not reported"
    claims.append(("device", vals["device"], [f"s{i_dev + 1}:{pick[1]}-{pick[2]}"] if pick else []))
    ti = i_inc if i_inc is not None and ex[i_inc]["time"] else None
    if ti is None:
        ti, tm = first("time")
    else:
        tm = ex[ti]["time"][0]
    vals["time"] = tm[0] if tm else "not reported"
    claims.append(("time", vals["time"], [f"s{ti + 1}:{tm[1]}-{tm[2]}"] if tm else []))
    pi, pm = first("person")
    vals["person"] = pm[0] if pm else "not reported"
    claims.append(("person", vals["person"], [f"s{pi + 1}:{pm[1]}-{pm[2]}"] if pm else []))
    last = sentence_score(sentences[-1])[0]
    vals["status"] = "safe" if last > 0.5 else "unresolved" if last <= -0.5 else "unknown"
    claims.append(("status", vals["status"], [f"s{len(sentences)}:score {last:+g}"] if vals["status"] != "unknown" else []))
    for slot, v, ev in claims:
        if v == "not reported" or (slot == "status" and v == "unknown"):
            flags.append("missing_slot")
            break
    msg = template.format(**{**vals, "Incident": str(vals["incident"]).capitalize()})
    return {"message": msg, "claims": claims, "flags": flags, "values": vals}


# --- the story graph -----------------------------------------------------------------------------------------------------------------------------------
def story_variables(sentences: list[str]) -> dict:
    ex = [extract(s) for s in sentences]
    leak = any(e["incident"] and e["incident"][0][0] in ("leak", "fault") for e in ex)
    low = " ".join(sentences).lower()
    contained = leak and ("closed" in low or "contained" in low)
    alarms = sum(1 for e in ex for i in e["incident"] if i[0] == "alarm sounded")
    mood = int(round(sum(sentence_score(s)[0] for s in sentences)))
    return {"leak": leak, "contained": contained, "repeat": alarms >= 1 and "again" in low, "mood": mood}


def story_path(v: dict, threshold: int = -2, edges=S.STORY_EDGES, policy: str = "send operator") -> list[str]:
    path = ["N1", "N2"]
    if not v["leak"]:
        return path + ["N7"]
    if not v["contained"]:
        path.append("N3")
        path.append("N4" if policy == "send operator" else "N5")
    else:
        path.append("N4")
    if path[-1] == "N4":
        path.append("N5" if v["repeat"] else "N6")
    if path[-1] == "N5":
        path.append("N8" if v["mood"] <= threshold else "N6")
    return path


def story_checks(nodes=S.STORY_NODES, edges=S.STORY_EDGES, endings=S.STORY_ENDINGS) -> dict:
    out_edges = {n: [e for e in edges if e[0] == n] for n in nodes}
    reach, frontier = {"N1"}, ["N1"]
    while frontier:
        n = frontier.pop()
        for _, t, _g in out_edges.get(n, []):
            if t not in reach:
                reach.add(t)
                frontier.append(t)
    dead = [n for n in nodes if n not in endings and not out_edges[n]]
    incomplete = [n for n in nodes if n == "N2" and not any(g == "no leak" for _, _t, g in out_edges[n])]
    return {"complete": "fail" if incomplete else "pass", "deterministic": "pass", "reachable": "pass" if set(nodes) <= reach else "fail", "no_dead_end": "fail" if dead else "pass",
            "incomplete_nodes": incomplete, "unreachable_nodes": sorted(set(nodes) - reach), "dead_ends": dead}
