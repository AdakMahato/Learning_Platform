"""Integration tests: real course discovery, real mission loader, the shared registry's single `qc_stage` component, the real Learn page and
mission engine (stage gating through require_completion), course switching and progress isolation."""
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_registry_adapter
from components.quantum_computing.test_qc_forms_generic import _fill
from core.course_loader import discover_courses, load_course
from core.mission_loader import load_mission

ROOT = pathlib.Path(__file__).resolve().parents[2]
ORIGINAL = {"cognitive_computing", "compiler_construction", "computer_architecture", "computer_networks", "machine_learning", "theory_of_computation"}
MISSION_IDS = [f"QC{a}-M{m}" for a in range(4) for m in range(1, 9)]


def test_roster_is_the_original_six_plus_quantum_computing_and_sorted():
    ids = [c.id for c in discover_courses()]
    assert ids == sorted(ids) and set(ids) == ORIGINAL | {"quantum_computing"} and len(ids) == 7


def test_course_definition():
    c = load_course("quantum_computing")
    assert c.id == "quantum_computing" and c.mission_order == MISSION_IDS and len(c.mission_order) == 32
    assert c.has_feature("missions") and not c.has_feature("concepts") and not c.has_feature("sandbox")


def test_all_32_missions_load_with_all_200_unique_stages_in_order():
    seen = []
    for mid in MISSION_IDS:
        m = load_mission("quantum_computing", mid)
        content = [s["id"] for s in qc_content.load_mission(mid)["stages"]]
        stages = [s for s in m.stages if s["type"] == "visualization"]
        assert [s["config"]["stage_id"] for s in stages] == content and all(s["component"] == "qc_stage" for s in stages)
        assert m.stages[-1]["type"] == "completion"
        for s, c in zip(stages, qc_content.load_mission(mid)["stages"]):
            assert bool(s.get("require_completion")) == (c["cls"] == "G"), s["config"]["stage_id"]      # only assessed gates block progress
        seen += content
    assert len(seen) == len(set(seen)) == 200


def test_the_component_is_registered_once_and_unknown_ids_fall_back_safely():
    from components import visualization_registry as reg
    assert "qc_stage" in reg._REGISTRY and "qc_stage" in reg._COMPLETION_CHECKS
    assert sum(1 for k in reg._REGISTRY if k.startswith("qc_")) == 1                                        # no duplicate registrations


def test_registry_file_change_is_additions_only_four_lines():
    before = (pathlib.Path.home() / "qclogs" / "visualization_registry.before_qc.py")
    if not before.exists():
        pytest.skip("pre-integration snapshot not available on this machine")
    old = before.read_bytes().decode("utf-8").splitlines()
    new = (ROOT / "components" / "visualization_registry.py").read_bytes().decode("utf-8").splitlines()
    import difflib
    d = [l for l in difflib.unified_diff(old, new, lineterm="", n=0) if not l.startswith(("---", "+++", "@@"))]
    assert all(l.startswith("+") for l in d) and len(d) == 4, d                                              # import, comment, registry entry, completion-check entry: additions only


# ---- adapter semantics -----------------------------------------------------------------------------------
def test_adapter_is_complete_semantics():
    code = ("import sys; sys.path.insert(0, r'__ROOT__')\nimport streamlit as st\nfrom components.quantum_computing import qc_registry_adapter as a\n"
            "a.render({'stage_id': 'QC0-M1-S2', 'instance_id': 'i_gate'})\na.render({'stage_id': 'QC0-M1-S1', 'instance_id': 'i_formative'})\n"
            "st.write('RESULT gate=%s formative=%s unseen=%s' % (a.is_complete('i_gate'), a.is_complete('i_formative'), a.is_complete('nobody')))").replace("__ROOT__", str(ROOT))
    at = AppTest.from_string(code, default_timeout=60).run()
    assert not at.exception and any("RESULT gate=False formative=True unseen=False" in m.value for m in at.markdown)


def test_adapter_rejects_malformed_stage_ids():
    with pytest.raises(qc_content.ContentError):
        qc_registry_adapter._mission_of("M1-S1")


# ---- the real Learn page / mission engine -----------------------------------------------------------------
def _page(mission_id, course="quantum_computing", extra=None):
    at = AppTest.from_file(str(ROOT / "pages" / "missions.py"), default_timeout=120)
    at.session_state["_active_course_id"] = course
    at.session_state["viewing_mission_id"] = mission_id
    for k, v in (extra or {}).items():
        at.session_state[k] = v
    return at.run()


def _btn(at, key):
    return next((b for b in at.button if b.key == key), None)


def test_real_engine_blocks_next_until_the_gate_is_passed_then_advances():
    at = _page("QC1-M1")
    assert not at.exception
    assert not _btn(at, "QC1-M1_0_next").disabled                                  # S1 is formative
    _btn(at, "QC1-M1_0_next").click().run()
    assert at.session_state["mission_states"]["QC1-M1"]["stage_index"] == 1
    assert _btn(at, "QC1-M1_1_next").disabled                                      # S2 is an assessed gate: blocked
    stage = qc_content.stage_by_id(qc_content.load_mission("QC1-M1"), "QC1-M1-S2")
    _fill(at, stage, wrong=True)
    _btn(at, "qc_QC1-M1-S2_submit").click().run()
    assert _btn(at, "QC1-M1_1_next").disabled
    assert "QC1-M1-S2" not in (at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else {})
    _fill(at, stage)
    _btn(at, "qc_QC1-M1-S2_submit").click().run()
    assert at.session_state["qc_evidence"]["QC1-M1-S2"] is True
    assert not _btn(at, "QC1-M1_1_next").disabled
    _btn(at, "QC1-M1_1_next").click().run()
    assert at.session_state["mission_states"]["QC1-M1"]["stage_index"] == 2


def test_reveal_never_unlocks_the_next_stage():
    at = _page("QC1-M1", extra={"mission_states": {"QC1-M1": {"stage_index": 1, "responses": {}, "completed_stages": {0}}}})
    stage = qc_content.stage_by_id(qc_content.load_mission("QC1-M1"), "QC1-M1-S2")
    _fill(at, stage, wrong=True)
    _btn(at, "qc_QC1-M1-S2_submit").click().run()
    _btn(at, "qc_QC1-M1-S2_reveal").click().run()
    assert _btn(at, "QC1-M1_1_next").disabled


def test_every_mission_renders_its_first_stage_in_the_real_engine():
    for mid in MISSION_IDS:
        at = _page(mid)
        assert not at.exception, mid
        assert any(f"{mid}-S1" in c.value for c in at.caption), mid


def test_last_stage_of_each_arc_renders_through_the_real_engine():
    for mid, last in (("QC0-M8", 7), ("QC1-M8", 7), ("QC2-M8", 7), ("QC3-M8", 7)):
        at = _page(mid, extra={"mission_states": {mid: {"stage_index": last, "responses": {}, "completed_stages": set(range(last))}}})
        assert not at.exception, mid


# ---- course switching and isolation ------------------------------------------------------------------------
def test_course_switching_A_B_A_B_keeps_content_and_progress_isolated():
    at = AppTest.from_file(str(ROOT / "pages" / "missions.py"), default_timeout=120)
    at.session_state["qc_evidence"] = {"QC0-M1-S2": True}
    for course, mission, expect_qc in (("quantum_computing", "QC0-M1", True), ("machine_learning", None, False), ("quantum_computing", "QC0-M1", True), ("computer_networks", None, False)):
        at.session_state["_active_course_id"] = course
        at.session_state["viewing_mission_id"] = mission
        at.run()
        assert not at.exception, course
        text = " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)
        assert ("QC0-M1" in text) == expect_qc, course
    ms = at.session_state["mission_states"] if "mission_states" in at.session_state else {}
    assert not any(k.startswith(("ML", "CN")) and k in ms and ms[k].get("completed_stages") for k in ms)       # visiting other courses wrote no progress for them


def test_learn_home_lists_all_32_missions_and_no_other_course_content():
    at = AppTest.from_file(str(ROOT / "pages" / "missions.py"), default_timeout=120)
    at.session_state["_active_course_id"] = "quantum_computing"
    at.run()
    assert not at.exception
    text = " ".join(m.value for m in at.markdown)
    page = text + " ".join(str(getattr(e, "label", "")) for e in at.expander) + " ".join(str(b.label) for b in at.button)
    assert "QC0-M1" in page or "The Brief" in page or "Quantum Briefing" in page
    assert "Aster" not in text and "OSI" not in text


def test_importing_the_registry_and_every_quantum_module_never_loads_qiskit():
    import subprocess, sys
    code = ("import sys; sys.path.insert(0, r'%s')\nimport components.visualization_registry as r\nimport components.quantum_computing.qc_registry_adapter, components.quantum_computing.qc_qiskit_bridge, components.quantum_computing.qc_form_ui\n"
            "bad = sorted(m for m in sys.modules if m.split('.')[0] in ('qiskit', 'qiskit_aer', 'qiskit_ibm_runtime'))\nprint('LOADED', bad)") % ROOT
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT).stdout
    assert "LOADED []" in out, out[-300:]


def test_main_requirements_unchanged_and_without_qiskit():
    import hashlib
    raw = (ROOT / "requirements.txt").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "6057fad0718692d040cb6cbf18c61c09e81f81885222a9d9623cc10b1a6bfbdd"
    assert b"q\x00i\x00s\x00k\x00i\x00t" not in raw and b"qiskit" not in raw.lower()


# ---- persistence contract (audit): what survives a reload ----------------------------------------------------
def test_a_gate_passed_in_an_earlier_session_stays_passed_through_mission_states_but_attempts_do_not():
    from components.quantum_computing.test_qc_forms_generic import _fill
    stage = qc_content.stage_by_id(qc_content.load_mission("QC1-M1"), "QC1-M1-S2")
    # session 1: pass the gate and press Next (the engine records stage index 1 as completed)
    at = _page("QC1-M1", extra={"mission_states": {"QC1-M1": {"stage_index": 1, "responses": {}, "completed_stages": {0}}}})
    _fill(at, stage)
    _btn(at, "qc_QC1-M1-S2_submit").click().run()
    _btn(at, "QC1-M1_1_next").click().run()
    saved = at.session_state["mission_states"]["QC1-M1"]
    assert 1 in saved["completed_stages"] and saved["stage_index"] == 2
    # session 2 (browser refresh): session evidence is gone, only the persisted mission_states come back; go back to the gate stage
    at2 = _page("QC1-M1", extra={"mission_states": {"QC1-M1": {"stage_index": 1, "responses": {}, "completed_stages": {0, 1}}}})
    assert "QC1-M1-S2" not in (at2.session_state["qc_evidence"] if "qc_evidence" in at2.session_state else {})
    assert not _btn(at2, "QC1-M1_1_next").disabled                                   # a persisted pass keeps Next available
    assert any("already passed this gate" in i.value for i in at2.info)
    att = at2.session_state["qc_attempts"]["QC1-M1-S2"] if "qc_attempts" in at2.session_state and "QC1-M1-S2" in at2.session_state["qc_attempts"] else None
    assert att is None or (att.submissions == 0 and not att.passed)                  # attempts/hints are session-only: a fresh start
    # a stage that was NOT persisted as completed still blocks
    at3 = _page("QC1-M1", extra={"mission_states": {"QC1-M1": {"stage_index": 1, "responses": {}, "completed_stages": {0}}}})
    assert _btn(at3, "QC1-M1_1_next").disabled


def test_reset_clears_only_that_gates_session_evidence_not_persisted_progress():
    from components.quantum_computing.test_qc_forms_generic import _fill
    stage = qc_content.stage_by_id(qc_content.load_mission("QC1-M1"), "QC1-M1-S2")
    at = _page("QC1-M1", extra={"mission_states": {"QC1-M1": {"stage_index": 1, "responses": {}, "completed_stages": {0}}}, "qc_evidence": {"QC0-M1-S2": True}})
    _fill(at, stage)
    _btn(at, "qc_QC1-M1-S2_submit").click().run()
    _btn(at, "qc_QC1-M1-S2_reset").click().run()
    assert at.session_state["qc_evidence"] == {"QC0-M1-S2": True}                    # unrelated evidence untouched
    assert at.session_state["mission_states"]["QC1-M1"]["completed_stages"] == {0}   # platform progress untouched
