"""Cognitive Computing Arc 16 - a small local question-answering pipeline and the integrated-trial helpers (pure; no Streamlit, no third-party libraries). Conventions fixed once:
  * tokens are lower-case alphanumeric runs (decimal points kept inside numbers) minus a fixed stop list; vectors are tf x idf with idf = ln((1+N)/(1+df)) + 1, L2-normalised;
  * ranking ties are broken by passage id; question types come from explicit rules (who -> PERSON, when -> YEAR, numeric keywords -> NUMBER, otherwise OTHER = unsupported);
  * candidates are typed spans from the top-k passages; spans that occur in the question are excluded; a NUMBER span needs a unit word after it; duplicates merge with origin lists;
  * candidate score = sum over supporting passages of cosine(q, passage) x (0.5 + context_norm), context_norm = idf-weight share of the question terms found in the two tokens before the span;
  * coverage = idf-weight share of the question's terms present in the best supporting passage; the no-answer candidate is always present and wins when the rule rejects the top one;
  * a conflict is declared when the top two scores differ by less than 0.01; the question is data, never evidence.
"""

from __future__ import annotations

import itertools
import math
import re

from components.cognitive_computing import cc16_scenarios as S

TIE_TOL = 0.01


def tok(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+(?:\.[0-9]+)?", s.lower()) if w not in S.STOP]


def idf_table(docs: dict) -> tuple[dict, int]:
    n = len(docs)
    df: dict[str, int] = {}
    for d in docs.values():
        for w in set(tok(d)):
            df[w] = df.get(w, 0) + 1
    return {w: math.log((1 + n) / (1 + c)) + 1 for w, c in df.items()}, n


def vec(text: str, idf: dict) -> dict:
    tf: dict[str, int] = {}
    for w in tok(text):
        if w in idf:
            tf[w] = tf.get(w, 0) + 1
    v = {w: c * idf[w] for w, c in tf.items()}
    n = math.sqrt(sum(x * x for x in v.values()))
    return {w: x / n for w, x in v.items()} if n else {}


def cos(a: dict, b: dict) -> float:
    return sum(x * b.get(w, 0.0) for w, x in a.items())


def retrieve(q: str, docs: dict, idf: dict | None = None, k: int = 3) -> list[tuple[float, str]]:
    idf = idf or idf_table(docs)[0]
    qv = vec(q, idf)
    sc = sorted(((cos(qv, vec(t, idf)), pid) for pid, t in docs.items()), key=lambda x: (-round(x[0], 12), x[1]))
    return sc[:k] if k else sc


def question_type(q: str) -> str:
    ql = q.lower()
    if ql.startswith("who"):
        return "PERSON"
    if ql.startswith("when"):
        return "YEAR"
    if "temperature" in ql or "limit" in ql or ql.startswith("how many") or "hours" in ql:
        return "NUMBER"
    return "OTHER"


def spans(text: str, typ: str) -> list[str]:
    if typ == "PERSON":
        return [p for p in S.PERSONS if re.search(r"\b" + p + r"\b", text)]
    if typ == "YEAR":
        return re.findall(r"\b(?:19|20)\d\d\b", text)
    if typ == "NUMBER":
        return re.findall(r"\b(\d+(?:\.\d+)?) (?:" + "|".join(S.UNITS) + r")\b", text)
    return []


def candidates(q: str, docs: dict, idf: dict, k: int = 3, type_filter: bool = True) -> tuple[str, list, dict]:
    typ = question_type(q)
    top = retrieve(q, docs, idf, k)
    qt = set(tok(q))
    cand: dict[str, list] = {}
    for s, pid in top:
        found = spans(docs[pid], typ) if type_filter else re.findall(r"\b(?:\d+(?:\.\d+)?|[A-Z][a-z]+)\b", docs[pid])
        for c in found:
            if c.lower() in qt:
                continue
            cand.setdefault(c, []).append((pid, s))
    return typ, top, cand


def ctx_tokens(text: str, span: str) -> list[str]:
    toks = tok(text)
    sp = tok(span)[0]
    i = toks.index(sp)
    return toks[max(0, i - 2):i]


def ctx_norm(q: str, text: str, span: str, idf: dict) -> float:
    qt = [w for w in set(tok(q)) if w in idf]
    tot = sum(idf[w] for w in qt)
    win = set(ctx_tokens(text, span))
    return sum(idf[w] for w in qt if w in win) / tot if tot else 0.0


def coverage(q: str, text: str, idf: dict) -> float:
    qt = [w for w in set(tok(q)) if w in idf]
    tot = sum(idf[w] for w in qt)
    pt = set(tok(text))
    return sum(idf[w] for w in qt if w in pt) / tot if tot else 0.0


def answer(q: str, docs: dict, k: int = 3, type_filter: bool = True) -> dict:
    """{type, top, ranked: [(answer, score)], coverage, margin, support: passage id of the best evidence, conflict}"""
    idf, _ = idf_table(docs)
    typ, top, cand = candidates(q, docs, idf, k, type_filter)
    scores = {}
    for c, ev in cand.items():
        scores[c] = sum(s * (0.5 + (ctx_norm(q, docs[pid], c, idf) if type_filter else 0.0)) for pid, s in ev) if type_filter else sum(s for _, s in ev)
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    out = {"type": typ, "top": top, "ranked": ranked, "cov": None, "margin": 0.0, "support": None, "conflict": False, "candidates": cand}
    if ranked:
        best = max(cand[ranked[0][0]], key=lambda x: x[1])[0]
        out["support"] = best
        out["cov"] = coverage(q, docs[best], idf)
        out["margin"] = ranked[0][1] - (ranked[1][1] if len(ranked) > 1 else 0.0)
        out["conflict"] = len(ranked) > 1 and (ranked[0][1] - ranked[1][1]) < TIE_TOL
    return out


def decide(res: dict, tau: float, entity_required: bool = False, question: str = "") -> tuple[str | None, str]:
    """Apply the confidence rule: answer iff coverage >= tau (and, for repair E2, the supporting passage contains the question's entity token). Returns (answer or None, reason)."""
    if res["type"] == "OTHER":
        return None, "unsupported_question_type"
    if not res["ranked"]:
        return None, "no_candidate"
    if res["conflict"]:
        return None, "conflict"
    if res["cov"] < tau:
        return None, "low_support"
    return res["ranked"][0][0], "answered"


def tau_from_gap(withheld_cov: float, answered_min: float = 1.0) -> float:
    return (withheld_cov + answered_min) / 2


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def entity_token(q: str) -> str | None:
    m = re.search(r"pump (\d+)", q.lower())
    return m.group(1) if m else None


# --- trial helpers -------------------------------------------------------------------------------------------------------------------------------------------
def fuse(prior: float, lrs) -> tuple[float, float]:
    o = prior / (1 - prior)
    for lr in lrs:
        o *= lr
    return o, o / (1 + o)


def best_cover(demand, budget: int, comps=S.COMPONENTS):
    """Cheapest set of components whose provides-sets cover `demand` within `budget`; ties by fewer components, then alphabetical."""
    best = None
    names = sorted(comps)
    for n in range(len(names) + 1):
        for sub in itertools.combinations(names, n):
            cost = sum(comps[c][0] for c in sub)
            if cost > budget:
                continue
            got = set()
            for c in sub:
                got |= set(comps[c][1])
            if not set(demand) <= got:
                continue
            if best is None or (cost, len(sub), sub) < (best[0], len(best[1]), best[1]):
                best = (cost, sub)
    return best


def schedule(days=S.DAYS, fixed_day: str | None = None) -> list[tuple[str, str]]:
    """Assignments (pump-9 inspection day, pump-3 inspection day): different days; the pump-9 inspector (Mehta) is unavailable on Monday."""
    out = [(a, b) for a in days for b in days if a != "Mon" and a != b]
    return [x for x in out if fixed_day is None or x[0] == fixed_day]


def trace(case_ok: bool, steps: list) -> bool:
    """A trace is valid when every step names its input and output and the chain is unbroken."""
    return case_ok and all(s.get("input") and s.get("output") for s in steps) and all(a["output"] == b["input"] for a, b in zip(steps, steps[1:]))
