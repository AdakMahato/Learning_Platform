"""Content-wide hygiene + QC0-M8 specifics: YAML scalar traps, rubric grader, completion summary only from passed gates."""
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_gate

ROOT = pathlib.Path(__file__).resolve().parents[2]
MISSIONS = qc_content.available_missions()


def _walk(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            assert isinstance(k, str), f"non-string key {k!r} at {path}"          # YAML turns true/false/yes/no/on/off/null into non-strings
            yield from _walk(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, f"{path}[{i}]")
    else:
        yield path, node


@pytest.mark.parametrize("mid", MISSIONS)
def test_no_yaml_scalar_traps_in_ids_keys_or_answer_labels(mid):
    data = qc_content.load_mission(mid)
    for s in data["stages"]:
        for path, v in _walk({"i": s.get("interaction", {}), "g": s.get("gate", {})}):
            if path.endswith(("/key", )) or "/categories" in path or "/options" in path or "/tiles" in path or "/items" in path or "/correct" in path or "/decoy" in path:
                assert not isinstance(v, bool) and v is not None, f"{s['id']}{path}: {v!r} is not a string answer/label"


@pytest.mark.parametrize("mid", MISSIONS)
def test_every_stage_has_teaching_and_real_interaction_and_gate_class_matches(mid):
    data = qc_content.load_mission(mid)
    for s in data["stages"]:
        assert len(s["teaching"].strip()) > 80, s["id"]
        assert s["interaction"].get("kind"), s["id"]
        assert (s["cls"] == "G") == ("gate" in s), s["id"]


def test_checklist_classes_agree_with_content():
    import csv
    p = ROOT / "docs" / "course_design" / "quantum_computing" / "implementation" / "batch1" / "BATCH1_STAGE_CHECKLIST.csv"
    cls = {r["stage_id"]: r["assessment_class"] for r in csv.DictReader(p.open(encoding="utf-8"))}
    for mid in MISSIONS:
        for s in qc_content.load_mission(mid)["stages"]:
            assert cls[s["id"]] == s["cls"], s["id"]


# ---- rubric grader -----------------------------------------------------------------------------------------
def rub():
    m = qc_content.load_mission("QC0-M8")
    return {**next(s for s in m["stages"] if s["id"] == "QC0-M8-S3")["gate"], "id": "x"}


def test_rubric_pass_needs_five_correct_and_no_critical():
    g = rub()
    slots = list(g["slots"])
    allok = {n: "ok" for n in slots}
    assert qc_gate.grade(g, allok).passed
    one_vague = {**allok, slots[0]: "vague"}
    assert qc_gate.grade(g, one_vague).passed                                   # 5 of 6
    two_vague = {**allok, slots[0]: "vague", slots[1]: "vague"}
    assert not qc_gate.grade(g, two_vague).passed                               # 4 of 6
    crit = {**allok, slots[0]: "bad"}
    r = qc_gate.grade(g, crit)
    assert not r.passed and r.failed == (f"{slots[0]}:critical",)               # 5 correct but a critical misconception fails
    assert not qc_gate.grade(g, {}).passed


# ---- M8 app behaviour ------------------------------------------------------------------------------------------
def _app(mid="QC0-M8"):
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
    return AppTest.from_string(code, default_timeout=120).run()


def test_m8_s2_rationale_after_pass_and_item_feedback():
    at = _app()
    sid = "QC0-M8-S2"
    key = {"s1": "wrong", "s2": "valid", "s3": "valid", "s4": "wrong", "s5": "wrong", "s6": "valid"}
    bad = {**key, "s1": "valid"}
    for k, v in bad.items():
        at.radio(key=f"qc_{sid}_triage_{k}").set_value(v)
    at.run()
    next(b for b in at.button if b.key == f"qc_{sid}_submit").click().run()
    assert any("not two readable answers" in w.value for w in at.warning)
    at.radio(key=f"qc_{sid}_triage_s1").set_value("wrong").run()
    next(b for b in at.button if b.key == f"qc_{sid}_submit").click().run()
    assert at.session_state["qc_evidence"][sid] is True and any("Rationale." in m.value for m in at.markdown)


def test_m8_diagnostics_never_credit_or_block():
    at = _app()
    for q in ("q1", "q2", "q3"):
        at.radio(key=f"qc_QC0-M8-S4_probe_{q}").set_value("a").run()
        at.radio(key=f"qc_QC0-M8-S5_probe_{q}").set_value("a").run()
    assert any("Worked example" in i.value for i in at.info) and any("Refresher recommended" in i.value for i in at.info)
    assert not (at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else {})


def test_m8_completion_screen_is_earned_only_from_gates():
    at = _app()
    assert any("Arc 0 is not complete yet" in w.value for w in at.warning)
    at2 = AppTest.from_string(
        f"import sys; sys.path.insert(0, r'{ROOT}')\nimport streamlit as st\nfrom components.quantum_computing import qc_content\n"
        "st.session_state['qc_evidence'] = {s['id']: True for m in ['QC0-M%d' % i for i in range(1, 9)] for s in qc_content.load_mission(m)['stages'] if s['cls'] == 'G'}\n"
        "from components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC0-M8')", default_timeout=120).run()
    assert not at2.exception and any("Arc 0 complete" in s.value for s in at2.success)
