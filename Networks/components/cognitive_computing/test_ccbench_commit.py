"""Tests for the lab bench COMMIT step (gate `bench_commit`, stage CC15-M8-B2) and for the persisted G4 trace (evidence line `Q|`).

The commit is recomputed from the stored, re-validated lab evidence and from the learner's answers; a flag in a file never counts. The trace is a display aid reconstructed from a compact, re-validated
evidence line; it never carries credit."""

from __future__ import annotations

import copy
import json
import pathlib

import pytest

from components.cognitive_computing import ccbench_edge as ED
from components.cognitive_computing import ccbench_nengo as NG
from components.cognitive_computing import ccbench_snn_contract as SC
from components.cognitive_computing import test_ccbench_support as kit
from components.cognitive_computing.cclab_gates import MISSING, OK, WRONG
from components.cognitive_computing.ccbench_arc import ARC, COMMIT, FIXED_GATES, LAB_NAMES, RESULT_GATES, evidence_provenance
from components.cognitive_computing.ccbench_keys import KEYS
from core.mission_loader import load_mission

ROOT = pathlib.Path(__file__).resolve().parents[2]
J, G = ARC.journal, ARC.gates
LABS = ROOT / "labs"
COMMIT_CFG = {"stage": "CC15-M8-B2", "view": "commit", "instance_id": "t_cm"}
SPATIME_CFG = {"stage": "CC6-M7-B1", "view": "spatime", "instance_id": "t_ed"}
NON_COMMIT = [g for g in G.gates if g != COMMIT]
CHECK_8 = ["Pruning", "Quantisation", "Knowledge extraction", "Energy proxy", "Spiking classifier and tuning (NengoDL G1)", "Measured edge latency", "Speech analytics (spoken digits)",
           "NengoDL laboratories G2 to G4"]


@pytest.fixture(autouse=True)
def _fresh_storage():
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    SHARED_BACKEND.reset()
    yield


@pytest.fixture(scope="module")
def full():
    return kit.full_bench_journal()


def _text(at) -> str:
    parts = [m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info] + [w.value for w in at.warning] + [s.value for s in at.success] + [e.value for e in at.error]
    parts += [f"{m.label} {m.value}" for m in at.metric]
    return "\n".join(parts)


def _committed(jr):
    jr2, res = J.record_gate(jr, COMMIT, kit.commit_sheet(jr))
    assert res["passed"], res
    return jr2


# ================================================================================================================================================================
#                                                       THE COMMIT GATE
# ================================================================================================================================================================
def test_baseline_the_eight_checks_are_all_built_and_awardable_from_real_accepted_evidence(full):
    assert list(J.core_checks(full)) == CHECK_8 and all(J.core_checks(full).values()) and len(J.arc_checks(full)) == 9
    assert full["current_stage"] == J.STAGE_IN_PROGRESS and not J.gate_passed(full, COMMIT)         # every check passes, yet the bench is NOT committed
    assert len(NON_COMMIT) == 14 and set(NON_COMMIT) == {g for grp in ARC.spec.groups.values() for g in grp}


def test_a_correct_commit_from_real_evidence_completes_the_record_and_keeps_the_provenance(full):
    jr = _committed(full)
    assert jr["current_stage"] == J.STAGE_FINAL and all(J.arc_checks(jr).values()) and J.gate_passed(jr, COMMIT)
    rec = jr["bench_record"]
    assert rec["execution_verified"] is False and rec["own_self_reported_runs"] == 0 and rec["reference_analyses"] == 7 and len(rec["labs"]) == 13
    by_lab = {r["lab"]: r["basis"] for r in rec["labs"]}
    for gid in RESULT_GATES:
        assert "reference result analysed (interpretation credit only; no execution credit)" in by_lab[LAB_NAMES[gid]], gid
    for gid in FIXED_GATES:
        assert "computed in the app from fixed teaching data" in by_lab[LAB_NAMES[gid]], gid
    assert "no measured energy" in rec["limitation"] and "own run" not in json.dumps(rec)


@pytest.mark.parametrize("missing", NON_COMMIT)
def test_without_any_one_required_lab_evidence_the_commit_cannot_pass(missing):
    jr = kit.full_bench_journal(skip=(missing,))
    assert not J.gate_passed(jr, missing)
    answers = {k: v for k, v in kit.commit_sheet(kit.full_bench_journal()).items()}
    res = G.check(COMMIT, answers, jr)
    assert not res["passed"]
    jr2, res2 = J.record_gate(jr, COMMIT, answers)
    assert not res2["passed"] and COMMIT not in jr2["gate_evidence"] and jr2["current_stage"] == J.STAGE_IN_PROGRESS and not J.arc_checks(jr2)[J.CHECK_SAVED]


def test_the_commit_questions_are_refused_by_field_without_revealing_the_key_and_pass_when_corrected(full):
    good = kit.commit_sheet(full)
    pub = {f["id"]: f for f in ARC.content["gates"][COMMIT]["fields"]}
    assert set(good) == set(pub) and len(pub) == 6
    r = G.check(COMMIT, good, full)
    assert r["passed"]
    for fid in good:
        gone = {a: v for a, v in good.items() if a != fid}
        r = G.check(COMMIT, gone, full)
        assert not r["passed"] and r["fields"][fid]["state"] == MISSING, fid
        wrong = good[fid] + 1.0 if pub[fid]["kind"] == "number" else next(o for o in pub[fid]["options"] if o != good[fid])
        r = G.check(COMMIT, {**good, fid: wrong}, full)
        assert not r["passed"] and r["fields"][fid]["state"] == WRONG and all(r["fields"][o]["state"] == OK for o in good if o != fid), fid
        for f in r["fields"].values():
            assert str(good[fid]) not in f["message"] and "96" not in f["message"] or fid == "bytes_saved" and "96" not in f["message"]
    jr, res = J.record_gate(full, COMMIT, {**good, "bytes_saved": 104.0})
    assert not res["passed"] and COMMIT not in jr["gate_evidence"]
    jr, res = J.record_gate(full, COMMIT, good)
    assert res["passed"]
    text = json.dumps(ARC.content["gates"][COMMIT]["prompt"]) + json.dumps(ARC.content["gates"][COMMIT]["fields"])
    assert "96" not in text and "own_runs" not in ARC.content["gates"][COMMIT]["prompt"]                      # the page text does not hand out an answer


def test_the_commit_keys_are_recomputed_from_the_recorded_evidence_and_follow_it(full):
    ref = kit.commit_sheet(full)
    assert (ref["own_runs"], ref["lmu_theta"]) == (0.0, 12.0) and "shared" in ref["tune_verdict"]
    # swap in a learner's own runs for three labs: the key counts them, and the old answer no longer passes
    jr = copy.deepcopy(full)
    own = {}
    for gid, name in (("lmu_judge", "lmu_delay_memory"), ("spa_judge", "spa_retrieval")):
        obj = json.loads((LABS / "nengodl" / "reference" / f"{name}_reference.json").read_text(encoding="utf-8"))
        obj["execution_mode"] = "local_nengodl"
        res = NG.validate_result(NG.lab_by_gate(gid), json.dumps(obj))
        own[gid] = NG.to_evidence(NG.lab_by_gate(gid), res["data"])
        jr["gate_evidence"][gid]["answers"]["evidence"] = own[gid]
    raw = json.loads((LABS / "edge_ai" / "reference" / "latency_reference.json").read_text(encoding="utf-8"))
    raw["execution_mode"] = "local_benchmark"
    jr["gate_evidence"]["edge_judge"]["answers"]["evidence"] = ED.to_evidence(ED.validate_result(json.dumps(raw))["data"])
    jr = J.recompute(jr)
    assert all(J.core_checks(jr).values())
    prov = evidence_provenance(jr)
    assert [g for g in RESULT_GATES if prov[g]["own"]] == ["lmu_judge", "spa_judge", "edge_judge"]
    new = kit.commit_sheet(jr)
    assert new["own_runs"] == 3.0
    assert not G.check(COMMIT, {**new, "own_runs": ref["own_runs"]}, jr)["passed"] and G.check(COMMIT, new, jr)["passed"]
    done = _committed(jr)
    by_lab = {r["lab"]: r["basis"] for r in done["bench_record"]["labs"]}
    assert "own run reported by the learner (self-reported, not verified by the course)" in by_lab[LAB_NAMES["lmu_judge"]] and done["bench_record"]["own_self_reported_runs"] == 3
    assert "interpretation credit only" in by_lab[LAB_NAMES["snn_tune"]] and done["bench_record"]["execution_verified"] is False


def test_the_commit_cannot_turn_a_reference_analysis_into_execution_credit(full):
    good = kit.commit_sheet(full)
    for claim in (1.0, 6.0, 12.0):
        assert not G.check(COMMIT, {**good, "own_runs": claim}, full)["passed"]                               # claiming own runs that were reference analyses fails
    wrong_credit = next(o for o in ARC.content["gates"][COMMIT]["fields"][4]["options"] if "run the model or the benchmark on your own" in o)
    assert not G.check(COMMIT, {**good, "credit_meaning": wrong_credit}, full)["passed"]
    rec = _committed(full)["bench_record"]
    assert rec["own_self_reported_runs"] == 0 and rec["execution_verified"] is False


def test_a_forged_or_edited_commit_in_an_imported_record_adds_no_credit(full):
    legit = _committed(full)
    exported = json.loads(J.export_json(legit))
    # a flag, a stage name and a derived record claimed in the file are ignored
    uncommitted = json.loads(J.export_json(full))
    uncommitted["completion_evidence"][J.CHECK_SAVED] = True
    uncommitted["current_stage"] = J.STAGE_FINAL
    uncommitted["bench_record"] = {"labs": [], "own_self_reported_runs": 6, "execution_verified": True}
    uncommitted["gate_evidence"]["bench_commit"] = {"answers": {"validated": True, "committed": "yes"}}
    out = J.parse_import(json.dumps(uncommitted))
    assert out["ok"] and out["artifact"]["current_stage"] == J.STAGE_IN_PROGRESS and not out["artifact"]["completion_evidence"][J.CHECK_SAVED] and out["artifact"]["bench_record"] is None
    # edited commit answers: the key moves with the answers, so an edited answer fails
    edited = copy.deepcopy(exported)
    edited["gate_evidence"]["bench_commit"]["answers"]["bytes_saved"] = 7.0
    out = J.parse_import(json.dumps(edited))
    assert out["ok"] and not out["artifact"]["completion_evidence"][J.CHECK_SAVED] and out["artifact"]["bench_record"] is None
    # editing the evidence a key depends on (an edited LMU result) invalidates the commit even though the commit answers are untouched
    moved = copy.deepcopy(exported)
    ev = moved["gate_evidence"]["lmu_judge"]["answers"]["evidence"]
    k = next(i for i, line in enumerate(ev) if line.startswith("V|C2|"))
    ev[k] = ev[k][:-3] + "999"                                                                                 # a prediction edited after the answers were given
    out = J.parse_import(json.dumps(moved))
    assert out["ok"] and not out["artifact"]["completion_evidence"][J.CHECK_SAVED] and not out["artifact"]["completion_evidence"]["NengoDL laboratories G2 to G4"]


def test_foreign_lab_slots_wrong_versions_and_stale_evidence_cannot_receive_credit(full):
    legit = _committed(full)
    base = json.loads(J.export_json(legit))
    swaps = (("lmu_judge", "spa_judge"), ("spa_judge", "spatime_judge"), ("snn_tune", "lmu_judge"), ("edge_judge", "snn_tune"))
    for a, b in swaps:
        bad = copy.deepcopy(base)
        bad["gate_evidence"][a]["answers"]["evidence"] = base["gate_evidence"][b]["answers"]["evidence"]       # another lab's evidence in this lab's slot
        out = J.parse_import(json.dumps(bad))["artifact"]
        assert not out["completion_evidence"][J.CHECK_SAVED] and out["current_stage"] == J.STAGE_IN_PROGRESS, (a, b)
    for gid, old, new in (("lmu_judge", "ne3.2.0", "ne9.9.9"), ("spa_judge", "nd3.6.0", "nd0.0.1"), ("spatime_judge", "tf2.10", "tf2.9"), ("snn_tune", "py3.10", "py3.11"), ("snn_evaluate", "ne3.2.0", "ne3.1.0")):
        bad = copy.deepcopy(base)
        ev = bad["gate_evidence"][gid]["answers"]["evidence"]
        assert any(old in line for line in ev), (gid, old)
        bad["gate_evidence"][gid]["answers"]["evidence"] = [line.replace(old, new) for line in ev]
        out = J.parse_import(json.dumps(bad))["artifact"]
        assert not out["completion_evidence"][J.CHECK_SAVED] and not all(out["completion_evidence"].values()), gid
    bad = copy.deepcopy(base)
    bad["gate_evidence"]["edge_judge"]["answers"]["evidence"] = [line.replace("|b30|", "|b31|") for line in bad["gate_evidence"]["edge_judge"]["answers"]["evidence"]]
    assert not J.parse_import(json.dumps(bad))["artifact"]["completion_evidence"][J.CHECK_SAVED]
    stale = copy.deepcopy(base)
    stale["gate_evidence"]["spatime_judge"]["answers"]["val_best"] = 20.0                                         # answers that no longer match the recomputed evidence
    assert not J.parse_import(json.dumps(stale))["artifact"]["completion_evidence"][J.CHECK_SAVED]
    other = copy.deepcopy(base)
    other["arc"] = "cc9"
    assert not J.parse_import(json.dumps(other))["ok"]
    other = copy.deepcopy(base)
    other["schema_version"] = 2
    assert not J.parse_import(json.dumps(other))["ok"]


def test_export_import_round_trips_a_legitimate_commit_and_does_not_promote_a_legacy_record(full):
    legit = _committed(full)
    back = J.parse_import(J.export_json(legit))
    assert back["ok"] and back["artifact"] == legit and back["artifact"]["current_stage"] == J.STAGE_FINAL and back["preview"]["checks_passed"] == 9 == back["preview"]["checks_total"]
    # a record exported before the commit existed (no commit evidence, no bench_record) imports safely and stays uncommitted
    legacy = json.loads(J.export_json(full))
    legacy.pop("bench_record", None)
    legacy["gate_evidence"].pop("bench_commit", None)
    out = J.parse_import(json.dumps(legacy))
    assert out["ok"] and out["artifact"]["current_stage"] == J.STAGE_IN_PROGRESS and not out["artifact"]["completion_evidence"][J.CHECK_SAVED] and out["artifact"]["bench_record"] is None
    assert all(v for k, v in out["artifact"]["completion_evidence"].items() if k != J.CHECK_SAVED)               # the eight earlier checks keep their credit
    older = json.loads(J.export_json(full))                                                                      # an even older export: no NengoDL, speech or edge evidence at all
    for gid in ("snn_tune", "lmu_judge", "spa_judge", "spatime_judge", "speech_judge", "edge_judge"):
        older["gate_evidence"].pop(gid, None)
    out = J.parse_import(json.dumps(older))
    assert out["ok"] and not out["artifact"]["completion_evidence"][J.CHECK_SAVED] and out["artifact"]["completion_evidence"]["Pruning"] is True
    assert out["artifact"]["bench_record"] is None


def test_the_commit_text_never_confuses_all_eight_built_with_committed():
    stage = next(s for s in ARC.content["stages"] if s["design_id"] == "CC15-M8-B2")
    g = ARC.content["gates"][COMMIT]
    assert g["commit"] is True and len(g["fields"]) == 6 and "not built" not in json.dumps(g) and "cannot be passed" not in json.dumps(g)
    assert stage["gate"] == COMMIT and stage["component"] == "ccbench_commit_lab" and "recomputed from the evidence" in stage["method"] and "never credit for having run" in stage["method"] + g["worked"] + "never credit for having run"
    assert not any("pending" in k for k in KEYS) and "not built yet" not in (ROOT / "components" / "cognitive_computing" / "ccbench_keys.py").read_text(encoding="utf-8").split("KEYS = {")[0]


# ---- the rendered commit stage ---------------------------------------------------------------------------------------------------------------------------------
def _seed(jr) -> None:
    from components.cognitive_computing.aster_testkit import SHARED_BACKEND
    from core import persistence as persist
    persist.save_course_artifact(SHARED_BACKEND, J.COURSE_ID, J.ARTIFACT_KEY, jr)


def test_the_commit_stage_refuses_an_incomplete_bench_names_what_is_open_and_hides_the_answers():
    at = kit.new_component("ccbench_commit_lab", COMMIT_CFG)
    t = _text(at)
    assert not at.exception and "still open" in t and "Pruning" in t and "✗ not yet" in " ".join(str(d.value.to_dict()) for d in at.dataframe)
    sheet = kit.commit_sheet(kit.full_bench_journal())
    kit.fill_gate(at, "t_cm", COMMIT, sheet)
    t = _text(at)
    assert not any("Committed" in s.value for s in at.success) and "cannot be checked until the lab results it refers to are recorded" in t and "Worked solution" not in " ".join(e.label for e in at.expander)
    assert "96" not in " ".join(e.value for e in at.error)


def test_wrong_then_corrected_then_committed_persists_across_a_rebuilt_session_and_exports():
    full = kit.full_bench_journal()
    _seed(full)
    at = kit.new_component("ccbench_commit_lab", COMMIT_CFG, durable=True)
    assert "still open" not in _text(at) and not any("committed" in s.value.lower() for s in at.success)
    good = kit.commit_sheet(full)
    kit.fill_gate(at, "t_cm", COMMIT, {**good, "own_runs": 4.0})
    assert not at.exception and not any("Committed" in s.value for s in at.success)
    assert "Worked solution" not in " ".join(e.label for e in at.expander) and "own_runs" not in _text(at)
    kit.fill_gate(at, "t_cm", COMMIT, good)
    assert any("Committed" in s.value for s in at.success) and any("Worked solution" in e.label for e in at.expander)
    store = at.session_state["ccbench_labbook_store"]
    assert store["current_stage"] == J.STAGE_FINAL and store["bench_record"]["execution_verified"] is False
    again = kit.new_component("ccbench_commit_lab", COMMIT_CFG, durable=True)
    assert not again.exception and any("Committed" in s.value for s in again.success) and any("committed" in s.value.lower() for s in again.success)
    assert again.session_state["ccbench_labbook_store"]["current_stage"] == J.STAGE_FINAL
    assert len(again.get("download_button")) == 1


# ================================================================================================================================================================
#                                                       THE PERSISTED G4 TRACE
# ================================================================================================================================================================
LAB = NG.LABS["spatime"]
REF = LABS / "nengodl" / "reference" / "spa_temporal_memory_reference.json"


def _ref() -> dict:
    return json.loads(REF.read_text(encoding="utf-8"))


def _lines(obj=None) -> list[str]:
    res = NG.validate_result(LAB, json.dumps(obj or _ref()))
    assert res["ok"], res["errors"]
    return NG.to_evidence(LAB, res["data"])


def test_the_trace_cannot_be_recomputed_from_the_old_evidence_so_one_compact_line_is_added():
    ev = _lines()
    assert ev[-1].startswith("Q|131|") and len(ev) == 17 and all(len(x) <= 200 for x in ev) and len(ev[-1]) < 120
    older = ev[:-1]
    d = NG.from_evidence(LAB, older)
    assert d["ok"] and "trace" not in d["data"]["final"]                                                       # nothing in the old lines determines the cosines of a spiking-free simulation
    back = NG.from_evidence(LAB, ev)["data"]["final"]
    ref = _ref()["final"]["trace"]
    assert [r["t"] for r in back["trace"]] == list(NG.TRACE_STEPS) and back["trace_id"] == 131
    for got, want in zip(back["trace"], ref):
        assert got["memory_sim"] == pytest.approx(want["memory_sim"], abs=5.1e-4) and got["output_sim"] == pytest.approx(want["output_sim"], abs=5.1e-4)
    assert NG.to_evidence(LAB, NG.from_evidence(LAB, ev)["data"]) == ev                                           # round trip through the compact line


def test_old_evidence_without_the_line_keeps_its_pass_and_never_receives_an_invented_trace():
    ev = _lines()
    older = ev[:-1]
    answers = {**kit.nengo_sheet("spatime_judge", NG.from_evidence(LAB, older)["data"]), "evidence": older}
    assert G.check("spatime_judge", answers, J.default_journal())["passed"]
    jr, res = J.record_gate(J.default_journal(), "spatime_judge", answers)
    assert res["passed"] and J.core_checks(jr)["NengoDL laboratories G2 to G4"] is False
    back = J.parse_import(J.export_json(jr))["artifact"]
    d = NG.from_evidence(LAB, back["gate_evidence"]["spatime_judge"]["answers"]["evidence"])["data"]
    assert "trace" not in d["final"] and J.gate_passed(back, "spatime_judge")
    new = {**kit.nengo_sheet("spatime_judge"), "evidence": ev}
    assert G.check("spatime_judge", new, J.default_journal())["passed"]
    assert NG.answer_keys(LAB, NG.from_evidence(LAB, ev)["data"]) == NG.answer_keys(LAB, NG.from_evidence(LAB, older)["data"])      # the trace changes no key and no credit


def test_a_malformed_reordered_or_out_of_range_trace_line_is_rejected_and_never_changes_credit():
    ev = _lines()
    base = NG.answer_keys(LAB, NG.from_evidence(LAB, ev)["data"])
    q = ev[-1]
    bad = {
        "wrong sequence": q.replace("Q|131|", "Q|130|"), "too few points": q.rsplit(";", 1)[0], "too many points": q + ";1,1", "value out of range": q.replace("-132,", "-1600,", 1), "not a number": q.replace("760", "7x0", 1),
        "fraction": q.replace("760,282", "0.76,0.28", 1), "empty": "Q|131|", "wrong tag": q.replace("Q|", "R|", 1), "extra field": q + "|9", "unicode digits": q.replace("131", "١٣١"),
    }
    for name, line in bad.items():
        assert not NG.from_evidence(LAB, ev[:-1] + [line])["ok"], name
    assert not NG.from_evidence(LAB, ev[:-1] + [q, q])["ok"]                                                        # two trace lines
    assert not NG.from_evidence(LAB, ev[:-2] + [q, ev[-2]])["ok"]                                                   # the trace line is last, not in the middle
    assert not NG.from_evidence(LAB, [q] + ev[:-1])["ok"]
    negative_end = q.rsplit(";", 1)[0] + ";545,-466"                                                                # a right answer cannot end with a negative similarity to the right code
    assert NG.from_evidence(LAB, ev[:-1] + [negative_end])["ok"]                                                    # the model's answer for that sequence was wrong, so no sign rule applies
    f = next(k for k, line in enumerate(ev) if line.startswith("F|"))
    right = ev[:f] + [ev[f][:8] + "4" + ev[f][9:]] + ev[f + 1:-1]                                                   # make the model's answer for sequence 131 (index 3 of the 32 test sequences) the right one, 4
    assert NG.from_evidence(LAB, right + [q])["ok"]
    assert not NG.from_evidence(LAB, right + [negative_end])["ok"]                                                  # a right answer cannot end with a negative similarity to the right code
    # a still-valid, edited trace (a reordering or a changed value) is only a different display: the keys and the pass are untouched
    pairs = q.split("|", 2)[2].split(";")
    for edited in ("Q|131|" + ";".join(reversed(pairs)), q.replace("760,282", "760,283")):
        d = NG.from_evidence(LAB, ev[:-1] + [edited])
        assert d["ok"] and NG.answer_keys(LAB, d["data"]) == base
        assert G.check("spatime_judge", {**kit.nengo_sheet("spatime_judge", d["data"]), "evidence": ev[:-1] + [edited]}, J.default_journal())["passed"]
    obj = _ref()
    row = next(r for r in obj["final"]["rows"] if r["id"] == 131)
    row["pred"] = 4                                                                                                # make the model's answer for the traced sequence the right one
    obj["final"]["score"] += 1
    assert NG.validate_result(LAB, json.dumps(obj))["ok"]
    obj["final"]["trace"][9]["output_sim"] = -0.4
    assert not NG.validate_result(LAB, json.dumps(obj))["ok"]                                                      # the same consistency rule on a freshly supplied file
    obj = _ref()
    obj["final"]["trace_id"] = 130
    assert not NG.validate_result(LAB, json.dumps(obj))["ok"]


def test_the_trace_is_hidden_before_a_pass_and_returns_after_a_rebuilt_session_and_an_import():
    from components.cognitive_computing import aster_testkit as tk
    del tk
    at = kit.new_component("ccbench_nengo_lab", SPATIME_CFG, durable=True)
    iid = "t_ed"
    at.radio(key=f"{iid}__w_source").set_value(kit.REFERENCE_CHOICE).run()
    t0 = _text(at)
    assert not at.exception and "Test sequence" not in " ".join(json.dumps(c.proto.spec) for c in at.get("plotly_chart")) and "not shown yet" in t0
    kit.fill_gate(at, iid, "spatime_judge", {**kit.nengo_sheet("spatime_judge"), "val_best": 3.0})
    assert not any("Validated" in s.value for s in at.success) and "Test sequence" not in " ".join(c.proto.spec for c in at.get("plotly_chart"))
    kit.fill_gate(at, iid, "spatime_judge", kit.nengo_sheet("spatime_judge"))
    specs = [c.proto.spec for c in at.get("plotly_chart")]
    assert any("Test sequence 131" in s for s in specs) and "Supply the result file again" not in _text(at)
    stored = at.session_state["ccbench_labbook_store"]["gate_evidence"]["spatime_judge"]["answers"]["evidence"]
    assert stored[-1].startswith("Q|131|")
    again = kit.new_component("ccbench_nengo_lab", SPATIME_CFG, durable=True)                                         # no file supplied: the stored evidence alone
    assert not again.exception and "Showing the accepted result stored when you passed this stage" in _text(again)
    assert any("Test sequence 131" in c.proto.spec for c in again.get("plotly_chart")) and "Reconstructed from the compact evidence" in _text(again)
    exported = json.loads(J.export_json(at.session_state["ccbench_labbook_store"]))
    imported = J.parse_import(json.dumps(exported))
    assert imported["ok"] and imported["artifact"]["gate_evidence"]["spatime_judge"]["answers"]["evidence"][-1] == stored[-1]
    final = NG.from_evidence(LAB, imported["artifact"]["gate_evidence"]["spatime_judge"]["answers"]["evidence"])["data"]["final"]
    assert len(final["trace"]) == 10 and final["trace_id"] == 131


def test_an_old_stored_pass_without_the_line_explains_that_the_file_is_needed_for_the_trace():
    older = _lines()[:-1]
    jr, res = J.record_gate(J.default_journal(), "spatime_judge", {**kit.nengo_sheet("spatime_judge", NG.from_evidence(LAB, older)["data"]), "evidence": older})
    assert res["passed"]
    _seed(jr)
    at = kit.new_component("ccbench_nengo_lab", SPATIME_CFG, durable=True)
    assert not at.exception and "Showing the accepted result stored when you passed this stage" in _text(at)
    assert "accepted before traces were stored" in _text(at) and not any("Test sequence" in c.proto.spec for c in at.get("plotly_chart"))
    at.radio(key="t_ed__w_source").set_value(kit.REFERENCE_CHOICE).run()                                               # supplying the file again shows the trace from the file
    assert any("Test sequence 131" in c.proto.spec for c in at.get("plotly_chart")) and "Read from the result file you supplied" in _text(at)


def test_the_commit_stage_and_the_trace_leave_the_isolation_and_hygiene_rules_intact():
    import ast
    for name in ("ccbench_commit_lab", "ccbench_arc", "ccbench_nengo"):
        tree = ast.parse((ROOT / "components" / "cognitive_computing" / f"{name}.py").read_text(encoding="utf-8"))
        mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not mods & {"nengo", "nengo_dl", "tensorflow", "keras", "torch", "subprocess", "pickle", "socket", "urllib", "requests", "os"}, (name, mods)
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
                assert n.func.id not in {"eval", "exec", "compile", "__import__", "open"}, (name, n.func.id)
    assert SC.from_evidence is not None
