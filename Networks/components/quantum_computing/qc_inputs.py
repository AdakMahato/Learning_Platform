"""Shared learner-input primitives for UCS619 (parsing is pure; widgets are thin Streamlit wrappers).

Normalisation rules (explicit, applied identically everywhere):
  * surrounding whitespace is stripped; nothing else is altered; the value is never rounded, clamped or repaired
  * accepted real forms: decimal ("0.75", "-.5", "1e-3"), fraction ("3/4"), root ("sqrt(3)", "sqrt(3)/2", "-sqrt(2)/2"), and (added in the
    post-implementation audit, because the course itself prints answers like 1/sqrt(2) and (4+sqrt(3))/8) a small ARITHMETIC EXPRESSION made only of numbers,
    pi, sqrt(...) or "sqrt n", + - * /, and parentheses. It is parsed by an explicit recursive-descent grammar, never by eval/exec; at most one "/" per term
    without parentheses (so "1/2/3" stays ambiguous and is rejected); length <= 80 characters, nesting <= 8
  * rejected: empty text, NaN/inf, thousands separators, comma decimals, names/functions other than sqrt and pi, division by zero,
    negative radicands, anything else
  * complex numbers are always entered as TWO fields (real, imaginary); there is no free-form complex text
Inputs return a ParsedNumber carrying either a value or a field-specific error message. They never grade.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction

_DEC = (r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")
_FRAC = (r"^([+-]?\d+)/(\d+)$")
_PI = (r"^([+-]?)(\d+(?:\.\d+)?)?\*?pi(?:/(\d+))?$")
_ROOT = (r"^([+-]?)sqrt\((\d+(?:\.\d+)?)\)(?:/(\d+))?$")


_TOKEN = re.compile(r"\s*(\d+\.?\d*|\.\d+|sqrt|pi|[-+*/()])")


class _ExprError(ValueError):
    pass


def _tokens(s: str) -> list[str]:
    out, pos = [], 0
    while pos < len(s):
        m = _TOKEN.match(s, pos)
        if not m:
            if s[pos:].strip() == "":
                break
            raise _ExprError(f"unexpected text {s[pos:pos + 8]!r}")
        out.append(m.group(1))
        pos = m.end()
    return out


def _eval_expr(s: str):
    """Safe arithmetic evaluation. Returns (float, Fraction|None) where the Fraction is exact when no sqrt/pi is involved."""
    if len(s) > 80:
        raise _ExprError("too long")
    toks = _tokens(s)
    if not toks:
        raise _ExprError("empty")
    i = [0]

    def peek():
        return toks[i[0]] if i[0] < len(toks) else None

    def take():
        t = peek()
        i[0] += 1
        return t

    def expr(depth):
        if depth > 8:
            raise _ExprError("too deeply nested")
        v = term(depth)
        while peek() in ("+", "-"):
            op = take()
            r = term(depth)
            v = _bin(v, op, r)
        return v

    def term(depth):
        v = factor(depth)
        while peek() == "*":
            take()
            v = _bin(v, "*", factor(depth))
        if peek() == "/":
            take()
            v = _bin(v, "/", factor(depth))
            if peek() in ("/", "*"):
                raise _ExprError("ambiguous chained division: add parentheses")
        return v

    def factor(depth):
        sign = 1
        while peek() in ("+", "-"):
            sign = -sign if take() == "-" else sign
            break
        v = atom(depth)
        return (-v[0], -v[1] if v[1] is not None else None) if sign < 0 else v

    def atom(depth):
        t = take()
        if t is None:
            raise _ExprError("incomplete")
        if t == "(":
            v = expr(depth + 1)
            if take() != ")":
                raise _ExprError("missing )")
            return v
        if t == "pi":
            return (math.pi, None)
        if t == "sqrt":
            if peek() == "(":
                take()
                v = expr(depth + 1)
                if take() != ")":
                    raise _ExprError("missing )")
            else:
                n = take()
                if n is None or not re.match(r"^(\d+\.?\d*|\.\d+)$", n):
                    raise _ExprError("sqrt needs a number or parentheses")
                v = (float(n), Fraction(n))
            if v[0] < 0:
                raise _ExprError("negative radicand")
            return (math.sqrt(v[0]), None)
        if re.match(r"^(\d+\.?\d*|\.\d+)$", t):
            return (float(t), Fraction(t))
        raise _ExprError(f"unexpected {t!r}")

    def _bin(a, op, b):
        if op == "+":
            return (a[0] + b[0], a[1] + b[1] if a[1] is not None and b[1] is not None else None)
        if op == "-":
            return (a[0] - b[0], a[1] - b[1] if a[1] is not None and b[1] is not None else None)
        if op == "*":
            return (a[0] * b[0], a[1] * b[1] if a[1] is not None and b[1] is not None else None)
        if abs(b[0]) < 1e-300:
            raise _ExprError("division by zero")
        return (a[0] / b[0], a[1] / b[1] if a[1] is not None and b[1] is not None else None)

    v = expr(0)
    if i[0] != len(toks):
        raise _ExprError("unexpected trailing text")
    return v


@dataclass(frozen=True)
class ParsedNumber:
    value: float | None
    error: str | None = None
    exact: Fraction | None = None   # set for decimals and fractions typed exactly; None for roots

    @property
    def ok(self) -> bool:
        return self.value is not None


def parse_real(text: str | None, label: str = "value") -> ParsedNumber:
    s = (text or "").strip()
    if not s:
        return ParsedNumber(None, f"{label}: enter a number.")
    try:
        if re.match(_DEC, s):
            v = float(s)
            exact = Fraction(s) if "e" not in s.lower() else None
        elif (m := re.match(_FRAC, s)):
            if int(m.group(2)) == 0:
                return ParsedNumber(None, f"{label}: the denominator cannot be 0.")
            exact = Fraction(int(m.group(1)), int(m.group(2)))
            v = float(exact)
        elif (m := re.match(_PI, s)):
            d = int(m.group(3)) if m.group(3) else 1
            if d == 0:
                return ParsedNumber(None, f"{label}: the denominator cannot be 0.")
            v = (-1 if m.group(1) == "-" else 1) * (float(m.group(2)) if m.group(2) else 1.0) * math.pi / d
            exact = None
        elif (m := re.match(_ROOT, s)):
            n = float(m.group(2))
            d = int(m.group(3)) if m.group(3) else 1
            if d == 0:
                return ParsedNumber(None, f"{label}: the denominator cannot be 0.")
            v = (-1 if m.group(1) == "-" else 1) * math.sqrt(n) / d
            exact = None
        else:
            try:
                v, exact = _eval_expr(s)
            except _ExprError as e:
                if "division by zero" in str(e):
                    return ParsedNumber(None, f"{label}: the denominator cannot be 0.")
                return ParsedNumber(None, f"{label}: use a decimal (0.75), a fraction (3/4), sqrt(n)/d, pi/2 or a simple expression such as 1/sqrt(2) or (4+sqrt(3))/8; got {s!r}.")
    except (ValueError, OverflowError):
        return ParsedNumber(None, f"{label}: {s!r} is not a valid number.")
    if not math.isfinite(v):
        return ParsedNumber(None, f"{label}: the value must be finite.")
    return ParsedNumber(v, None, exact)


@dataclass(frozen=True)
class ParsedComplex:
    value: complex | None
    errors: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.value is not None


def parse_complex_pair(re_text: str | None, im_text: str | None, label: str = "amplitude") -> ParsedComplex:
    """Real and imaginary parts from two separate fields. An empty imaginary field is an error, not an implied 0."""
    r = parse_real(re_text, f"{label} (real part)")
    i = parse_real(im_text, f"{label} (imaginary part)")
    errs = tuple(e for e in (r.error, i.error) if e)
    return ParsedComplex(None, errs) if errs else ParsedComplex(complex(r.value, i.value))


def parse_fields(texts: dict[str, str | None], labels: dict[str, str] | None = None) -> tuple[dict[str, float], dict[str, str]]:
    """Parse several named real fields; returns (values, errors) so a gate can show field-specific feedback."""
    values, errors = {}, {}
    for k, t in texts.items():
        p = parse_real(t, (labels or {}).get(k, k))
        if p.ok:
            values[k] = p.value
        else:
            errors[k] = p.error
    return values, errors


# --- Streamlit widgets -----------------------------------------------------------------------------------------
def real_field(label: str, key: str, placeholder: str = "number, e.g. 3/4"):
    """Labelled text field (keyboard accessible). Returns (text, ParsedNumber); shows the field-specific error when text was entered."""
    import streamlit as st
    text = st.text_input(label.replace("||", "\\|\\|"), key=key, placeholder=placeholder)
    p = parse_real(text, label)
    if text.strip() and not p.ok:
        st.caption("Input problem: " + p.error)
    return text, p


def complex_field(label: str, key: str):
    """Two labelled fields (real, imaginary). Returns ParsedComplex."""
    import streamlit as st
    a, b = st.columns(2)
    re_t = a.text_input(f"{label}: real part", key=key + "_re", placeholder="e.g. 3/4")
    im_t = b.text_input(f"{label}: imaginary part", key=key + "_im", placeholder="e.g. 3/4")
    p = parse_complex_pair(re_t, im_t, label)
    if (re_t.strip() or im_t.strip()) and not p.ok:
        st.caption("Input problem: " + " ".join(p.errors))
    return p
