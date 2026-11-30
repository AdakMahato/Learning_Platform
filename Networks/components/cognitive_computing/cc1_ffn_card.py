"""Cognitive Computing Arc 1 - the versioned neural-model card (pure; no Streamlit). Stored through the platform's generic course-artifact
API under its OWN key; Arc 0's Blueprint schema is untouched.

Trust model: the card stores only what the learner produced (gate answers, experiment inputs) plus the canonical model parameters.
Every derived value - experiment before/after scores, XOR evidence flags, interpretation, the stage, every completion check - is
recomputed from that evidence on load/import. A stored or imported "validated" flag is never read.
"""

from __future__ import annotations

import copy
import json
import math
from typing import Any

from components.cognitive_computing import cc1_ffn_gates as G
from components.cognitive_computing import cc1_ffn_model as m

COURSE_ID = "cognitive_computing"
ARTIFACT_KEY = "cc1_feedforward_model_card"
KIND = "cc1_feedforward_model_card"
SCHEMA = 1
ARC = "CC1"
MAX_BYTES = 200_000
MAX_EXPERIMENTS = 5
STAGE_IN_PROGRESS, STAGE_HANDOVER = "cc1_in_progress", "cc1_handover"
_TOP_KEYS = {"artifact_kind", "schema_version", "course_id", "arc", "current_stage", "model", "gate_evidence", "experiments", "xor_evidence", "interpretation"}


def default_card() -> Card:
    return recompute({"artifact_kind": KIND, "schema_version": SCHEMA, "course_id": COURSE_ID, "arc": ARC, "current_stage": STAGE_IN_PROGRESS,
                      "model": m.network_to_card(m.CANONICAL), "gate_evidence": {}, "experiments": [],
                      "xor_evidence": {}, "interpretation": {}})


Card = dict[str, Any]


# --- sanitising ------------------------------------------------------------------------------------------------------------------------

def _clean_value(v: Any) -> Any:
    """JSON-safe primitive, short string, finite number, or a short list of those; anything else is dropped (None)."""
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    if isinstance(v, str):
        return v[:200]
    if isinstance(v, (list, tuple)):
        out = [_clean_value(x) for x in list(v)[:20]]
        return [x for x in out if x is not None]
    return None


def _clean_answers(gate_id: str, answers: Any, card: Card | None) -> dict:
    if not isinstance(answers, dict):
        return {}
    allowed = {f.id for f in G.gate_fields(G.GATES[gate_id], card)}
    out = {}
    for k, v in answers.items():
        if k in allowed:
            cv = _clean_value(v)
            if cv is not None:
                out[k] = cv
    return out


def _clean_experiment(e: Any) -> dict | None:
    if not isinstance(e, dict):
        return None
    pid, value, inputs = e.get("parameter"), e.get("value"), e.get("inputs")
    if not isinstance(pid, str) or not isinstance(inputs, list) or isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if pid not in m.parameter_ids() or not math.isfinite(value) or not all(isinstance(p, str) and p in m.CANONICAL_POINTS for p in inputs):
        return None
    exp = {"parameter": pid, "value": float(value), "inputs": list(dict.fromkeys(inputs))[:6],
           "prediction": e.get("prediction") if e.get("prediction") in ("increase", "decrease", "unchanged") else None}
    return exp if G.experiment_outcome(exp) is not None else None


def normalize(raw: Any) -> tuple[Card, list[str]]:
    """Coerce stored/imported data into a trusted card; returns (card, warnings). Raises ValueError for fatal structure problems."""
    warnings: list[str] = []
    if not isinstance(raw, dict):
        raise ValueError("the card must be a JSON object")
    if raw.get("artifact_kind") != KIND:
        raise ValueError(f"wrong artifact kind: expected {KIND!r}")
    if raw.get("course_id") != COURSE_ID:
        raise ValueError("this card belongs to a different course")
    if raw.get("schema_version") != SCHEMA:
        raise ValueError(f"unsupported schema version {raw.get('schema_version')!r} (supported: {SCHEMA})")
    model = raw.get("model")
    if not isinstance(model, dict):
        raise ValueError("the card has no model")
    try:
        net = m.network_from_card(model)                       # shape + finiteness validation; raises ShapeError/ValueError/KeyError
    except (ValueError, KeyError, TypeError, IndexError) as e:
        raise ValueError(f"invalid model parameters: {e}") from e
    if not m.is_canonical(net):
        raise ValueError("model parameters differ from the canonical teaching network (Arc 1 cards describe that network)")
    card = default_card()
    unknown = set(raw) - _TOP_KEYS
    if unknown:
        warnings.append(f"ignored unknown field(s): {', '.join(sorted(str(u) for u in unknown)[:5])}")
    exps = raw.get("experiments")
    if isinstance(exps, list):
        card["experiments"] = [x for x in (_clean_experiment(e) for e in exps[:MAX_EXPERIMENTS]) if x]
        if len(card["experiments"]) != len(exps[:MAX_EXPERIMENTS]):
            warnings.append("some experiments were invalid and were dropped")
    ev = raw.get("gate_evidence")
    if isinstance(ev, dict):
        for gid, rec in ev.items():
            if gid in G.GATES and isinstance(rec, dict):
                card["gate_evidence"][gid] = {"answers": _clean_answers(gid, rec.get("answers"), card)}
    return recompute(card), warnings


# --- derived state -----------------------------------------------------------------------------------------------------------------------

def gate_answers(card: Card, gate_id: str) -> dict:
    return ((card.get("gate_evidence") or {}).get(gate_id) or {}).get("answers") or {}


def gate_passed(card: Card, gate_id: str) -> bool:
    rec = (card.get("gate_evidence") or {}).get(gate_id)
    if not rec:
        return False
    return bool(G.check_gate(gate_id, rec.get("answers"), card)["passed"])


def arc_checks(card: Card) -> dict[str, bool]:
    """The eight capstone checks, recomputed from evidence on every call."""
    P = lambda *ids: all(gate_passed(card, g) for g in ids)          # noqa: E731
    return {
        "neuron weighted sum, bias and activation": P("m1_hand", "m1_check"),
        "activation functions and roles": P("m3_roles", "m3_reason"),
        "hidden-layer forward pass with intermediate values": P("m5_indep", "m8_numeric"),
        "score vs calibrated probability": P("m3_score", "m5_read", "m8_claims"),
        "controlled parameter experiment": P("m6_surprise", "m6_record") and bool(card.get("experiments")),
        "XOR limit and nonlinear construction": P("m7_proof", "m7_exec", "m7_transfer"),
        "specific limitation and next experiment": P("m8_limits"),
        "valid, saved model card": P("m8_arch", "m8_save") and is_valid(card),
    }


def is_valid(card: Card) -> bool:
    try:
        return (card.get("artifact_kind") == KIND and card.get("schema_version") == SCHEMA and card.get("course_id") == COURSE_ID
                and m.is_canonical(m.network_from_card(card["model"])))
    except Exception:
        return False


def recompute(card: Card) -> Card:
    """Rebuild every derived field from the evidence (experiment results, XOR flags, interpretation, stage)."""
    card = dict(card)
    exps = []
    for e in card.get("experiments") or []:
        out = G.experiment_outcome(e)
        if out:
            exps.append({**{k: e[k] for k in ("parameter", "value", "inputs", "prediction")}, "results": [
                {"input": r["input"], "before": round(r["before"], 6), "after": round(r["after"], 6)} for r in out["rows"]], "observation": out["observation"]})
    card["experiments"] = exps
    limits = gate_answers(card, "m8_limits")
    card["xor_evidence"] = {"four_rows_checked": gate_passed(card, "m7_exec"), "linear_limitation_explained": gate_passed(card, "m7_proof") and gate_passed(card, "m7_transfer")}
    card["interpretation"] = {"score_is_calibrated_probability": False,
                              "limitations": list(limits.get("limits") or []) if gate_passed(card, "m8_limits") else [],
                              "next_experiment": limits.get("next") if gate_passed(card, "m8_limits") else None}
    card["current_stage"] = STAGE_HANDOVER if (gate_passed(card, "m8_dossier") and all(arc_checks(card).values())) else STAGE_IN_PROGRESS
    return card


# --- updates (pure: card in, card out) -------------------------------------------------------------------------------------------------------

def record_gate(card: Card, gate_id: str, answers: dict) -> tuple[Card, dict]:
    """Validate; store the learner's answers only when the gate passes. The result is always returned for feedback."""
    result = G.check_gate(gate_id, answers, card)
    if not result["passed"]:
        return card, result
    new = copy.deepcopy(card)
    new.setdefault("gate_evidence", {})[gate_id] = {"answers": _clean_answers(gate_id, answers, card)}
    new = recompute(new)
    return new, G.check_gate(gate_id, new["gate_evidence"][gate_id]["answers"], new)


def record_experiment(card: Card, parameter: str, value: float, inputs: list[str], prediction: str | None = None) -> tuple[Card, str | None]:
    """Append a controlled experiment (one parameter, >= 2 canonical inputs). Returns (card, error message or None)."""
    exp = _clean_experiment({"parameter": parameter, "value": value, "inputs": inputs, "prediction": prediction})
    if exp is None:
        return card, "Change exactly one parameter to a different value (within range) and choose at least two of the canonical inputs."
    new = copy.deepcopy(card)
    new["experiments"] = (list(new.get("experiments") or []) + [exp])[-MAX_EXPERIMENTS:]
    # Evidence that depended on the previous experiment must be re-earned for the new one.
    new.get("gate_evidence", {}).pop("m6_record", None)
    return recompute(new), None


# --- export / import ----------------------------------------------------------------------------------------------------------------------

def export_json(card: Card) -> str:
    return json.dumps(card, indent=2, sort_keys=True)


def parse_import(raw: bytes | str) -> dict[str, Any]:
    """Validate an uploaded card WITHOUT touching saved work. Returns {ok, artifact, errors, warnings, preview}."""
    try:
        data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
        if len(data) > MAX_BYTES:
            return {"ok": False, "errors": [f"file is too large (limit {MAX_BYTES // 1000} KB)"], "warnings": [], "artifact": None, "preview": None}
        parsed = json.loads(data.decode("utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"non-finite number {c}")))
        card, warnings = normalize(parsed)
    except (ValueError, UnicodeDecodeError, RecursionError) as e:
        return {"ok": False, "errors": [str(e)], "warnings": [], "artifact": None, "preview": None}
    checks = arc_checks(card)
    return {"ok": True, "errors": [], "warnings": warnings, "artifact": card,
            "preview": {"gates_validated": sum(1 for g in G.GATES if gate_passed(card, g)), "gates_total": len(G.GATES),
                        "experiments": len(card["experiments"]), "checks_passed": sum(checks.values()), "checks_total": len(checks), "stage": card["current_stage"]}}
