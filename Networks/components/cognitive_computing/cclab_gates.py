"""Shared, pure gate plumbing for Cognitive Computing Arcs 5-8 (no Streamlit). A gate is data (fields, accepted answers, diagnostic feedback, staged hints, worked path)
plus a pure checker. Each arc owns a `GateSet`; answer keys are computed inside that arc's own gate module from its engine/oracle and stay server-side. Field primitives come
from the frozen, importable Arc 0 gate module rather than being duplicated; this module only adds the registry, the field constructors and the shared checker."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from components.cognitive_computing.aster_gates import MISSING, OK, WRONG, Field, O
from components.cognitive_computing.aster_gates import _check_field as _aster_check_field

Card = dict[str, Any]
TOL = 0.002
_SCALAR = (str, int, float)


def check_field(f: Field, answers: dict) -> dict:
    """The Arc 0 field checker behind a type guard: a stored or imported answer of the wrong shape (a list where a choice belongs, a dict where a number belongs...) is a wrong answer, never an
    exception. The wrapped checker itself is unchanged."""
    v = answers.get(f.id)
    if f.kind == "single" and v not in (None, "") and not (isinstance(v, _SCALAR) and not isinstance(v, bool)):
        return {"state": WRONG, "message": "That answer is not in a valid format."}
    if f.kind == "multi" and v not in (None, "", []) and not (isinstance(v, (list, tuple, set, frozenset)) and all(isinstance(x, _SCALAR) and not isinstance(x, bool) for x in v)):
        return {"state": WRONG, "message": "That selection is not in a valid format."}
    if f.kind == "number" and v not in (None, "") and (isinstance(v, bool) or not isinstance(v, _SCALAR)):
        return {"state": WRONG, "message": "Enter a number."}
    if f.kind == "rows" and v not in (None, "", {}, []) and not (isinstance(v, dict) and all(isinstance(r, str) and (x is None or (isinstance(x, _SCALAR) and not isinstance(x, bool))) for r, x in v.items())):
        return {"state": WRONG, "message": "That answer is not in a valid format.", "rows": {}}
    if f.kind == "rows" and not isinstance(v, dict):
        answers = {**answers, f.id: {}}
    return _aster_check_field(f, answers)

__all__ = ["Card", "Gate", "GateSet", "MISSING", "OK", "WRONG", "Field", "O", "TOL", "num", "one", "many", "any_choice", "match", "hint", "f4", "check_field", "bounded", "whole"]


@dataclass(frozen=True)
class Gate:
    id: str
    mission: str
    title: str
    prompt: str
    fields: tuple[Field, ...] = ()
    hints: tuple[str, ...] = ()
    worked: str = ""
    pass_message: str = "Validated."
    fields_for: Callable[[Card | None], tuple[Field, ...]] | None = None
    custom: Callable[[dict, Card | None], dict] | None = None


class GateSet:
    """The gates of one arc plus the pure checker. `check` never trusts the caller: a missing field never passes."""

    def __init__(self, arc: str) -> None:
        self.arc = arc
        self.gates: dict[str, Gate] = {}

    def add(self, gate_id: str, mission: str, title: str, prompt: str, fields: tuple[Field, ...] = (), *, hints: tuple[str, ...] = (), worked: str = "",
            pass_message: str = "Validated.", fields_for: Callable[[Card | None], tuple[Field, ...]] | None = None, custom: Callable[[dict, Card | None], dict] | None = None) -> Gate:
        assert gate_id not in self.gates, gate_id
        assert mission.startswith(self.arc + "-"), (gate_id, mission)
        g = Gate(gate_id, mission, title, prompt, tuple(fields), tuple(hints), worked, pass_message, fields_for, custom)
        self.gates[gate_id] = g
        return g

    def fields(self, gate: Gate | str, card: Card | None = None) -> tuple[Field, ...]:
        g = self.gates[gate] if isinstance(gate, str) else gate
        return g.fields_for(card) if g.fields_for else g.fields

    def check(self, gate_id: str, answers: dict | None, card: Card | None = None) -> dict:
        """Pure validation: {passed, fields: {fid: {state, message}}, messages, answered}."""
        gate = self.gates[gate_id]
        answers = dict(answers or {})
        results = {f.id: check_field(f, answers) for f in self.fields(gate, card)}
        ok = bool(results) and all(r["state"] == OK for r in results.values())
        messages: list[str] = []
        if gate.custom is not None:
            extra = gate.custom(answers, card)
            results.update(extra.get("fields", {}))
            messages.extend(extra.get("messages", []))
            ok = bool(results) and all(r["state"] == OK for r in results.values()) and bool(extra.get("ok", True))
        answered = any(r["state"] != MISSING for r in results.values())
        return {"passed": bool(ok), "fields": results, "messages": messages, "answered": answered}


# --- field constructors ---------------------------------------------------------------------------------------------------------------------------

def num(fid: str, label: str, answer: float, tol: float = TOL, wrong: str = "That value is not right - recheck this step.", fb: Callable[[float, dict], str | None] | None = None, unit: str = "") -> Field:
    return Field(id=fid, label=label, kind="number", answer=float(answer), tol=tol, wrong=wrong, number_feedback=fb, unit=unit)


def one(fid: str, label: str, options, answer, wrong: str = "Not quite - think about what this step really does.", feedback: dict | None = None) -> Field:
    return Field(id=fid, label=label, kind="single", options=tuple(options), answer=answer, wrong=wrong, feedback=feedback or {})


def many(fid: str, label: str, options, answer, wrong: str = "Check your selection again.", feedback: dict | None = None, lo: int = 1, hi: int = 99) -> Field:
    return Field(id=fid, label=label, kind="multi", options=tuple(options), answer=frozenset(answer), wrong=wrong, feedback=feedback or {}, min_select=lo, max_select=hi)


def any_choice(fid: str, label: str, options) -> Field:
    """A recorded prediction/hypothesis: every option is accepted (it is committed, then compared with the evidence), but an unanswered field never passes."""
    return Field(id=fid, label=label, kind="single", options=tuple(options), answer=frozenset(v for v, _ in options))


def match(fid: str, label: str, rows, options, answer: dict, wrong: str = "At least one pairing is wrong - recheck each row.", feedback: dict | None = None) -> Field:
    """A 'rows' field: every row needs one value from `options` (pairing, ordering by position, classification)."""
    return Field(id=fid, label=label, kind="rows", options=tuple(options), rows=tuple(rows), answer=dict(answer), wrong=wrong, feedback=feedback or {})


def hint(msg: str) -> Callable[[float, dict], str]:
    return lambda x, a: msg


def f4(v: float, n: int = 4) -> str:
    return f"{v:.{n}f}"

def bounded(fid: str, label: str, lo: float, hi: float, unit: str = "") -> Field:
    """A free choice inside a declared range: any value in [lo, hi] is accepted; there is no answer key, only the bounds."""
    return Field(id=fid, label=label, kind="number", answer=(lo + hi) / 2.0, tol=(hi - lo) / 2.0, wrong=f"Choose a value between {lo:g} and {hi:g}.", unit=unit)


def whole(*fids: str):
    """A custom checker requiring whole-number answers for the named number fields."""
    def custom(answers: dict, card: Card | None) -> dict:
        bad = {}
        for fid in fids:
            v = answers.get(fid)
            try:
                if v is not None and abs(float(v) - round(float(v))) > 1e-9:
                    bad[fid] = {"state": WRONG, "message": "Use a whole number for this setting."}
            except (TypeError, ValueError):
                bad[fid] = {"state": WRONG, "message": "Enter a number."}
        return {"ok": not bad, "fields": bad}
    return custom
