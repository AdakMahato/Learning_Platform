"""Cognitive Computing Arc 10 - the case-based-reasoning engine (pure; no Streamlit). Exact `Fraction` arithmetic so ties and half-way roundings are decided on exact values, never on
display rounding. Conventions fixed once:
  * numeric similarity s = 1 - |a-b|/range (inputs are range-CHECKED, never clipped); categorical 1/0; ordinal 1 - |band difference|/3;
  * global similarity S = sum(w_f s_f)/sum(w_f) over the features present in the QUERY (policy MP1: a missing query feature is skipped and the denominator shrinks);
  * ranking: S descending, then case id ascending, on the exact values;
  * adaptation AD1: new = round_half_up(old_interval * old_v / new_v), then the safety bound B1 [7, 60] (clamped values are flagged, never shown as computed);
  * trust T = (s + 1)/(s + f + 2); retrieval confidence rc = S x T; stale penalty halves rc.
"""

from __future__ import annotations

import math
from fractions import Fraction as Fr
from itertools import permutations
from typing import Iterable

from components.cognitive_computing import cc10_scenarios as S


class ValidationError(ValueError):
    """A feature value outside its declared range or category (rejected, never clipped)."""


def validate_card(card: dict) -> dict:
    """Return the normalised card or raise ValidationError naming the first bad field."""
    out = {}
    for f in S.FEATURES:
        if f not in card or card[f] is None:
            continue
        v = card[f]
        if f == "type":
            if v not in S.TYPES:
                raise ValidationError(f"type must be one of {S.TYPES}, got {v!r}")
            out[f] = v
        elif f == "age":
            if isinstance(v, bool) or not isinstance(v, (int, float, Fr)) or isinstance(v, float) and not math.isfinite(v) or int(v) != v or not 0 <= v <= 3:
                raise ValidationError(f"age band must be a whole number 0-3, got {v!r}")
            out[f] = int(v)
        else:
            if isinstance(v, bool) or not isinstance(v, (int, float, Fr)) or (isinstance(v, float) and not math.isfinite(v)):
                raise ValidationError(f"{f} must be a finite number, got {v!r}")
            hi = S.RANGES[f]
            if not 0 <= v <= hi:
                raise ValidationError(f"{f} must lie in 0..{hi}, got {v!r}")
            out[f] = Fr(v).limit_denominator(10 ** 6) if not isinstance(v, Fr) else v
    return out


def feature_sim(f: str, a, b) -> Fr | None:
    if a is None or b is None:
        return None
    if f == "type":
        return Fr(1) if a == b else Fr(0)
    if f == "age":
        return Fr(1) - Fr(abs(a - b), 3)
    return max(Fr(0), 1 - Fr(abs(a - b)) / S.RANGES[f])


def similarity(q: dict, c: dict, weights: dict | None = None) -> dict:
    """{S, num, den, terms: {f: (w, s, w*s)}}; S is None when no query feature is available (undefined, not 0)."""
    w = weights or S.W
    num = den = Fr(0)
    terms = {}
    for f in S.FEATURES:
        s = feature_sim(f, q.get(f), c.get(f))
        if s is None or w.get(f, 0) == 0:
            if s is not None:
                terms[f] = (Fr(w.get(f, 0)), s, Fr(0))
            continue
        num += w[f] * s
        den += w[f]
        terms[f] = (Fr(w[f]), s, w[f] * s)
    return {"S": (num / den if den else None), "num": num, "den": den, "terms": terms}


def rank(q: dict, cases: dict | None = None, weights: dict | None = None) -> list[tuple[str, Fr]]:
    cs = cases if cases is not None else S.CASES
    rows = [(cid, similarity(q, c, weights)["S"]) for cid, c in cs.items()]
    rows = [r for r in rows if r[1] is not None]
    rows.sort(key=lambda r: (-r[1], r[0]))
    return rows


def topk(ranking: list, k: int) -> list[str]:
    return [cid for cid, _ in ranking[:k]]


def margin(ranking: list) -> Fr:
    return ranking[0][1] - ranking[1][1] if len(ranking) > 1 else ranking[0][1]


def distance(s: Fr) -> Fr:
    return 1 - s


def normalised_weights(raw: dict) -> dict:
    tot = sum(raw.values())
    if tot <= 0 or any(v < 0 for v in raw.values()):
        raise ValidationError("raw weights must be non-negative with a positive sum")
    return {k: Fr(v, tot) for k, v in raw.items()}


# --- adaptation ----------------------------------------------------------------------------------------------------------------------------------------------
def round_half_up(x: Fr) -> int:
    return int((Fr(x) * 2 + 1) // 2) if x >= 0 else -int((-Fr(x) * 2 + 1) // 2)


def round_half_even(x: Fr) -> int:
    return round(Fr(x))


def adapt_interval(old_interval: int, old_v, new_v, rule: str = "half_up") -> dict:
    raw = Fr(old_interval) * Fr(old_v) / Fr(new_v)
    val = round_half_up(raw) if rule == "half_up" else round_half_even(raw)
    lo, hi = S.INTERVAL_BOUNDS
    clamped = min(max(val, lo), hi)
    return {"raw": raw, "rounded": val, "interval": clamped, "clamped": clamped != val, "flags": (["clamped"] if clamped != val else [])}


def applicable(query: dict, case: dict) -> bool:
    """Rule A1: a replace_bearing solution needs the same pump type as the query (kits are not interchangeable)."""
    return case["sol"] != "replace_bearing" or case["type"] == query["type"]


def compatible(query: dict, case: dict) -> bool:
    return case["sol"] != "replace_bearing" or S.KITS[case["type"]] == S.KITS[query["type"]]


def is_stale(case: dict, limit: int = S.STALE_DAYS) -> bool:
    return case["days"] > limit


def trust(s: int, f: int) -> Fr:
    return Fr(s + 1, s + f + 2)


def retrieval_confidence(sim: Fr, t: Fr, stale: bool = False) -> Fr:
    rc = sim * t
    return rc / 2 if stale else rc


def deltas(query: dict, case: dict) -> dict:
    return {f: query[f] - case[f] for f in ("v", "t", "l")}


# --- archive maintenance -------------------------------------------------------------------------------------------------------------------------------------
def pair_sim(a: str, b: str, cases: dict | None = None) -> Fr:
    cs = cases or S.CASES
    return similarity(cs[a], cs[b])["S"]


def duplicates(cases: dict | None = None, threshold: Fr = S.DUP_SIM) -> list[tuple[str, str, Fr]]:
    cs = cases or S.CASES
    ids = sorted(cs)
    return [(a, b, pair_sim(a, b, cs)) for i, a in enumerate(ids) for b in ids[i + 1:]
            if cs[a]["sol"] == cs[b]["sol"] and cs[a]["outcome"] == cs[b]["outcome"] and pair_sim(a, b, cs) >= threshold]


def contradictions(cases: dict | None = None, threshold: Fr = S.CONTRA_SIM) -> list[tuple[str, str, Fr]]:
    cs = cases or S.CASES
    ids = sorted(cs)
    return [(a, b, pair_sim(a, b, cs)) for i, a in enumerate(ids) for b in ids[i + 1:]
            if cs[a]["sol"] == cs[b]["sol"] and cs[a]["outcome"] != cs[b]["outcome"] and pair_sim(a, b, cs) >= threshold]


def retain(best_sim: Fr, same_outcome: bool) -> bool:
    """Rule RT1: retain iff the case is novel (best similarity < 0.95) or its outcome differs from the retrieved case's."""
    return best_sim < S.RETAIN_SIM or not same_outcome


def capacity_plan(capacity: int, cases: dict | None = None) -> list[str]:
    """Retirement order until the archive fits: duplicates first (archive the older), then stale cases oldest first; failures and unresolved-conflict members are never removed."""
    cs = dict(cases or S.CASES)
    protected = {c for c, v in cs.items() if v["outcome"] == "failure"} | {x for a, b, _ in contradictions(cs) for x in (a, b)}
    order = []
    for a, b, _ in duplicates(cs):
        if len(cs) <= capacity:
            break
        old = a if cs[a]["days"] > cs[b]["days"] else b
        if old not in protected:
            order.append(old)
            del cs[old]
    for cid in sorted((c for c in cs if is_stale(cs[c]) and c not in protected), key=lambda c: (-cs[c]["days"], c)):
        if len(cs) <= capacity:
            break
        order.append(cid)
        del cs[cid]
    return order


# --- analogy ------------------------------------------------------------------------------------------------------------------------------------------------
def preserved(mapping: dict, src_rel: Iterable, tgt_rel: Iterable) -> list[tuple]:
    tr = set(tgt_rel)
    return [r for r in src_rel if (r[0], mapping[r[1]], mapping[r[2]]) in tr]


def search_all(src_obj: list, tgt_obj: list, src_rel: list, tgt_rel: list) -> dict:
    """Exhaustive search over injective mappings in lexicographic order of the mapped tuple. Returns {count, histogram, best_score, best: [mapping,...]}."""
    hist: dict[int, int] = {}
    best, bs = [], -1
    for perm in permutations(tgt_obj, len(src_obj)):
        m = dict(zip(src_obj, perm))
        sc = len(preserved(m, src_rel, tgt_rel))
        hist[sc] = hist.get(sc, 0) + 1
        if sc > bs:
            bs, best = sc, [m]
        elif sc == bs:
            best.append(m)
    return {"count": sum(hist.values()), "histogram": dict(sorted(hist.items())), "best_score": bs, "best": best}


def candidate_inferences(mapping: dict, src_rel: list, tgt_rel: list) -> dict:
    kept = set(preserved(mapping, src_rel, tgt_rel))
    unmatched = [r for r in src_rel if r not in kept]
    inv = {v: k for k, v in mapping.items()}
    covered = {(r[0], mapping[r[1]], mapping[r[2]]) for r in kept}
    return {"candidates": [(r[0], mapping[r[1]], mapping[r[2]]) for r in unmatched], "unmatched_source": unmatched, "unexplained_target": [r for r in tgt_rel if r not in covered]}


def strength(score: int, total: int) -> str:
    x = Fr(score, total)
    return "strong" if x >= 1 else "usable with caution" if x >= Fr(4, 5) else "weak" if x >= Fr(3, 5) else "reject"
