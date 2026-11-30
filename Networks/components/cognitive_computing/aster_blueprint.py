"""The Aster Cognitive Systems Blueprint: schema, sanitising, recording and verification. Pure (no Streamlit).

Persistence plumbing (hydrate / save / export / import) lives in aster_state.py. Everything here operates on plain JSON-safe dicts.

Trust model: nothing derived is trusted from storage. Gate evidence stores the learner's compact ANSWERS; completion is recomputed with
aster_gates.check_gate on every load. Calculations, policy runs and the `validated` flag are recomputed from canonical data.
"""

from __future__ import annotations

import copy
import json
from typing import Any

from components.cognitive_computing import aster_architecture as arch
from components.cognitive_computing import aster_evidence as ev
from components.cognitive_computing import aster_gates as gates
from components.cognitive_computing import aster_model as model
from components.cognitive_computing import aster_scenarios as sc

COURSE_ID = "cognitive_computing"
ARTIFACT_KEY = "aster_cognitive_system"
ARTIFACT_KIND = "aster_cognitive_system_blueprint"
SCHEMA_VERSION = 1
STAGE_IN_PROGRESS = "arc0_in_progress"
STAGE_BASELINE = "arc0_baseline"
MAX_IMPORT_BYTES = 200_000
MAX_STR = 600
MAX_LIST = 60

_TOP_KEYS = ("schema_version", "artifact_kind", "course_id", "current_stage", "revision", "task", "initial_hypothesis", "evidence_ledger",
             "baseline_rule", "calculations", "architecture", "policy_experiment", "capability_gaps", "limitations", "open_questions",
             "counterexample", "revised_hypothesis", "design_improvement", "reflection", "gate_evidence", "arc0_handover")

_LIMITATION_FOR_CASE = {"A": "single_sensor_overalert", "B": "threshold_blind_spot"}
_LIMITATION_FOR_FAIL = {"multi_channel": "multi_channel_failure", "misleading_report": "misleading_report", "delayed_ts": "delayed_timestamps",
                        "unseen": "unseen_pattern", "poor_threshold": "poor_threshold"}
_LIMITATION_FOR_E = {"unknown_unresolved": "policy_unknown_unresolved", "illustrative": "illustrative_thresholds", "few_signals": "few_signals"}


def default_blueprint() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION, "artifact_kind": ARTIFACT_KIND, "course_id": COURSE_ID,
        "current_stage": STAGE_IN_PROGRESS, "revision": 0,
        "task": {"name": "Aster equipment-room incident triage",
                 "objective": "route incomplete sensor evidence to a defensible next step",
                 "scope_note": "fictional educational scenario; not safety-certified"},
        "initial_hypothesis": {"scenario_id": "A", "status": None, "evidence_ids": [], "requested_checks": [], "recorded": False},
        "evidence_ledger": [],
        "baseline_rule": {"id": "temperature_threshold_v1", "signal": "T07", "operator": ">=", "threshold_c": sc.DEFAULT_THRESHOLD_C,
                          "ignores": [], "recorded": False},
        "calculations": {"sensor_difference_c": None, "temperature_rate_c_per_min": None},
        "architecture": {"nodes": [], "edges": [], "assumptions": []},
        "policy_experiment": {"version": model.POLICY_VERSION, "settings": {}, "scenario_runs": [], "conclusion": None},
        "capability_gaps": [],
        "limitations": [],
        "open_questions": [],
        "counterexample": None,
        "revised_hypothesis": None,
        "design_improvement": None,
        "reflection": None,
        "gate_evidence": {},
        "arc0_handover": {"validated": False, "unseen_case_id": "E", "conclusions": [], "snapshot_revision": None, "basis_revision": None},
    }


# --- sanitising (untrusted input) ----------------------------------------------------------------------------------------------

def _s(v: Any, n: int = MAX_STR) -> str:
    return v[:n] if isinstance(v, str) else ""


def _opt_s(v: Any) -> str | None:
    return _s(v) if isinstance(v, str) else None


def _str_list(v: Any, n: int = MAX_LIST) -> list[str]:
    return [_s(x, 120) for x in v[:n] if isinstance(x, str)] if isinstance(v, list) else []


def _clean_answers(a: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if not isinstance(a, dict):
        return out
    for k, v in list(a.items())[:40]:
        if not isinstance(k, str):
            continue
        k = k[:60]
        if isinstance(v, bool):
            continue
        if isinstance(v, (int, float)):
            if v == v and abs(v) < 1e9:
                out[k] = float(v)
        elif isinstance(v, str):
            out[k] = v[:120]
        elif isinstance(v, list):
            out[k] = [x[:120] for x in v[:20] if isinstance(x, str)]
        elif isinstance(v, dict):
            out[k] = {str(a_)[:60]: b[:120] for a_, b in list(v.items())[:20] if isinstance(b, str)}
    return out


def _clean_gate_evidence(v: Any) -> dict[str, Any]:
    out = {}
    if isinstance(v, dict):
        for gid, entry in v.items():
            if gid in gates.GATES and isinstance(entry, dict):
                out[gid] = {"answers": _clean_answers(entry.get("answers"))}
    return out


def _clean_limits(v: Any) -> list[dict[str, str]]:
    out, seen = [], set()
    if isinstance(v, list):
        for x in v[:MAX_LIST]:
            if isinstance(x, dict) and isinstance(x.get("id"), str) and x["id"] in gates.FAILURE_MODES and x["id"] not in seen:
                seen.add(x["id"])
                out.append({"id": x["id"], "text": gates.FAILURE_MODES[x["id"]], "source": _s(x.get("source"), 20)})
    return out


def _clean_ledger(v: Any) -> list[dict[str, str]]:
    canon = ev.evidence_by_id("A")
    out = []
    if isinstance(v, list):
        for r in v[:40]:
            if isinstance(r, dict) and r.get("id") in canon and r.get("role") in ev.ROLES:
                out.append(ev.ledger_row(canon[r["id"]]))      # re-derive the row from canonical data (never trust stored text)
    return out


def _clean_arch(v: Any) -> dict[str, Any]:
    base = {"nodes": [], "edges": [], "assumptions": []}
    if not isinstance(v, dict):
        return base
    nodes = [n for n in (v.get("nodes") or []) if isinstance(n, dict) and n.get("id") in arch.CATALOG][:arch.MAX_STAGES]
    state = arch.new_state([n["id"] for n in sorted(nodes, key=lambda n: n.get("order", 0) if isinstance(n.get("order", 0), int) else 0)])
    ids = [i for i in state["stages"]]
    if len(set(ids)) == len(ids):
        base.update(arch.to_artifact(state))            # edges are rebuilt from the nodes, never taken from the file
    base["assumptions"] = _str_list(v.get("assumptions"), 10)
    return base


def _clean_policy(v: Any) -> dict[str, Any]:
    base = {"version": model.POLICY_VERSION, "settings": {}, "scenario_runs": [], "conclusion": None}
    if not isinstance(v, dict):
        return base
    try:
        settings = model.validate_settings(v.get("settings") if isinstance(v.get("settings"), dict) else {})
    except (ValueError, TypeError):
        settings = dict(model.DEFAULT_SETTINGS)
    ids = [r.get("scenario_id") for r in (v.get("scenario_runs") or []) if isinstance(r, dict) and r.get("scenario_id") in sc.SCENARIO_IDS]
    base["settings"] = settings if ids else (settings if v.get("settings") else {})
    base["scenario_runs"] = policy_runs(settings, list(dict.fromkeys(ids)))        # recomputed, never trusted
    base["conclusion"] = v.get("conclusion") if v.get("conclusion") in ("better_specified",) else None
    return base


def policy_runs(settings: dict[str, Any], scenario_ids: list[str]) -> list[dict[str, Any]]:
    """Compact, recomputed run records for the Blueprint (no traces, no figures)."""
    runs = []
    for sid in scenario_ids:
        r = model.run_policy_by_id(sid, settings)
        runs.append({"scenario_id": sid, "response": r["response"], "fired_rules": r["fired_rule_ids"],
                     "evidence_used": r["evidence_used"], "unknowns": r["unknowns"]})
    return runs


def normalize(raw: Any) -> tuple[dict[str, Any], list[str]]:
    """Coerce any stored/imported value into a valid current-schema Blueprint, recomputing every derived field. Returns (artifact, warnings).
    Raises ValueError only when `raw` cannot be a Blueprint at all (wrong type / kind / course / schema version)."""
    if not isinstance(raw, dict):
        raise ValueError("a Blueprint must be a JSON object")
    if raw.get("artifact_kind") != ARTIFACT_KIND:
        raise ValueError(f"wrong artifact kind (expected {ARTIFACT_KIND})")
    if raw.get("course_id") != COURSE_ID:
        raise ValueError("this Blueprint belongs to a different course")
    if raw.get("schema_version") != SCHEMA_VERSION:
        raise ValueError(f"unsupported schema version {raw.get('schema_version')!r} (expected {SCHEMA_VERSION})")
    warnings: list[str] = []
    dropped = sorted(set(raw) - set(_TOP_KEYS))
    if dropped:
        warnings.append(f"ignored unknown fields: {', '.join(str(d)[:30] for d in dropped[:5])}")
    art = default_blueprint()
    art["revision"] = raw["revision"] if isinstance(raw.get("revision"), int) and 0 <= raw["revision"] < 10**6 else 0
    task = raw.get("task") if isinstance(raw.get("task"), dict) else {}
    for k in ("name", "objective", "scope_note"):
        if isinstance(task.get(k), str):
            art["task"][k] = _s(task[k], 200)
    art["gate_evidence"] = _clean_gate_evidence(raw.get("gate_evidence"))
    art["evidence_ledger"] = _clean_ledger(raw.get("evidence_ledger"))
    art["architecture"] = _clean_arch(raw.get("architecture"))
    art["policy_experiment"] = _clean_policy(raw.get("policy_experiment"))
    art["limitations"] = _clean_limits(raw.get("limitations"))
    art["open_questions"] = _str_list(raw.get("open_questions"), 20)
    art["capability_gaps"] = [g for g in _str_list(raw.get("capability_gaps"), 12) if g in dict(gates.GATES["m5_save"].fields[0].options)]
    hyp = raw.get("initial_hypothesis") if isinstance(raw.get("initial_hypothesis"), dict) else {}
    if hyp.get("status") in ("confirmed_hazard", "no_hazard", "uncertain_verify"):
        known = set(ev.evidence_by_id("A"))
        art["initial_hypothesis"].update(status=hyp["status"], evidence_ids=[e for e in _str_list(hyp.get("evidence_ids"), 2) if e in known],
                                         requested_checks=[c for c in _str_list(hyp.get("requested_checks"), 2) if c in dict(gates._CHECK_OPTS)],
                                         recorded=bool(hyp.get("recorded")))
    base = raw.get("baseline_rule") if isinstance(raw.get("baseline_rule"), dict) else {}
    art["baseline_rule"]["recorded"] = bool(base.get("recorded"))
    art["baseline_rule"]["ignores"] = [i for i in _str_list(base.get("ignores"), 10) if i in dict(gates._IGN)]
    if isinstance(base.get("threshold_c"), (int, float)) and not isinstance(base.get("threshold_c"), bool) \
            and sc.THRESHOLD_MIN_C <= base["threshold_c"] <= sc.THRESHOLD_MAX_C:
        art["baseline_rule"]["threshold_c"] = float(base["threshold_c"])
    for key in ("counterexample", "revised_hypothesis", "design_improvement", "reflection"):
        if isinstance(raw.get(key), dict):
            art[key] = {k: (_s(v, 120) if isinstance(v, str) else [x for x in v if isinstance(x, str)][:10] if isinstance(v, list) else None)
                        for k, v in list(raw[key].items())[:10] if isinstance(k, str)}
    handover = raw.get("arc0_handover") if isinstance(raw.get("arc0_handover"), dict) else {}
    art["arc0_handover"]["conclusions"] = _str_list(handover.get("conclusions"), 10)
    for k in ("snapshot_revision", "basis_revision"):
        art["arc0_handover"][k] = handover[k] if isinstance(handover.get(k), int) and 0 <= handover[k] < 10**6 else None
    return recompute(art, warnings)


def recompute(art: dict[str, Any], warnings: list[str] | None = None) -> tuple[dict[str, Any], list[str]]:
    """Rebuild every derived/verified field from canonical data and re-checked gate evidence."""
    warnings = list(warnings or [])
    s_a, s_b = sc.get_scenario("A"), sc.get_scenario("B")
    calc = {"sensor_difference_c": None, "temperature_rate_c_per_min": None}
    if gates.gate_passed(art, "m3_delta"):
        calc["sensor_difference_c"] = model.sensor_difference(s_a["t07"], s_a["t03"])
    if gates.gate_passed(art, "m3_rate"):
        calc["temperature_rate_c_per_min"] = model.history_rate(s_b["t07_history"])
    art["calculations"] = calc
    if not gates.gate_passed(art, "m1_hypothesis"):
        art["initial_hypothesis"]["recorded"] = False
    if not gates.gate_passed(art, "m3_save"):
        art["baseline_rule"]["recorded"] = False
    if art["baseline_rule"]["recorded"]:
        art["baseline_rule"]["threshold_c"] = sc.DEFAULT_THRESHOLD_C       # the recorded baseline is the canonical legacy rule
    committed = gates.gate_passed(art, "m8_commit")
    handover = art["arc0_handover"]
    handover["validated"] = bool(committed)                                 # NEVER trusted from storage
    art["current_stage"] = STAGE_BASELINE if committed else STAGE_IN_PROGRESS
    if not committed:
        handover["snapshot_revision"] = None
    return art, warnings


def _fingerprint(art: dict[str, Any]) -> str:
    body = {k: v for k, v in art.items() if k != "revision"}
    return json.dumps(body, sort_keys=True)


def is_valid(art: Any) -> bool:
    try:
        normalized, _ = normalize(art)
    except (ValueError, TypeError):
        return False
    return _fingerprint(normalized) == _fingerprint(art)


# --- recording gate evidence ---------------------------------------------------------------------------------------------------

def record_gate(art: dict[str, Any], gate_id: str, answers: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """Validate `answers` against the gate with the CURRENT artifact; on a pass, store the compact answers and apply that gate's
    Blueprint writes. Returns (new_artifact, check_result). A failed gate never changes the artifact."""
    answers = _clean_answers(answers)
    result = gates.check_gate(gate_id, answers, art)
    if not result["passed"]:
        return art, result
    new = copy.deepcopy(art)
    new["gate_evidence"][gate_id] = {"answers": answers}
    _WRITERS.get(gate_id, lambda a, ans: None)(new, answers)
    if gate_id == "m8_commit":
        _commit(new)
    new, _ = recompute(new)
    new["revision"] = art["revision"] + (0 if _fingerprint(new) == _fingerprint(art) else 1)
    if gate_id == "m8_commit" and new["current_stage"] == STAGE_BASELINE:
        new["arc0_handover"]["snapshot_revision"] = new["revision"]
    return new, result


def _w_hypothesis(a, ans):
    a["initial_hypothesis"] = {"scenario_id": "A", "status": ans["status"], "evidence_ids": sorted(ans["evidence"]),
                               "requested_checks": [ans["next_check"]], "recorded": True}


def _w_ledger(a, ans):
    a["evidence_ledger"] = [ev.ledger_row(i) for i in ev.build_evidence("A")]


def _w_save_baseline(a, ans):
    a["baseline_rule"].update(threshold_c=sc.DEFAULT_THRESHOLD_C, ignores=sorted(ans["ignores"]), recorded=True)


def _w_counterexample(a, ans):
    a["counterexample"] = {"scenario_id": ans["case"], "assumption": ans["assumption"]}


def _add_limit(a, lid, source):
    if lid in gates.FAILURE_MODES and not any(l["id"] == lid for l in a["limitations"]):
        a["limitations"].append({"id": lid, "text": gates.FAILURE_MODES[lid], "source": source})


def _w_commit_lesson(a, ans):
    ce = a["counterexample"] or {}
    _add_limit(a, _LIMITATION_FOR_CASE.get(ce.get("scenario_id"), ""), "M4")
    a["revised_hypothesis"] = {"status": ans["revised"]}


def _w_gaps(a, ans):
    a["capability_gaps"] = list(ans["reqs"]) if isinstance(ans.get("reqs"), list) else []


def _w_arch_save(a, ans):
    labels = dict(gates._WHY_OPTS)
    a["architecture"]["assumptions"] = [f"{k}: {labels[v]}" for k, v in sorted((ans.get("rows") or {}).items()) if v in labels]


def _w_m7_fail(a, ans):
    _add_limit(a, _LIMITATION_FOR_FAIL.get(ans["failure"], ""), "M7")


def _w_m7_save(a, ans):
    a["policy_experiment"]["conclusion"] = ans["conclusion"]


def _w_unseen(a, ans):
    _add_limit(a, _LIMITATION_FOR_E.get(ans["limitation"], ""), "M8")
    a["arc0_handover"]["conclusions"] = [f"Scenario E: smoke classified {ans['smoke']}; response {ans['response']}; next check {ans['next_check']}"]


def _w_improve(a, ans):
    a["design_improvement"] = {"change": ans["change"], "failure_mode": ans["failure_mode"], "tradeoff": ans["tradeoff"]}


def _w_reflect(a, ans):
    a["reflection"] = {"changed": ans["changed"], "causes": list(ans["causes"])}


def _w_basis(a, ans):
    a["arc0_handover"]["basis_revision"] = a["revision"]


def _commit(a):
    a["arc0_handover"]["validated"] = True
    a["current_stage"] = STAGE_BASELINE


_WRITERS = {"m1_hypothesis": _w_hypothesis, "m2_ledger": _w_ledger, "m3_save": _w_save_baseline, "m4_counterexample": _w_counterexample,
            "m4_commit": _w_commit_lesson, "m5_save": _w_gaps, "m6_save": _w_arch_save, "m7_counterexample": _w_m7_fail, "m7_save": _w_m7_save,
            "m8_unseen": _w_unseen, "m8_improve": _w_improve, "m8_reflect": _w_reflect, "m8_basis": _w_basis}


def set_architecture(art: dict[str, Any], state: dict[str, Any]) -> dict[str, Any]:
    """Store a VALID pipeline (stable component ids + rebuilt edges). Faults are never persisted; an invalid pipeline is refused."""
    if not arch.pipeline_is_valid(arch.new_state(state.get("stages", []), [])):
        return art
    new = copy.deepcopy(art)
    stored = arch.to_artifact(state)
    new["architecture"]["nodes"], new["architecture"]["edges"] = stored["nodes"], stored["edges"]
    new, _ = recompute(new)
    new["revision"] = art["revision"] + (0 if _fingerprint(new) == _fingerprint(art) else 1)
    return new


def set_policy_runs(art: dict[str, Any], settings: dict[str, Any], scenario_ids: list[str]) -> dict[str, Any]:
    """Record the scenario runs of the learner's current policy settings (recomputed from the pure engine)."""
    new = copy.deepcopy(art)
    st = model.validate_settings(settings)
    order = [s for s in sc.SCENARIO_IDS if s in set(scenario_ids)]
    new["policy_experiment"].update(version=model.POLICY_VERSION, settings=st, scenario_runs=policy_runs(st, order))
    new, _ = recompute(new)
    new["revision"] = art["revision"] + (0 if _fingerprint(new) == _fingerprint(art) else 1)
    return new


def reset_baseline(art: dict[str, Any]) -> dict[str, Any]:
    """Reset ONLY the baseline rule to canonical defaults; every other Blueprint section is untouched."""
    new = copy.deepcopy(art)
    new["baseline_rule"] = default_blueprint()["baseline_rule"] | {"recorded": art["baseline_rule"].get("recorded", False), "ignores": art["baseline_rule"].get("ignores", [])}
    new["baseline_rule"]["threshold_c"] = sc.DEFAULT_THRESHOLD_C
    new["revision"] = art["revision"] + (0 if _fingerprint(new) == _fingerprint(art) else 1)
    return new


# --- export / import -------------------------------------------------------------------------------------------------------------

def export_json(art: dict[str, Any]) -> str:
    return json.dumps(art, indent=2, sort_keys=True, ensure_ascii=False)


def parse_import(raw_bytes: bytes) -> dict[str, Any]:
    """Validate an uploaded Blueprint file as pure data. Returns {ok, error, warnings, artifact, summary}. Never executes anything from the file."""
    if len(raw_bytes) > MAX_IMPORT_BYTES:
        return {"ok": False, "error": f"This file is too large to be a Blueprint (limit {MAX_IMPORT_BYTES // 1000} KB).", "warnings": [], "artifact": None, "summary": None}
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"ok": False, "error": "This is not a valid JSON file.", "warnings": [], "artifact": None, "summary": None}
    try:
        art, warnings = normalize(data)
    except (ValueError, TypeError, KeyError) as exc:
        return {"ok": False, "error": f"Not an Aster Blueprint: {exc}", "warnings": [], "artifact": None, "summary": None}
    passed = sorted(g for g in art["gate_evidence"] if gates.gate_passed(art, g))
    claimed = bool(data.get("arc0_handover", {}).get("validated")) if isinstance(data.get("arc0_handover"), dict) else False
    if claimed and not art["arc0_handover"]["validated"]:
        warnings.append("The file claimed a validated Arc 0 handover, but the checks do not pass when recomputed; the claim was discarded.")
    summary = {"revision": art["revision"], "stage": art["current_stage"], "gates_passed": len(passed), "ledger_rows": len(art["evidence_ledger"]),
               "architecture_stages": len(art["architecture"]["nodes"]), "limitations": len(art["limitations"])}
    return {"ok": True, "error": None, "warnings": warnings, "artifact": art, "summary": summary}
