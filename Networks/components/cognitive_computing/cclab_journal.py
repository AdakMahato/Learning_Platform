"""Shared, pure learner-artifact (journal/labbook) engine for Cognitive Computing Arcs 5-8 (no Streamlit).

One `ArcSpec` per arc declares its artifact key, its gates, how gates group into the eight evidence checks and a `derive` hook that rebuilds every derived field from the
deterministic engine. `make_journal(spec)` returns the arc's journal API.

Trust model: the artifact stores only what the learner produced - validated gate answers. Every derived field (predictions, gradients, traces, metrics, summaries), every completion
check and the stage are recomputed on load/import; a stored or imported 'validated' flag, check result or metric is never read. Import is size-limited, rejects non-finite numbers
and the wrong schema/course/arc, drops unknown keys, never migrates silently, and is staged for preview by the Streamlit state module before it can replace saved work."""

from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Callable

from components.cognitive_computing.cclab_gates import GateSet

COURSE_ID = "cognitive_computing"
SCHEMA = 1
MAX_BYTES = 100_000
BASE_KEYS = ("artifact_kind", "schema_version", "course_id", "arc", "current_stage", "gate_evidence", "completion_evidence", "updated_at")
Journal = dict[str, Any]


@dataclass(frozen=True)
class ArcSpec:
    arc: str                                                    # "CC5"
    key: str                                                    # artifact key AND kind, e.g. "cc5_error_trail_labbook"
    gates: GateSet
    groups: dict[int, tuple[str, ...]]                          # check index -> gate ids that must all validate
    check_names: tuple[str, ...]                                # the eight evidence checks (index-aligned with `groups`)
    commit_gate: str                                            # the capstone commit gate (validated last; excluded from core checks)
    in_progress_stage: str
    final_stage: str
    saved_check: str = "A valid, saved labbook"
    derived_keys: tuple[str, ...] = ()
    derive: Callable[[Journal, Callable[[str], bool], Callable[[str], dict]], dict] | None = None
    prediction_gates: tuple[tuple[str, str], ...] = ()          # (gate id, field id) pairs that record a hypothesis
    order: tuple[str, ...] = ()                                 # fixed processing order of gate ids when a later gate's key reads an earlier answer


def _clean_value(v: Any, depth: int = 0) -> Any:
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    if isinstance(v, str):
        return v[:200]
    if isinstance(v, (list, tuple)):
        out = [_clean_value(x, depth + 1) for x in list(v)[:20]]
        return [x for x in out if x is not None]
    if isinstance(v, dict) and depth < 1:                       # a 'rows' answer: {row id: value}
        out = {str(k)[:40]: _clean_value(x, depth + 1) for k, x in list(v.items())[:30]}
        return {k: x for k, x in out.items() if x is not None}
    return None


def _has_nonfinite(v: Any, depth: int = 0) -> bool:
    if depth > 60:
        raise RecursionError("nesting too deep")
    if isinstance(v, float):
        return not math.isfinite(v)
    if isinstance(v, dict):
        return any(_has_nonfinite(x, depth + 1) for x in v.values())
    if isinstance(v, (list, tuple)):
        return any(_has_nonfinite(x, depth + 1) for x in v)
    return False


def make_journal(spec: ArcSpec) -> SimpleNamespace:
    G = spec.gates
    top_keys = set(BASE_KEYS) | set(spec.derived_keys)
    all_groups = {g for grp in spec.groups.values() for g in grp}
    assert all_groups | {spec.commit_gate} == set(G.gates), "every gate must belong to exactly one evidence check or be the commit gate"
    assert len(spec.check_names) == len(spec.groups) == 8 and set(spec.groups) == set(range(8))
    order = spec.order or tuple(G.gates)

    def default_journal() -> Journal:
        return recompute({"artifact_kind": spec.key, "schema_version": SCHEMA, "course_id": COURSE_ID, "arc": spec.arc, "current_stage": spec.in_progress_stage, "gate_evidence": {}})

    def gate_answers(jr: Journal, gate_id: str) -> dict:
        return ((jr.get("gate_evidence") or {}).get(gate_id) or {}).get("answers") or {}

    def gate_passed(jr: Journal, gate_id: str) -> bool:
        rec = (jr.get("gate_evidence") or {}).get(gate_id)
        return bool(rec) and bool(G.check(gate_id, rec.get("answers"), jr)["passed"])

    def core_checks(jr: Journal) -> dict[str, bool]:
        """The eight evidence checks, recomputed from stored answers on every call."""
        return {spec.check_names[i]: all(gate_passed(jr, g) for g in grp) for i, grp in spec.groups.items()}

    def is_valid(jr: Journal) -> bool:
        return jr.get("artifact_kind") == spec.key and jr.get("schema_version") == SCHEMA and jr.get("course_id") == COURSE_ID and jr.get("arc") == spec.arc

    def arc_checks(jr: Journal) -> dict[str, bool]:
        out = core_checks(jr)
        out[spec.saved_check] = gate_passed(jr, spec.commit_gate) and is_valid(jr)
        return out

    def recompute(jr: Journal) -> Journal:
        """Rebuild every derived field from the evidence (summaries, traces, checks, stage). Nothing derived is ever read back from storage."""
        jr = {k: v for k, v in jr.items() if k in BASE_KEYS}
        P = lambda g: gate_passed(jr, g)                            # noqa: E731
        A = lambda g: gate_answers(jr, g)                           # noqa: E731
        if spec.derive is not None:
            derived = spec.derive(jr, P, A)
            assert set(derived) <= set(spec.derived_keys), set(derived) - set(spec.derived_keys)
            jr.update(derived)
        checks = arc_checks(jr)
        jr["completion_evidence"] = {k: bool(v) for k, v in checks.items()}
        jr["current_stage"] = spec.final_stage if all(checks.values()) else spec.in_progress_stage
        jr.pop("updated_at", None)
        return jr

    def _clean_answers(gate_id: str, answers: Any, jr: Journal | None) -> dict:
        if not isinstance(answers, dict):
            return {}
        allowed = {f.id for f in G.fields(gate_id, jr)}
        out = {}
        for k, v in answers.items():
            if k in allowed:
                cv = _clean_value(v)
                if cv is not None:
                    out[k] = cv
        return out

    def normalize(raw: Any) -> tuple[Journal, list[str]]:
        """Coerce stored/imported data into a trusted journal; returns (journal, warnings). Raises ValueError for fatal structure problems."""
        warnings: list[str] = []
        if not isinstance(raw, dict):
            raise ValueError("the artifact must be a JSON object")
        if raw.get("artifact_kind") != spec.key:
            raise ValueError(f"wrong artifact kind: expected {spec.key!r}")
        if raw.get("course_id") != COURSE_ID:
            raise ValueError("this artifact belongs to a different course")
        if raw.get("arc") != spec.arc:
            raise ValueError(f"this artifact belongs to a different arc (expected {spec.arc!r})")
        if raw.get("schema_version") != SCHEMA:
            raise ValueError(f"unsupported schema version {raw.get('schema_version')!r} (supported: {SCHEMA})")
        jr = {"artifact_kind": spec.key, "schema_version": SCHEMA, "course_id": COURSE_ID, "arc": spec.arc, "current_stage": spec.in_progress_stage, "gate_evidence": {}}
        unknown = set(raw) - top_keys
        if unknown:
            warnings.append(f"ignored unknown field(s): {', '.join(sorted(str(u) for u in unknown)[:5])}")
        ev = raw.get("gate_evidence")
        if isinstance(ev, dict):
            for gid in order:                                       # fixed order: a later gate's key may read an earlier answer (e.g. capstone settings)
                rec = ev.get(gid)
                if isinstance(rec, dict):
                    jr["gate_evidence"][gid] = {"answers": _clean_answers(gid, rec.get("answers"), jr)}
        return recompute(jr), warnings

    def record_gate(jr: Journal, gate_id: str, answers: dict) -> tuple[Journal, dict]:
        """Validate; store the learner's answers only when the gate passes. The result is always returned for feedback."""
        result = G.check(gate_id, answers, jr)
        if not result["passed"]:
            return jr, result
        new = copy.deepcopy(jr)
        new.setdefault("gate_evidence", {})[gate_id] = {"answers": _clean_answers(gate_id, answers, jr)}
        new = recompute(new)
        return new, G.check(gate_id, new["gate_evidence"][gate_id]["answers"], new)

    def export_json(jr: Journal) -> str:
        return json.dumps(jr, indent=2, sort_keys=True)

    def parse_import(raw: bytes | str) -> dict[str, Any]:
        """Validate an uploaded artifact WITHOUT touching saved work. Returns {ok, artifact, errors, warnings, preview}."""
        def fail(msg: str) -> dict[str, Any]:
            return {"ok": False, "errors": [msg], "warnings": [], "artifact": None, "preview": None}
        try:
            data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
            if len(data) > MAX_BYTES:
                return fail(f"file is too large (limit {MAX_BYTES // 1000} KB)")
            parsed = json.loads(data.decode("utf-8"), parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"non-finite number {c}")))
            if _has_nonfinite(parsed):
                return fail("non-finite number in the file")
            jr, warnings = normalize(parsed)
        except (ValueError, UnicodeDecodeError, RecursionError) as e:
            return fail(str(e))
        checks = arc_checks(jr)
        return {"ok": True, "errors": [], "warnings": warnings, "artifact": jr,
                "preview": {"gates_validated": sum(1 for g in G.gates if gate_passed(jr, g)), "gates_total": len(G.gates), "checks_passed": sum(checks.values()),
                            "checks_total": len(checks), "stage": jr["current_stage"]}}

    return SimpleNamespace(spec=spec, COURSE_ID=COURSE_ID, ARTIFACT_KEY=spec.key, KIND=spec.key, SCHEMA=SCHEMA, ARC=spec.arc, MAX_BYTES=MAX_BYTES, CHECK_NAMES=spec.check_names,
                           CHECK_SAVED=spec.saved_check, STAGE_IN_PROGRESS=spec.in_progress_stage, STAGE_FINAL=spec.final_stage, PREDICTION_GATES=spec.prediction_gates,
                           TOP_KEYS=frozenset(top_keys), default_journal=default_journal, gate_answers=gate_answers, gate_passed=gate_passed, core_checks=core_checks,
                           is_valid=is_valid, arc_checks=arc_checks, recompute=recompute, normalize=normalize, record_gate=record_gate, export_json=export_json,
                           parse_import=parse_import, clean_answers=_clean_answers)


def rounded(v: float | None, n: int = 6) -> float | None:
    return None if v is None else round(float(v), n)


def predictions(spec: ArcSpec, P: Callable[[str], bool], A: Callable[[str], dict]) -> list[dict]:
    """The recorded hypotheses (a prediction gate stores the learner's choice; it is never graded)."""
    return [{"gate": g, "value": A(g).get(f)} for g, f in spec.prediction_gates if P(g)]
