"""Cognitive Computing Arc 13 - grammar, parsing and semantic frames (pure; no Streamlit). A closed toy grammar G13 over a closed lexicon. Conventions fixed once:
  * input rule TK1: lower-case ASCII words separated by single spaces, no punctuation, 1..12 tokens; anything else is rejected with a reason code;
  * unknown-word policy UW1: an out-of-lexicon token makes the sentence unparsable (reported with its index); no category is ever guessed;
  * parses are enumerated exhaustively (bounded at 50); the recursive-descent parser tries productions in LISTED order and logs every event (try / match / fail) - its counts are
    `tries`, `matches` and `fails`; direct left recursion is refused before running (`left_recursion_detected`);
  * a semantic frame has the five slots event/agent/patient/location/instrument; a PP inside an NP is a MODIFIER of that NP's entity, never a top-level slot; spans are half-open;
  * policy LA (low attachment) prefers the reading with the fewest VP-level PPs, ties by bracket string.
"""

from __future__ import annotations

from collections import Counter
from functools import lru_cache
from itertools import product

GRAMMAR = (
    ("P1", "S", ("NP", "VP")), ("P2", "NP", ("Det", "N")), ("P3", "NP", ("Det", "N", "PP")), ("P4", "VP", ("V",)),
    ("P5", "VP", ("V", "NP")), ("P6", "VP", ("V", "NP", "PP")), ("P7", "PP", ("P", "NP")),
)
LEX = {"Det": ("the", "a"), "N": ("pump", "valve", "leak", "gauge", "tank", "operator", "alarm"), "V": ("reported", "closed", "opened", "inspected", "sounded"), "P": ("near", "with", "in")}
LEXMAP = {w: c for c, ws in LEX.items() for w in ws}
PRETERMS = frozenset(LEX)
TYPE = {"pump": "DEVICE", "valve": "DEVICE", "gauge": "DEVICE", "tank": "DEVICE", "operator": "PERSON", "alarm": "SIGNAL", "leak": "INCIDENT"}
SIG = {"reported": ({"PERSON"}, {"INCIDENT", "SIGNAL"}, {"near": "location", "in": "location"}), "closed": ({"PERSON"}, {"DEVICE"}, {"near": "location", "in": "location", "with": "instrument"}),
       "opened": ({"PERSON"}, {"DEVICE"}, {"near": "location", "in": "location", "with": "instrument"}), "inspected": ({"PERSON"}, {"DEVICE"}, {"near": "location", "in": "location", "with": "instrument"}),
       "sounded": ({"SIGNAL", "DEVICE"}, None, {"near": "location", "in": "location"})}
MAX_TOKENS, MAX_PARSES, DEPTH_LIMIT = 12, 50, 40


class InputError(ValueError):
    def __init__(self, code: str, index: int | None = None, token: str | None = None):
        super().__init__(code if index is None else f"{code} at {index} ({token!r})")
        self.code, self.index, self.token = code, index, token


def tokenize(s: str) -> list[str]:
    """Rule TK1 (plus UW1 for unknown words)."""
    if not isinstance(s, str) or not s.strip():
        raise InputError("empty")
    if not s.isascii():
        raise InputError("non_ascii")
    if any(ch.isupper() for ch in s):
        raise InputError("uppercase")
    if any((not ch.isalpha()) and ch != " " for ch in s):
        raise InputError("punctuation")
    if "  " in s or s != s.strip():
        raise InputError("bad_spacing")
    toks = s.split(" ")
    if len(toks) > MAX_TOKENS:
        raise InputError("too_long")
    for i, t in enumerate(toks):
        if t not in LEXMAP:
            raise InputError("unknown_word", i, t)
    return toks


def left_recursive(grammar) -> list[str]:
    return [pid for pid, lhs, rhs in grammar if rhs and rhs[0] == lhs]


def parses(sentence: str, grammar=GRAMMAR) -> list:
    toks = tuple(tokenize(sentence))
    if left_recursive(grammar):
        raise InputError("left_recursion_detected")
    gram = tuple(grammar)

    @lru_cache(maxsize=None)
    def P(sym, i, j):
        out = []
        if sym in PRETERMS:
            if j == i + 1 and LEXMAP.get(toks[i]) == sym:
                out.append((sym, toks[i]))
            return tuple(out)
        for pid, lhs, rhs in gram:
            if lhs == sym:
                for kids in split(rhs, i, j):
                    out.append((sym, pid, kids))
        return tuple(out)

    def split(rhs, i, j):
        if not rhs:
            if i == j:
                yield []
            return
        for k in range(i + 1, j + 1):
            for t in P(rhs[0], i, k):
                for tail in split(rhs[1:], k, j):
                    yield [t] + tail

    return list(P("S", 0, len(toks)))[:MAX_PARSES]


def n_productions(t) -> int:
    return 0 if len(t) == 2 else 1 + sum(n_productions(k) for k in t[2])


def n_nodes(t) -> int:
    return 1 if len(t) == 2 else 1 + sum(n_nodes(k) for k in t[2])


def depth(t) -> int:
    return 1 if len(t) == 2 else 1 + max(depth(k) for k in t[2])


def prod_ids(t) -> list[str]:
    return [] if len(t) == 2 else [t[1]] + [p for k in t[2] for p in prod_ids(k)]


def bracket(t) -> str:
    return f"[{t[0]} {t[1]}]" if len(t) == 2 else f"[{t[0]} " + " ".join(bracket(k) for k in t[2]) + "]"


def _derive(tree, rightmost: bool) -> list[str]:
    form = [("N", tree)]
    render = lambda f: " ".join(x[1][0] if x[0] == "N" else x[1] for x in f)
    forms = [render(form)]
    while any(x[0] == "N" for x in form):
        idx = max(i for i, x in enumerate(form) if x[0] == "N") if rightmost else next(i for i, x in enumerate(form) if x[0] == "N")
        sub = form[idx][1]
        repl = [("T", sub[1])] if len(sub) == 2 else [("N", k) for k in sub[2]]
        form = form[:idx] + repl + form[idx + 1:]
        forms.append(render(form))
    return forms


def leftmost_derivation(tree) -> list[str]:
    return _derive(tree, False)


def rightmost_derivation(tree) -> list[str]:
    return _derive(tree, True)


# --- recursive descent with a full event log -----------------------------------------------------------------------------------------------------------
def rd_parse(sentence: str, grammar=GRAMMAR) -> dict:
    """{tree, tries, matches, fails, log, furthest: (position, token, expected) | None}. A 'try' is a production attempt; a lexical check is a 'match' or a 'fail'."""
    toks = tokenize(sentence)
    if left_recursive(grammar):
        raise InputError("left_recursion_detected")
    log: list[tuple] = []

    def parse(sym, pos):
        if sym in PRETERMS:
            if pos < len(toks) and LEXMAP.get(toks[pos]) == sym:
                log.append(("match", sym, toks[pos], pos))
                yield (sym, toks[pos]), pos + 1
            else:
                log.append(("fail", sym, toks[pos] if pos < len(toks) else "<end>", pos))
            return
        for pid, lhs, rhs in grammar:
            if lhs != sym:
                continue
            log.append(("try", pid, sym, pos))
            for kids, newpos in seq(rhs, pos):
                yield (sym, pid, kids), newpos

    def seq(rhs, pos):
        if not rhs:
            yield [], pos
            return
        for t, p in parse(rhs[0], pos):
            for rest, p2 in seq(rhs[1:], p):
                yield [t] + rest, p2

    tree = None
    for t, p in parse("S", 0):
        if p == len(toks):
            tree = t
            break
    c = Counter(e[0] for e in log)
    fails = [e for e in log if e[0] == "fail"]
    furthest = None
    if fails:
        mp = max(e[3] for e in fails)
        at = [e for e in fails if e[3] == mp]
        furthest = (mp, at[0][2], sorted({e[1] for e in at}))
    return {"tree": tree, "tries": c["try"], "matches": c["match"], "fails": c["fail"], "log": log, "furthest": furthest if tree is None else furthest}


def diagnostic(sentence: str) -> str:
    r = rd_parse(sentence)
    if r["tree"] is not None:
        return "parsed"
    pos, tok, exp = r["furthest"]
    return f"no parse: at position {pos} found {tok!r}, expected {' or '.join(exp)}"


# --- semantics ---------------------------------------------------------------------------------------------------------------------------------------------
def spans(tree, start=0):
    if len(tree) == 2:
        return (tree[0], tree[1], (start, start + 1)), start + 1
    kids, pos = [], start
    for k in tree[2]:
        kk, pos = spans(k, pos)
        kids.append(kk)
    return (tree[0], tree[1], kids, (start, pos)), pos


def _entity(np):
    n = np[2][1]
    e = {"head": n[1], "span": (np[2][0][2][0], n[2][1]), "type": TYPE[n[1]], "mod": None}
    if len(np[2]) == 3:
        pp = np[2][2]
        e["mod"] = {"prep": pp[2][0][1], "span": pp[3], "entity": _entity(pp[2][1])}
    return e


def frame(tree) -> dict:
    a, _ = spans(tree)
    np_s, vp = a[2]
    out = {"agent": _entity(np_s), "event": None, "event_span": None, "patient": None, "vp_pp": None}
    for k in vp[2]:
        if k[0] == "V":
            out["event"], out["event_span"] = k[1], k[2]
        elif k[0] == "NP":
            out["patient"] = _entity(k)
        elif k[0] == "PP":
            out["vp_pp"] = {"prep": k[2][0][1], "entity": _entity(k[2][1]), "span": k[3]}
    out["location"] = out["vp_pp"] if out["vp_pp"] and SIG[out["event"]][2].get(out["vp_pp"]["prep"]) == "location" else None
    out["instrument"] = out["vp_pp"] if out["vp_pp"] and SIG[out["event"]][2].get(out["vp_pp"]["prep"]) == "instrument" else None
    return out


def check(fr: dict) -> list[str]:
    ag, pt, pp = SIG[fr["event"]]
    issues = []
    if fr["agent"]["type"] not in ag:
        issues.append("agent_type")
    if pt is None:
        if fr["patient"] is not None:
            issues.append("unexpected_patient")
    elif fr["patient"] is None:
        issues.append("missing_patient")
    elif fr["patient"]["type"] not in pt:
        issues.append("patient_type")
    if fr.get("vp_pp") and fr["vp_pp"]["prep"] not in pp:
        issues.append("pp_slot_not_allowed")
    return issues


def vp_level_pps(tree) -> int:
    a, _ = spans(tree)
    return sum(1 for k in a[2][1][2] if k[0] == "PP")


def low_attachment(trees: list):
    return min(trees, key=lambda t: (vp_level_pps(t), bracket(t))) if trees else None


def slot_values(fr: dict) -> dict:
    return {"event": fr["event"], "agent": fr["agent"]["head"], "patient": fr["patient"]["head"] if fr["patient"] else None,
            "patient_mod": (fr["patient"]["mod"]["prep"], fr["patient"]["mod"]["entity"]["head"]) if fr["patient"] and fr["patient"]["mod"] else None,
            "location": fr["location"]["entity"]["head"] if fr["location"] else None, "instrument": fr["instrument"]["entity"]["head"] if fr["instrument"] else None}


def language_size(n: int) -> tuple[int, int]:
    """(category patterns, sentences) of length n, by testing every category sequence against the grammar with words abstracted to categories."""
    cnt = {c: len(w) for c, w in LEX.items()}
    pats = total = 0
    for cats in product(sorted(PRETERMS), repeat=n):
        if _accepts(cats):
            pats += 1
            pr = 1
            for c in cats:
                pr *= cnt[c]
            total += pr
    return pats, total


def _accepts(cats) -> bool:
    cats = tuple(cats)

    @lru_cache(maxsize=None)
    def P(sym, i, j):
        if sym in PRETERMS:
            return j == i + 1 and cats[i] == sym
        for pid, lhs, rhs in GRAMMAR:
            if lhs == sym and any(split(rhs, i, j)):
                return True
        return False

    def split(rhs, i, j):
        if not rhs:
            if i == j:
                yield True
            return
        for k in range(i + 1, j + 1):
            if P(rhs[0], i, k):
                yield from split(rhs[1:], k, j)

    return P("S", 0, len(cats))


def relation(f1: dict, f2: dict) -> str:
    """Rules: same event, agent and patient -> duplicate; {closed, opened} with the same patient -> contradiction; same patient otherwise -> compatible; else unrelated."""
    e1, e2 = f1["event"], f2["event"]
    p1 = f1["patient"]["head"] if f1["patient"] else None
    p2 = f2["patient"]["head"] if f2["patient"] else None
    if e1 == e2 and f1["agent"]["head"] == f2["agent"]["head"] and p1 == p2:
        return "duplicate"
    if {e1, e2} == {"closed", "opened"} and p1 == p2:
        return "contradiction"
    return "compatible" if p1 is not None and p1 == p2 else "unrelated"


def substitution_repairs(sentence: str) -> list[tuple[int, str, str]]:
    """All single-word same-category substitutions that parse AND pass the semantic check, as (index, old, new)."""
    toks = tokenize(sentence)
    out = []
    for i, w in enumerate(toks):
        for cand in LEX[LEXMAP[w]]:
            if cand == w:
                continue
            s = " ".join(toks[:i] + [cand] + toks[i + 1:])
            ps = parses(s)
            if ps and any(not check(frame(t)) for t in ps):
                out.append((i, w, cand))
    return out
