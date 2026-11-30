"""Arc 0 gate and Blueprint tests: structured-gate validation and answer-leak safety, the versioned Blueprint artifact, schema validation and
untrusted-import handling, recomputation of derived fields, export/import round trips, and the generic persistence API (in-memory backend).

Headless tests cannot prove browser local-storage durability; that is reported separately as a browser-QA item.

Run:  python -m pytest components/cognitive_computing/test_arc0_artifact.py -q
"""

from __future__ import annotations

import copy
import json

import pytest

from components.cognitive_computing import aster_architecture as arch
from components.cognitive_computing import aster_blueprint as bp
from components.cognitive_computing import aster_gates as g
from components.cognitive_computing import aster_reference as ref
from components.cognitive_computing.aster_testkit import build_complete_blueprint
from core import persistence as p

SHEETS = ref.GATE_SHEETS


@pytest.fixture(scope="module")
def full():
    return build_complete_blueprint()


def _record(art, gid, answers=None):
    return bp.record_gate(art, gid, copy.deepcopy(answers if answers is not None else SHEETS[gid]))


# --- gate catalogue ---------------------------------------------------------------------------------------------------------------------------------

def test_every_gate_has_a_hand_written_answer_sheet_and_nothing_else():
    assert set(SHEETS) == set(g.GATES)
    assert len(g.GATES) == 37


def test_gate_definitions_are_well_formed():
    for gid, gate in g.GATES.items():
        assert gate.id == gid and gate.title and gate.prompt and gate.pass_message
        assert gate.mission in {f"CC0-M{i}" for i in range(1, 9)}
        assert gid.startswith(gate.mission.replace("CC0-", "").lower() + "_")
        for f in (gate.fields if not gate.dynamic else gate.dynamic(SHEETS[gid])):
            values = {v for v, _ in f.options}
            assert f.kind in ("single", "multi", "number", "rows"), (gid, f.id)
            if f.kind == "single":
                assert g._accepted(f.answer) <= values, (gid, f.id)
            elif f.kind == "multi":
                assert set(f.answer) <= values, (gid, f.id)
            elif f.kind == "rows":
                assert set(f.answer) == {r for r, _ in f.rows}, (gid, f.id)
                for rid in f.answer:
                    assert g._accepted(f.answer[rid]) <= values, (gid, f.id, rid)
        if gid in ("m3_trace", "m3_delta", "m3_rate"):
            assert gate.hints and gate.worked, gid                     # numerical work always has staged hints and a worked path


def test_every_gate_passes_with_its_hand_written_sheet_in_flow_order(full):
    art = bp.default_blueprint()
    seen = set()
    for gid in ref.FLOW_ORDER:
        if gid == "m6_save":
            art = bp.set_architecture(art, arch.new_state(ref.STARTER_PIPELINE))
        if gid == "m7_save":
            art = bp.set_policy_runs(art, {}, ["A", "B", "C", "D"])
        art, res = _record(art, gid)
        assert res["passed"], (gid, res)
        seen.add(gid)
    # the gates outside the persisted flow validate standalone
    for gid in set(g.GATES) - seen:
        assert g.check_gate(gid, SHEETS[gid], full)["passed"], gid


def test_empty_and_partial_answers_never_pass():
    for gid in g.GATES:
        assert not g.check_gate(gid, {}, None)["passed"], gid
        assert not g.check_gate(gid, None, None)["passed"], gid


def _variants_with_one_wrong_value(gid):
    gate = g.GATES[gid]
    sheet = SHEETS[gid]
    for f in (gate.fields if not gate.dynamic else gate.dynamic(sheet)):
        values = [v for v, _ in f.options]
        if f.kind == "single" and f.id in sheet:
            for v in values:
                if v not in g._accepted(f.answer):
                    yield f, v, {**sheet, f.id: v}
        elif f.kind == "rows":
            for rid in f.answer:
                for v in values:
                    if v not in g._accepted(f.answer[rid]):
                        yield (f, rid), v, {**sheet, f.id: {**sheet[f.id], rid: v}}


def test_any_single_wrong_value_fails_the_gate_with_a_message_that_does_not_reveal_the_answer(full):
    checked = 0
    for gid, gate in g.GATES.items():
        for f, v, answers in _variants_with_one_wrong_value(gid):
            res = g.check_gate(gid, answers, full)
            assert not res["passed"], (gid, f, v)
            field = f[0] if isinstance(f, tuple) else f
            msgs = [res["fields"][field.id].get("message", "")]
            msgs += [r["message"] for r in (res["fields"][field.id].get("rows") or {}).values()] + res["messages"]
            correct_labels = []
            for val in (g._accepted(field.answer) if field.kind == "single" else
                        g._accepted(field.answer[f[1]]) if isinstance(f, tuple) else set()):
                correct_labels.append(dict(field.options)[val])
            for m in msgs:
                for label in correct_labels:
                    if len(label) > 14:
                        assert label not in m, (gid, field.id, v, label)
            checked += 1
    assert checked > 150


def test_numeric_gates_do_not_leak_the_numeric_answer_in_wrong_answer_feedback():
    cases = {"m3_delta": ("delta", 7.3, [-7.3, 57.5, 3.0, 0.0]), "m3_rate": ("rate", 0.6, [9.6, 2.4, 0.1, 6.0]),
             "m3_rate#change": ("change", 2.4, [3.0, 0.0, -2.4]), "m3_rate#elapsed": ("elapsed", 4.0, [2.0, 8.0])}
    for key, (fid, answer, wrongs) in cases.items():
        gid = key.split("#")[0]
        for w in wrongs:
            res = g.check_gate(gid, {**SHEETS[gid], fid: w}, None)
            assert not res["passed"]
            msg = res["fields"][fid]["message"]
            assert str(answer) not in msg and f"{answer:.1f}" not in msg, (key, w, msg)


def test_first_call_feedback_follows_the_specification_and_only_verify_passes():
    sheets = {c: g.check_gate("m1_first_call", {"call": c}) for c in ("fire", "ignore", "verify", "disable")}
    assert [c for c, r in sheets.items() if r["passed"]] == ["verify"]
    assert "one high reading does not establish the cause" in sheets["fire"]["fields"]["call"]["message"]
    assert "zero from a fresh smoke detector" in sheets["ignore"]["fields"]["call"]["message"]
    assert "Removing it without a replacement check" in sheets["disable"]["fields"]["call"]["message"]
    assert "cautious decision" in g.GATES["m1_first_call"].pass_message and "check first" in g.GATES["m1_first_call"].pass_message


def test_delta_and_rate_gates_require_value_and_unit_and_the_right_readings():
    ok = SHEETS["m3_delta"]
    assert g.check_gate("m3_delta", ok)["passed"]
    assert not g.check_gate("m3_delta", {**ok, "unit": "cpm"})["passed"]                 # wrong unit
    assert not g.check_gate("m3_delta", {**ok, "t07": "25.1", "t03": "32.4"})["passed"]  # swapped readings
    assert not g.check_gate("m3_delta", {**ok, "delta": 7.4})["passed"]
    assert g.check_gate("m3_delta", {**ok, "delta": 7.31})["passed"]                      # within the stated tolerance
    assert "order of the subtraction" in g.check_gate("m3_delta", {**ok, "delta": -7.3})["fields"]["delta"]["message"]
    r = SHEETS["m3_rate"]
    for k, bad in (("start", "0214"), ("end", "0214"), ("change", 2.0), ("elapsed", 3.0), ("rate", 2.4), ("unit", "cph"), ("meaning", "safe")):
        assert not g.check_gate("m3_rate", {**r, k: bad})["passed"], k


def test_maintenance_record_is_rejected_as_a_decision_time_check():
    res = g.check_gate("m2_requests", {"checks": ["maintenance_record"], "util_maintenance_record": "hindsight"})
    assert not res["passed"] and any("not available" in m for m in res["messages"])
    too_many = g.check_gate("m2_requests", {"checks": ["probe_position", "smoke_freshness", "core_temperature"]})
    assert not too_many["passed"]
    assert not g.check_gate("m2_requests", {**SHEETS["m2_requests"], "util_probe_position": "fresh"})["passed"]     # wrong utility


def test_unseen_case_grades_reasoning_under_uncertainty_not_a_hidden_label():
    s = SHEETS["m8_unseen"]
    assert g.check_gate("m8_unseen", s)["passed"]
    assert g.check_gate("m8_unseen", {**s, "response": "urgent", "justification": ["several", "retained"]})["passed"]     # also defensible
    for bad in ({"smoke": "zero"}, {"smoke": "one"}, {"response": "fire"}, {"response": "monitor"}, {"next_check": "wait_log"}, {"next_check": "assume_zero"},
                {"limitation": "perfect"}, {"evidence": ["t07", "delta", "trend", "load"]}, {"evidence": ["t07", "delta", "trend", "load", "report", "smoke_zero"]},
                {"justification": ["proof"]}, {"justification": ["zero_safe", "retained"]}, {"justification": ["several"]}):
        assert not g.check_gate("m8_unseen", {**s, **bad})["passed"], bad
    assert not g.check_gate("m8_unseen", {**s, "response": "urgent", "justification": ["retained"]})["passed"]             # urgent needs a reason beyond smoke
    # there is no hidden fire / no-fire answer anywhere in the gate
    assert "fire" not in json.dumps({f.id: f.answer for f in g.GATES["m8_unseen"].fields}, default=list)


def test_counterexample_and_lesson_must_be_consistent(full):
    ok = SHEETS["m4_counterexample"]
    assert g.check_gate("m4_counterexample", ok)["passed"]
    assert g.check_gate("m4_counterexample", {"case": "B", "assumption": "below_ok"})["passed"]
    for bad in ({"case": "C", "assumption": "single_hot"}, {"case": "D", "assumption": "corroborated"}, {"case": "A", "assumption": "below_ok"},
                {"case": "B", "assumption": "single_hot"}):
        assert not g.check_gate("m4_counterexample", bad)["passed"], bad
    assert g.check_gate("m4_commit", SHEETS["m4_commit"], full)["passed"]
    assert not g.check_gate("m4_commit", {**SHEETS["m4_commit"], "blank1": "trend", "blank2": "miss"}, full)["passed"]    # B's sentence, A's counterexample
    assert not g.check_gate("m4_commit", SHEETS["m4_commit"], bp.default_blueprint())["passed"]                            # no counterexample recorded


def test_gate_dependencies_are_enforced():
    fresh = bp.default_blueprint()
    assert not g.check_gate("m3_save", SHEETS["m3_save"], fresh)["passed"]            # needs trace, delta and rate first
    assert not g.check_gate("m4_reveal", SHEETS["m4_reveal"], fresh)["passed"]        # hindsight cannot be revealed before the prediction
    assert not g.check_gate("m6_save", SHEETS["m6_save"], fresh)["passed"]            # needs a built architecture
    assert not g.check_gate("m7_save", SHEETS["m7_save"], fresh)["passed"]            # needs scenario runs
    assert not g.check_gate("m8_basis", SHEETS["m8_basis"], fresh)["passed"]
    assert not g.check_gate("m8_commit", SHEETS["m8_commit"], fresh)["passed"]


def test_improvement_must_address_a_failure_mode_the_learner_actually_recorded(full):
    ok = SHEETS["m8_improve"]
    assert g.check_gate("m8_improve", ok, full)["passed"]
    assert not g.check_gate("m8_improve", {**ok, "change": "add_trend"}, full)["passed"]                                    # does not address that mode
    assert not g.check_gate("m8_improve", {**ok, "failure_mode": "misleading_report", "change": "second_source"}, full)["passed"]   # never recorded
    assert not g.check_gate("m8_improve", {**ok, "tradeoff": "none"}, full)["passed"]
    assert not g.check_gate("m8_improve", ok, bp.default_blueprint())["passed"]


# --- Blueprint --------------------------------------------------------------------------------------------------------------------------------------------

def test_default_blueprint_matches_the_design_schema():
    d = bp.default_blueprint()
    assert (d["schema_version"], d["artifact_kind"], d["course_id"]) == (1, "aster_cognitive_system_blueprint", "cognitive_computing")
    assert d["current_stage"] == "arc0_in_progress" and d["arc0_handover"]["validated"] is False and d["arc0_handover"]["unseen_case_id"] == "E"
    assert d["baseline_rule"] == {"id": "temperature_threshold_v1", "signal": "T07", "operator": ">=", "threshold_c": 30.0, "ignores": [], "recorded": False}
    assert d["task"]["name"] == "Aster equipment-room incident triage" and "not safety-certified" in d["task"]["scope_note"]
    assert d["policy_experiment"]["version"] == "starter_policy_v1"
    assert json.loads(json.dumps(d)) == d
    assert (bp.COURSE_ID, bp.ARTIFACT_KEY) == ("cognitive_computing", "aster_cognitive_system")


def test_completed_blueprint_commits_arc0_baseline_with_every_check_recomputed(full):
    assert full["current_stage"] == "arc0_baseline" and full["arc0_handover"]["validated"] is True
    assert full["arc0_handover"]["snapshot_revision"] == full["revision"] and full["arc0_handover"]["basis_revision"] is not None
    assert [c["id"] for c in g.arc_checks(full)] == ["trace", "mismatch", "zero_unknown", "calculations", "architecture", "unseen", "limitation", "schema"]
    assert all(c["passed"] for c in g.arc_checks(full)) and all(c["passed"] for c in g.dossier_checks(full))
    assert full["calculations"] == {"sensor_difference_c": 7.3, "temperature_rate_c_per_min": 0.6}
    assert [n["id"] for n in full["architecture"]["nodes"]] == ref.STARTER_PIPELINE
    assert {r["scenario_id"]: r["response"] for r in full["policy_experiment"]["scenario_runs"]} == {k: ref.POLICY_DEFAULT[k] for k in "ABCD"}
    assert len(full["evidence_ledger"]) == 11 and all(set(r) == {"id", "source", "timestamp", "value_or_summary", "status", "known_limit", "role"}
                                                       for r in full["evidence_ledger"])
    assert {l["id"] for l in full["limitations"]} >= {"single_sensor_overalert", "policy_unknown_unresolved"}
    assert full["initial_hypothesis"]["status"] == "uncertain_verify" and full["initial_hypothesis"]["recorded"]


def test_blueprint_is_compact_json_safe_and_holds_no_figures_or_redundant_arrays(full):
    text = json.dumps(full)
    assert len(text) < 25_000
    assert "plotly" not in text.lower() and "\"data\"" not in text and "layout" not in text
    assert bp.is_valid(full)


def test_each_completion_requirement_is_independently_necessary(full):
    needs = {"trace": "m3_trace", "mismatch": "m4_commit", "zero_unknown": "m2_states", "unseen": "m8_unseen"}
    for check_id, gid in needs.items():
        art = copy.deepcopy(full)
        del art["gate_evidence"][gid]
        failed = {c["id"] for c in g.arc_checks(art) if not c["passed"]}
        assert check_id in failed, (check_id, failed)
        assert not g.check_gate("m8_commit", SHEETS["m8_commit"], art)["passed"]
    art = copy.deepcopy(full)
    art["architecture"]["nodes"] = art["architecture"]["nodes"][:4]
    assert "architecture" in {c["id"] for c in g.arc_checks(art) if not c["passed"]}
    art = copy.deepcopy(full)
    art["calculations"]["temperature_rate_c_per_min"] = 0.7
    assert "calculations" in {c["id"] for c in g.arc_checks(art) if not c["passed"]}
    art = copy.deepcopy(full)
    art["limitations"] = []
    assert "limitation" in {c["id"] for c in g.arc_checks(art) if not c["passed"]}


def test_failed_gate_never_changes_the_artifact_and_identical_rerecord_is_a_noop(full):
    art = copy.deepcopy(full)
    before = json.dumps(art, sort_keys=True)
    new, res = _record(art, "m3_delta", {**SHEETS["m3_delta"], "delta": 1.0})
    assert not res["passed"] and json.dumps(new, sort_keys=True) == before
    again, res2 = _record(art, "m3_delta")
    assert res2["passed"] and again["revision"] == art["revision"] and json.dumps(again, sort_keys=True) == before        # idempotent: no needless save


def test_record_gate_does_not_mutate_its_input(full):
    art = copy.deepcopy(full)
    snapshot = json.dumps(art, sort_keys=True)
    bp.record_gate(art, "m2_ledger", copy.deepcopy(SHEETS["m2_ledger"]))
    assert json.dumps(art, sort_keys=True) == snapshot


def test_initial_hypothesis_is_provisional_and_preserved_beside_the_revision(full):
    art = bp.default_blueprint()
    art, _ = _record(art, "m1_hypothesis", {**SHEETS["m1_hypothesis"], "status": "confirmed_hazard"})
    assert art["initial_hypothesis"]["status"] == "confirmed_hazard"                        # a first guess is accepted, not graded
    assert sorted(art["initial_hypothesis"]["evidence_ids"]) == ["A-T03", "A-T07"]
    assert not g.check_gate("m1_hypothesis", {**SHEETS["m1_hypothesis"], "evidence": ["A-T07"]})["passed"]
    assert not g.check_gate("m1_hypothesis", {**SHEETS["m1_hypothesis"], "evidence": ["A-T07", "A-T03", "A-load"]})["passed"]
    assert not g.check_gate("m1_hypothesis", {**SHEETS["m1_hypothesis"], "evidence": ["A-T07", "B-T07"]})["passed"]


def test_set_architecture_refuses_invalid_pipelines_and_never_stores_faults(full):
    art = bp.default_blueprint()
    assert bp.set_architecture(art, arch.new_state(ref.STARTER_PIPELINE[:4])) == art
    ok = bp.set_architecture(art, arch.inject_fault(arch.new_state(ref.STARTER_PIPELINE), "unknown_to_zero"))
    assert [n["id"] for n in ok["architecture"]["nodes"]] == ref.STARTER_PIPELINE
    assert "fault" not in json.dumps(ok["architecture"])


def test_reset_baseline_restores_the_default_without_touching_other_content(full):
    art = copy.deepcopy(full)
    art["baseline_rule"]["threshold_c"] = 35.0
    reset = bp.reset_baseline(art)
    assert reset["baseline_rule"]["threshold_c"] == 30.0
    for key in ("evidence_ledger", "architecture", "policy_experiment", "limitations", "initial_hypothesis", "gate_evidence", "calculations"):
        assert reset[key] == art[key], key


# --- untrusted input ------------------------------------------------------------------------------------------------------------------------------------------

def test_imported_validated_flag_is_never_trusted(full):
    art = bp.default_blueprint()
    art["arc0_handover"]["validated"] = True
    art["current_stage"] = "arc0_baseline"
    out, _ = bp.normalize(art)
    assert out["arc0_handover"]["validated"] is False and out["current_stage"] == "arc0_in_progress"
    res = bp.parse_import(json.dumps(art).encode())
    assert res["ok"] and "claimed a validated Arc 0 handover" in " ".join(res["warnings"])


def test_derived_values_are_recomputed_not_trusted(full):
    art = copy.deepcopy(full)
    art["calculations"] = {"sensor_difference_c": 99.0, "temperature_rate_c_per_min": -5.0}
    art["policy_experiment"]["scenario_runs"][0]["response"] = "MONITOR"
    art["policy_experiment"]["scenario_runs"][1]["fired_rules"] = ["R6_no_anomaly"]
    art["evidence_ledger"][0]["value_or_summary"] = "forged"
    out, _ = bp.normalize(art)
    assert out["calculations"] == {"sensor_difference_c": 7.3, "temperature_rate_c_per_min": 0.6}
    assert out["policy_experiment"]["scenario_runs"] == full["policy_experiment"]["scenario_runs"]
    assert out["evidence_ledger"] == full["evidence_ledger"]
    # no gate evidence for the calculations -> no calculations survive
    bare = copy.deepcopy(full)
    del bare["gate_evidence"]["m3_delta"], bare["gate_evidence"]["m3_rate"]
    bare["calculations"] = {"sensor_difference_c": 7.3, "temperature_rate_c_per_min": 0.6}
    assert bp.normalize(bare)[0]["calculations"] == {"sensor_difference_c": None, "temperature_rate_c_per_min": None}


def test_forged_gate_evidence_is_revalidated_and_discarded_effects(full):
    art = copy.deepcopy(full)
    art["gate_evidence"]["m3_trace"] = {"answers": {"input": "25.1", "threshold": "30.0", "comparison": "false", "output": "0", "meaning": "fire"}}
    out, _ = bp.normalize(art)
    assert not g.gate_passed(out, "m3_trace") and not g.gate_passed(out, "m3_save")
    assert out["baseline_rule"]["recorded"] is False and out["arc0_handover"]["validated"] is False and out["current_stage"] == "arc0_in_progress"
    unknown_gate = copy.deepcopy(full)
    unknown_gate["gate_evidence"]["not_a_gate"] = {"answers": {"x": "y"}}
    assert "not_a_gate" not in bp.normalize(unknown_gate)[0]["gate_evidence"]


@pytest.mark.parametrize("mutate,fragment", [
    (lambda a: a.update(artifact_kind="something_else"), "wrong artifact kind"),
    (lambda a: a.update(course_id="machine_learning"), "different course"),
    (lambda a: a.update(schema_version=2), "unsupported schema version"),
    (lambda a: a.update(schema_version="1"), "unsupported schema version"),
])
def test_wrong_kind_course_or_version_is_rejected(full, mutate, fragment):
    art = copy.deepcopy(full)
    mutate(art)
    res = bp.parse_import(json.dumps(art).encode())
    assert not res["ok"] and fragment in res["error"] and res["artifact"] is None


@pytest.mark.parametrize("raw", [b"", b"not json", b"[]", b"null", b"42", b'"text"', b"\xff\xfe\x00", b"{"])
def test_malformed_files_are_rejected_without_exceptions(raw):
    res = bp.parse_import(raw)
    assert not res["ok"] and res["error"] and res["artifact"] is None


def test_oversized_import_is_rejected(full):
    big = json.dumps({**full, "open_questions": ["x" * 590] * 400}).encode()
    assert len(big) > bp.MAX_IMPORT_BYTES
    res = bp.parse_import(big)
    assert not res["ok"] and "too large" in res["error"]


def test_hostile_values_are_sanitised_not_trusted(full):
    art = copy.deepcopy(full)
    art["open_questions"] = ["q" * 5000] * 200 + [None, 7, {"a": 1}]
    art["task"]["name"] = "n" * 9000
    art["policy_experiment"]["settings"] = {"threshold_c": 1e9, "use_trend": "yes", "unknown_handling": {"x": 1}}
    art["architecture"]["nodes"] = [{"id": "__import__('os')", "order": 0}, {"id": "sources", "order": "x"}] + [{"id": "sources", "order": i} for i in range(50)]
    art["extra_top_level"] = {"evil": True}
    art["revision"] = "NaN"
    art["capability_gaps"] = ["<script>alert(1)</script>"]
    out, warnings = bp.normalize(art)
    assert len(out["open_questions"]) <= bp.MAX_LIST and all(len(q) <= 120 for q in out["open_questions"])
    assert len(out["task"]["name"]) <= 200 and "extra_top_level" not in out and out["revision"] == 0
    assert out["policy_experiment"]["settings"] == {} or out["policy_experiment"]["settings"]["threshold_c"] == 30.0
    assert all(n["id"] in arch.CATALOG for n in out["architecture"]["nodes"]) and out["capability_gaps"] == []
    assert any("ignored unknown fields" in w for w in warnings)
    assert json.dumps(out)                                                                  # still JSON-safe


def test_export_import_round_trip_is_lossless(full):
    text = bp.export_json(full)
    res = bp.parse_import(text.encode("utf-8"))
    assert res["ok"] and res["warnings"] == []
    assert json.dumps(res["artifact"], sort_keys=True) == json.dumps(full, sort_keys=True)
    assert res["summary"]["stage"] == "arc0_baseline" and res["summary"]["gates_passed"] == len(full["gate_evidence"])
    partial = bp.default_blueprint()
    assert bp.parse_import(bp.export_json(partial).encode())["artifact"] == partial


def test_partial_and_older_artifacts_get_defaults_and_migrate():
    old = {"schema_version": 1, "artifact_kind": bp.ARTIFACT_KIND, "course_id": bp.COURSE_ID, "revision": 3,
           "initial_hypothesis": {"status": "uncertain_verify", "evidence_ids": ["A-T07", "A-T03"], "requested_checks": ["probe_position"], "recorded": True}}
    out, _ = bp.normalize(old)
    assert out["task"]["name"] and out["evidence_ledger"] == [] and out["architecture"] == {"nodes": [], "edges": [], "assumptions": []}
    assert out["initial_hypothesis"]["recorded"] is False         # no validated gate evidence stored -> not trusted as recorded
    assert out["revision"] == 3 and out["current_stage"] == "arc0_in_progress"


# --- generic persistence API (in-memory backend) ------------------------------------------------------------------------------------------------------------------

def test_blueprint_round_trips_through_the_generic_course_artifact_api(full):
    backend = p.InMemoryStorageBackend()
    assert p.load_course_artifact(backend, bp.COURSE_ID, bp.ARTIFACT_KEY) is None
    assert p.save_course_artifact(backend, bp.COURSE_ID, bp.ARTIFACT_KEY, full)
    stored = p.load_course_artifact(backend, bp.COURSE_ID, bp.ARTIFACT_KEY)
    assert json.dumps(bp.normalize(stored)[0], sort_keys=True) == json.dumps(full, sort_keys=True)
    # course isolation: another course cannot read it, and the key is not a mission-progress key
    assert p.load_course_artifact(backend, "machine_learning", bp.ARTIFACT_KEY) is None
    key = p._artifact_key_for(bp.COURSE_ID, bp.ARTIFACT_KEY)
    assert key.startswith("artifact_v1_cognitive_computing_") and "progress" not in key


def test_corrupted_stored_artifact_does_not_block_the_learner():
    backend = p.InMemoryStorageBackend()
    backend.set_item(p._artifact_key_for(bp.COURSE_ID, bp.ARTIFACT_KEY), "{ not json")
    assert p.load_course_artifact(backend, bp.COURSE_ID, bp.ARTIFACT_KEY) is None
    backend.set_item(p._artifact_key_for(bp.COURSE_ID, bp.ARTIFACT_KEY), json.dumps({"schema_version": 1, "course_id": bp.COURSE_ID,
                                                                                      "artifact_key": bp.ARTIFACT_KEY, "data": {"artifact_kind": "x"}}))
    stored = p.load_course_artifact(backend, bp.COURSE_ID, bp.ARTIFACT_KEY)
    with pytest.raises(ValueError):
        bp.normalize(stored)                                                                  # the state layer catches this and starts fresh
