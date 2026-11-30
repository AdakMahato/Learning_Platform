"""Shared, pure runtime for Cognitive Computing Arcs 9-16 (no Streamlit).

Arcs 9-16 are *design-driven*: each arc has (a) public stage content in `courses/cognitive_computing/content/cc<N>.json` (what the learner may read: outcome, method, controls, hints,
the worked solution that is shown only AFTER a gate passes) and (b) a server-side keys module `cc<N>_keys.py` (the accepted answers). This module turns those two data sources into a
`DesignGateSet` that plugs into the shared `cclab_journal` engine, so the labbook, import validation and recomputation behave exactly as in Arcs 5-8.

Answer model. A field has a `mode`:
  num    one number, compared within `tol`
  str    one word/phrase, compared case- and spacing-insensitively
  set    an unordered collection (elements may be numbers, words, pairs, ...)
  seq    an ordered list
  map    key -> value pairs ("a:1, b:2"; "a->b" and "a=b" are accepted too)
  shape  a recorded prediction/hypothesis: any well-formed non-empty answer is accepted and stored, never graded
Learners type free-form answers for set/seq/map fields; the tolerant parser below reduces both the typed answer and the key to the same canonical Python value before comparing, so the
comparison never depends on brackets, spacing, case or element order (for sets and maps). Keys never leave the server-side keys module; wrong answers get diagnostic feedback that names
the field, never the accepted value."""

from __future__ import annotations

import json
import math
import pathlib
import re
from dataclasses import dataclass, field
from typing import Any

from components.cognitive_computing.cclab_gates import MISSING, OK, WRONG

CONTENT_DIR = pathlib.Path(__file__).resolve().parents[2] / "courses" / "cognitive_computing" / "content"
MAX_ANSWER_CHARS = 180
_PAIRS = {"[": "]", "(": ")", "{": "}"}


# --- tolerant canonical parser ------------------------------------------------------------------------------------------------------------------------------
def _norm_text(s: str) -> str:
    for a, b in (("→", "->"), ("−", "-"), ("–", "-"), ("—", "-"), ("×", "x"), ("≥", ">="), ("≤", "<="), ("≠", "!="), ("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'), ("·", "*"), (" ", " ")):
        s = s.replace(a, b)
    return s


def _split_top(s: str, seps: str = ",;") -> list[str]:
    parts, depth, cur, quote = [], 0, [], None
    for ch in s:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in "'\"" and (not cur or cur[-1] in " ([{,;:="):
            quote = ch
            cur.append(ch)
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        if ch in seps and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip() != ""]


def _num(s: str) -> float | None:
    t = s.strip().replace(",", "").replace(" ", "")
    if not t:
        return None
    pct = t.endswith("%")
    if pct:
        t = t[:-1]
    try:
        if "/" in t and t.count("/") == 1:
            a, b = t.split("/")
            v = float(a) / float(b)
        else:
            v = float(t)
    except (ValueError, ZeroDivisionError):
        return None
    if not math.isfinite(v):
        return None
    return v / 100.0 if pct else v


def norm_str(s: Any) -> str:
    """Canonical form of a free phrase (case, spacing, quotes and a trailing full stop ignored)."""
    t = _norm_text(str(s)).strip().strip("'\" ").rstrip(".")
    return re.sub(r"\s+", " ", t.lower())


def _scalar(s: str) -> Any:
    s = s.strip()
    v = _num(s)
    if v is not None:
        return v
    s = s.strip("'\" ").rstrip(".")
    return re.sub(r"\s+", " ", s.lower())


def _find_sep(s: str) -> tuple[str, str] | None:
    """Top-level key/value separator ('->', ':' or '=') of a map entry, or None."""
    depth, quote = 0, None
    i = 0
    while i < len(s):
        ch = s[i]
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"" and (i == 0 or s[i - 1] in " ([{,;:="):
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth = max(0, depth - 1)
        elif depth == 0:
            if s.startswith("->", i):
                return s[:i], s[i + 2:]
            if ch in ":=" and i > 0:
                return s[:i], s[i + 1:]
        i += 1
    return None


def _wrapped(s: str) -> bool:
    """True when the first bracket of `s` closes exactly at its last character."""
    if not s or s[0] not in _PAIRS or s[-1] != _PAIRS[s[0]]:
        return False
    depth = 0
    for i, ch in enumerate(s):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                return i == len(s) - 1
    return False


def parse(text: Any, depth: int = 0, opaque: bool = False) -> Any:
    """Reduce a typed answer (or key string) to a canonical value: float | str | list | dict. Sets/sequences are lists; maps are dicts (keys canonical strings)."""
    if depth > 6:
        return _scalar(str(text))
    if isinstance(text, bool):
        return "true" if text else "false"
    if isinstance(text, (int, float)):
        return float(text) if math.isfinite(text) else None
    if isinstance(text, (list, tuple)):
        return [_scalar(_norm_text(x)) if isinstance(x, str) else parse(x, depth + 1, opaque) for x in text]
    if isinstance(text, dict):
        return {str(k).strip().lower(): parse(v, depth + 1, opaque) for k, v in text.items()}
    s = _norm_text(str(text)).strip()
    if not s:
        return None
    if _wrapped(s):
        inner = s[1:-1].strip()
        if not inner:
            return []
        items = _split_top(inner)
    else:
        items = _split_top(s)
        if len(items) == 1 and (opaque or _find_sep(items[0]) is None):
            return _scalar(items[0])
    entries = [None if opaque else _find_sep(it) for it in items]
    if items and all(e is not None for e in entries):
        out = {}
        for k, v in entries:
            kk = parse(k, depth + 1, opaque)
            out[str(kk) if not isinstance(kk, list) else json.dumps(kk)] = parse(v, depth + 1, opaque)
        return out
    return [parse(it, depth + 1, opaque) if (it[:1] in _PAIRS or (not opaque and _find_sep(it))) else _scalar(it) for it in items]


def _close(a: Any, b: Any, tol: float) -> bool:
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b) <= tol + 1e-12
    if isinstance(a, float) or isinstance(b, float):
        return False
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_close(a[k], b[k], tol) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_close(x, y, tol) for x, y in zip(a, b))
    return False


def _unordered_equal(a: list, b: list, tol: float) -> bool:
    if len(a) != len(b):
        return False
    rest = list(b)
    for x in a:
        for i, y in enumerate(rest):
            if _close(x, y, tol):
                rest.pop(i)
                break
        else:
            return False
    return True


def _as_list(v: Any) -> list | None:
    if v is None:
        return None
    if isinstance(v, list):
        return v
    if isinstance(v, dict):
        return [[k, x] for k, x in v.items()]
    return [v]


def _canon(v: Any) -> Any:
    """Numeric-looking strings become floats on BOTH sides of a comparison, so a key written as '3' and an answer typed as 3 agree."""
    if isinstance(v, str):
        n = _num(v) if v.strip() and not v.strip().startswith("0") or v.strip() in ("0", "0.0") or v.strip().startswith("0.") else None
        return n if n is not None else v
    if isinstance(v, list):
        return [_canon(x) for x in v]
    if isinstance(v, dict):
        return {k: _canon(x) for k, x in v.items()}
    return v


def matches(mode: str, key: Any, answer_text: Any, tol: float = 0.0, opaque: bool = False) -> bool:
    """True when the typed answer reduces to the same canonical value as the key under this field's mode."""
    ans = parse(answer_text, 0, opaque)
    if ans is None:
        return False
    if mode == "num":
        if isinstance(ans, list) and len(ans) == 1:
            ans = ans[0]
        return isinstance(ans, float) and isinstance(key, float) and abs(ans - key) <= tol + 1e-12
    if mode == "str":
        if isinstance(key, float):
            a = ans[0] if isinstance(ans, list) and len(ans) == 1 else ans
            return isinstance(a, float) and abs(a - key) <= tol + 1e-12
        return norm_str(answer_text if isinstance(answer_text, str) else str(answer_text)) == str(key)
    if mode == "range":
        a = ans[0] if isinstance(ans, list) and len(ans) == 1 else ans
        return isinstance(a, float) and float(key["min"]) - 1e-12 <= a <= float(key["max"]) + 1e-12
    if mode == "order":
        a = _as_list(ans)
        if a is None:
            return False
        got = [x if isinstance(x, str) else str(x) for x in a]
        items = [norm_str(x) for x in key["items"]]
        if sorted(got) != sorted(items):
            return False
        pos = {x: i for i, x in enumerate(got)}
        return all(pos[norm_str(u)] < pos[norm_str(v)] for u, v in key.get("before", []))
    if mode == "oneof":
        return norm_str(answer_text if isinstance(answer_text, str) else str(answer_text)) in [norm_str(x) for x in key]
    if mode == "atleast":
        a = _as_list(ans)
        if a is None:
            return False
        valid = [norm_str(x) for x in key.get("valid", [])]
        got = [x if isinstance(x, str) else str(x) for x in a]
        return (all(x in valid for x in got) and len(set(got)) == len(got) and len(got) >= int(key.get("min", 1))
                and all(r in got for r in [norm_str(x) for x in key.get("required", [])]))
    if mode == "map":
        return isinstance(ans, dict) and isinstance(key, dict) and _close(_canon(key), _canon(ans), tol)
    if mode == "seq":
        a, k = _as_list(_canon(ans)), _as_list(_canon(key))
        return a is not None and k is not None and _close(k, a, tol)
    if mode == "set":
        a, k = _as_list(_canon(ans)), _as_list(_canon(key))
        return a is not None and k is not None and _unordered_equal(k, a, tol)
    return False


def well_formed(mode: str, answer_text: Any, spec: str = "") -> bool:
    """Shape validation for recorded predictions: non-empty, parseable, and inside any declared integer range."""
    ans = parse(answer_text)
    if ans in (None, [], {}, ""):
        return False
    m = re.search(r"(-?\d+)\s*(?:-|to|–)\s*(-?\d+)", spec or "")
    if m and mode == "shape":
        v = ans[0] if isinstance(ans, list) and len(ans) == 1 else ans
        if isinstance(v, float):
            return float(m.group(1)) <= v <= float(m.group(2)) and v == int(v)
    return True


# --- gate model ---------------------------------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class DField:
    id: str
    label: str
    mode: str                                   # num | str | set | seq | map | shape
    key: Any = None
    tol: float = 0.0
    options: tuple[str, ...] = ()               # public menu for choice fields (also accepted-answer vocabulary for the UI only)
    hint: str = ""                              # public format hint ("integer", "list, e.g. [a, b]")
    spec: str = ""                              # public declared type text, used for shape ranges
    kind: str = "text"                          # UI kind: number | choice | multi | rows | text (this module has its own renderer)
    rows: tuple[tuple[str, str], ...] = ()      # for kind 'rows': (row id, row label) pairs; the answer is {row id: option}
    opaque: bool = False                        # elements are opaque tokens (constraints such as "V!=S"), never split into key/value pairs
    dynamic: str = ""                           # name of a computed-key function supplied by the arc (the key depends on the learner's earlier evidence)


@dataclass(frozen=True)
class DGate:
    id: str
    mission: str
    title: str
    prompt: str
    fields: tuple[DField, ...]
    hints: tuple[str, ...] = ()
    worked: str = ""
    pass_message: str = "Validated."
    requires: tuple[str, ...] = ()
    prediction: bool = False
    boundary: tuple[tuple[str, str], ...] = ()  # (canonical wrong value text, message)
    wrong: str = "At least one answer is not right - recheck the highlighted items."
    commit: bool = False


class DesignGateSet:
    """Implements the `GateSet` surface the shared journal needs: `.gates`, `.fields(gate, card)`, `.check(gate_id, answers, card)`. Pure; keys come from the keys module."""

    def __init__(self, arc: str, gates: dict[str, DGate], titles: dict[str, str] | None = None, dynamic: dict | None = None) -> None:
        self.arc = arc
        self.dynamic = dynamic or {}
        self.gates = gates
        self._titles = titles or {}

    def fields(self, gate: DGate | str, card: dict | None = None) -> tuple[DField, ...]:
        g = self.gates[gate] if isinstance(gate, str) else gate
        return g.fields

    # -- prerequisite evidence: present and itself valid (non-recursive, so a recompute stays linear) --------------------------------------------------------
    def _field_results(self, g: DGate, answers: dict, card: dict | None = None) -> dict:
        res = {}
        for f in g.fields:
            v = answers.get(f.id)
            if v in (None, "", [], {}):
                res[f.id] = {"state": MISSING, "message": ""}
                continue
            if f.kind == "rows" and (not isinstance(v, dict) or len(v) < len(f.rows)):
                res[f.id] = {"state": MISSING, "message": ""}
                continue
            text = v if isinstance(v, str) else json.dumps(v) if isinstance(v, (list, dict)) else str(v)
            if len(text) > MAX_ANSWER_CHARS * 2:
                res[f.id] = {"state": WRONG, "message": "That answer is too long."}
                continue
            if f.mode == "shape":
                ok = well_formed("shape", text, f.spec)
                res[f.id] = {"state": OK, "message": ""} if ok else {"state": WRONG, "message": "Give a well-formed answer inside the allowed range."}
            elif matches(f.mode, self._key(f, card), v if isinstance(v, (list, dict)) else text, f.tol, f.opaque):
                res[f.id] = {"state": OK, "message": ""}
            else:
                res[f.id] = {"state": WRONG, "message": self._message(g, f, text)}
        return res

    def _key(self, f: DField, card: dict | None) -> Any:
        if f.dynamic:
            fn = self.dynamic.get(f.dynamic)
            try:
                return fn(card) if fn and card is not None else None
            except Exception:
                return None
        return f.key

    def _message(self, g: DGate, f: DField, text: str) -> str:
        canon = parse(text)
        for wrong, msg in g.boundary:
            if canon is not None and canon == parse(wrong):
                return msg
        return f"“{f.label}”: not right yet. " + g.wrong

    def _evidence_ok(self, gate_id: str, card: dict) -> bool:
        rec = ((card.get("gate_evidence") or {}).get(gate_id) or {}).get("answers")
        if not isinstance(rec, dict):
            return False
        g = self.gates[gate_id]
        return all(r["state"] == OK for r in self._field_results(g, rec, card).values()) and bool(g.fields)

    def missing_prerequisites(self, gate_id: str, card: dict | None) -> list[str]:
        g = self.gates[gate_id]
        if g.commit:
            names = [x for x in self.gates if x != gate_id]
        else:
            names = list(g.requires)
        if card is None:
            return [self.gates[x].title for x in names]
        return [self.gates[x].title for x in names if not self._evidence_ok(x, card)]

    def check(self, gate_id: str, answers: dict | None, card: dict | None = None) -> dict:
        g = self.gates[gate_id]
        answers = dict(answers or {})
        results = self._field_results(g, answers, card)
        ok = bool(results) and all(r["state"] == OK for r in results.values())
        messages: list[str] = []
        answered = any(r["state"] != MISSING for r in results.values())
        if ok:
            missing = self.missing_prerequisites(gate_id, card)
            if missing:
                ok = False
                shown = ", ".join(missing[:6]) + (f" and {len(missing) - 6} more" if len(missing) > 6 else "")
                messages.append(("Complete every earlier piece of evidence first: " if g.commit else "Complete the earlier evidence this stage builds on first: ") + shown)
        return {"passed": bool(ok), "fields": results, "messages": messages, "answered": answered}


# --- content --------------------------------------------------------------------------------------------------------------------------------------------------
_CONTENT: dict[int, dict] = {}


def load_content(arc_no: int) -> dict:
    if arc_no not in _CONTENT:
        path = CONTENT_DIR / f"cc{arc_no}.json"
        _CONTENT[arc_no] = json.loads(path.read_text(encoding="utf-8"))
    return _CONTENT[arc_no]


def build_gateset(arc_no: int, keys: dict[str, dict], dynamic: dict | None = None) -> DesignGateSet:
    """Join public gate descriptions (content json) with the server-side keys. A gate in one but not the other is a configuration error, reported by name."""
    content = load_content(arc_no)
    gates: dict[str, DGate] = {}
    titles: dict[str, str] = {}
    pub = content["gates"]
    if set(pub) != set(keys):
        raise ValueError(f"CC{arc_no}: gate ids differ between content and keys: {sorted(set(pub) ^ set(keys))[:6]}")
    for gid, p in pub.items():
        kf = {f["id"]: f for f in keys[gid]["fields"]}
        fields = []
        for pf in p["fields"]:
            k = kf[pf["id"]]
            fields.append(DField(id=pf["id"], label=pf["label"], mode=k["mode"], key=k.get("key"), tol=float(k.get("tol", 0.0)), options=tuple(pf.get("options", ())),
                                 hint=pf.get("hint", ""), spec=pf.get("spec", ""), kind=pf.get("kind", "text"), rows=tuple((r[0], r[1]) for r in pf.get("rows", ())),
                                 opaque=bool(k.get("opaque")), dynamic=k.get("dynamic", "")))
        gates[gid] = DGate(id=gid, mission=p["mission"], title=p["title"], prompt=p["prompt"], fields=tuple(fields), hints=tuple(p.get("hints", ())), worked=p.get("worked", ""),
                           pass_message=p.get("pass_message", "Validated."), requires=tuple(p.get("requires", ())), prediction=bool(p.get("prediction")),
                           boundary=tuple((b[0], b[1]) for b in p.get("boundary", ())), wrong=p.get("wrong", DGate.wrong), commit=bool(p.get("commit")))
        titles[gid] = p["title"]
    return DesignGateSet(f"CC{arc_no}", gates, titles, dynamic)


def key_decimals(text: str) -> int:
    m = re.search(r"\.(\d+)\s*$", text.strip())
    return len(m.group(1)) if m else 0


# --- scratch calculator (safe arithmetic; no eval) ---------------------------------------------------------------------------------------------------------
import ast
import operator as _op

_BIN = {ast.Add: _op.add, ast.Sub: _op.sub, ast.Mult: _op.mul, ast.Div: _op.truediv, ast.Pow: _op.pow, ast.Mod: _op.mod}
_UN = {ast.UAdd: _op.pos, ast.USub: _op.neg}
_FN = {"sqrt": math.sqrt, "ln": math.log, "log": math.log10, "exp": math.exp, "abs": abs, "round": round}


def safe_calc(expr: str) -> float:
    """Evaluate a plain arithmetic expression (numbers, + - * / ** %, parentheses, sqrt/ln/log/exp/abs/round). Raises ValueError for anything else - no names, no attributes, no calls
    except the listed functions - so a learner can use it as a scratch calculator without any code-execution risk."""
    if len(expr) > 200:
        raise ValueError("expression too long")
    tree = ast.parse(expr.replace("^", "**").replace("×", "*").replace("÷", "/").replace(",", "."), mode="eval")

    def ev(n: ast.AST, depth: int = 0) -> float:
        if depth > 40:
            raise ValueError("expression too deep")
        if isinstance(n, ast.Expression):
            return ev(n.body, depth + 1)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
            return float(n.value)
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            a, b = ev(n.left, depth + 1), ev(n.right, depth + 1)
            if isinstance(n.op, ast.Pow) and (abs(b) > 64 or abs(a) > 1e6):
                raise ValueError("exponent too large")
            return float(_BIN[type(n.op)](a, b))
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UN:
            return float(_UN[type(n.op)](ev(n.operand, depth + 1)))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FN and not n.keywords and 1 <= len(n.args) <= 2:
            return float(_FN[n.func.id](*[ev(a, depth + 1) for a in n.args]))
        raise ValueError("only plain arithmetic is allowed")

    try:
        v = ev(tree)
    except ZeroDivisionError as e:
        raise ValueError("division by zero") from e
    if not math.isfinite(v):
        raise ValueError("result is not finite")
    return v
