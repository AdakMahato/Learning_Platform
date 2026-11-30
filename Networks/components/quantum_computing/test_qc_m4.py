"""QC0-M4 tests: interference model, head-to-tail figure, gates, AppTest flows. Expected values are hand-derived."""
import math
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_figures, qc_gate, qc_interference as qi, qc_content

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = qc_content.load_mission("QC0-M4")
S = {s["id"]: s for s in M["stages"]}
SID = lambda n: f"QC0-M4-S{n}"


def test_stage_ids_and_classes():
    assert list(S) == [SID(i) for i in range(1, 7)]
    assert [S[SID(i)]["cls"] for i in range(1, 7)] == ["F", "G", "G", "G", "G", "G"]


# ---- model: amplitudes are added BEFORE squaring --------------------------------------------------------
@pytest.mark.parametrize("a1,a2,A,p,pinc", [(0.3, 0.3, 0.6, 0.36, 0.18), (0.5, 0.5, 1.0, 1.0, 0.5), (0.5, -0.5, 0.0, 0.0, 0.5), (0.3, 0.3j, 0.3 + 0.3j, 0.18, 0.18)])
def test_interference_fixtures(a1, a2, A, p, pinc):
    r = qi.interfere(a1, a2)
    assert abs(r["A"] - A) < 1e-12 and abs(r["p_coherent"] - p) < 1e-12 and abs(r["p_incoherent"] - pinc) < 1e-12


def test_coherent_equals_classical_sum_only_for_a_quarter_turn():
    r = qi.interfere(0.3, 0.3j)
    assert abs(r["p_coherent"] - r["p_incoherent"]) < 1e-12
    r = qi.interfere(0.3, 0.3)
    assert r["p_coherent"] > r["p_incoherent"]
    r = qi.interfere(0.3, -0.3)
    assert r["p_coherent"] < r["p_incoherent"]


def test_s5_values_one_eighth():
    a = 1 / math.sqrt(8)
    r = qi.interfere(a, a)
    assert abs(r["p_coherent"] - 0.5) < 1e-12 and abs(r["p_incoherent"] - 0.25) < 1e-12 and abs(r["p_path1"] - 1 / 8) < 1e-12
    assert abs(abs(2 / math.sqrt(8)) ** 2 - 0.5) < 1e-12                     # independent route


def test_diagnosis_and_relative_phase():
    assert qi.diagnose(0.5, 0.5) == "constructive" and qi.diagnose(0.5, -0.5) == "destructive" and qi.diagnose(0.3, 0.3j) == "partial"
    assert qi.diagnose(0, 0.3) == "none" and qi.diagnose(0.3, -0.5) == "partial_antiparallel"
    assert abs(qi.relative_phase(0.3, 0.3j) - math.pi / 2) < 1e-12 and abs(qi.relative_phase(0.5, -0.5) - math.pi) < 1e-12
    assert qi.relative_phase(0, 0.3) is None


def test_nonfinite_rejected():
    with pytest.raises(ValueError):
        qi.interfere(complex(float("nan"), 0), 1)


# ---- figure: head to tail --------------------------------------------------------------------------------
def test_sum_figure_is_head_to_tail_with_resultant():
    fig = qc_figures.sum_fig(0.3, 0.3j)
    a1, a2, A = fig.data
    assert list(a1.x) == [0, 0.3] and list(a1.y) == [0, 0]
    assert list(a2.x) == [0.3, 0.3] and list(a2.y) == [0, 0.3]                   # starts at the tip of a1
    assert list(A.x) == [0, 0.3] and list(A.y) == [0, 0.3]                         # resultant from the origin
    assert fig.layout.yaxis.scaleanchor == "x"


def test_sum_figure_cancellation_draws_zero_resultant_marker():
    fig = qc_figures.sum_fig(0.5, -0.5)
    assert any("(zero)" in (t.name or "") for t in fig.data)


# ---- gates -------------------------------------------------------------------------------------------------
def g(n):
    return {**S[SID(n)]["gate"], "id": SID(n)}


def test_s2_gate():
    ok = {"nums": {"A_re": 0.6, "A_im": 0, "p": 0.36}, "choice": "increases"}
    assert qc_gate.grade(g(2), ok).passed
    assert qc_gate.grade(g(2), {**ok, "nums": {**ok["nums"], "p": 0.18}}).failed == ("nums:p",)
    assert qc_gate.grade(g(2), {**ok, "choice": "same"}).failed == ("choice:choice",)
    assert not qc_gate.grade(g(2), {"nums": ok["nums"]}).passed


def test_s3_s4_gates_and_tolerances():
    assert qc_gate.grade(g(3), {"nums": {"A_re": 1, "A_im": 0, "p": 1}}).passed
    assert qc_gate.grade(g(3), {"nums": {"A_re": 0.5, "A_im": 0, "p": 0.5}}).failed == ("nums:A_re", "nums:p")
    assert qc_gate.grade(g(4), {"nums": {"A_re": 0, "A_im": 0, "p": 0}}).passed
    assert not qc_gate.grade(g(4), {"nums": {"A_re": 1e-9, "A_im": 0, "p": 0}}).passed            # tol 1e-12
    assert not qc_gate.grade(g(4), {"nums": {"A_re": 0, "A_im": 0, "p": 0.25}}).passed          # subtract-probabilities style answer


def test_s5_and_s6_gates():
    assert qc_gate.grade(g(5), {"nums": {"coh": 0.5, "inc": 0.25}, "choice": "a"}).passed
    assert not qc_gate.grade(g(5), {"nums": {"coh": 0.25, "inc": 0.25}, "choice": "a"}).passed
    ok = {"nums": {"A_re": 0.3, "A_im": 0.3, "p": 0.18}, "choice": "partial"}
    assert qc_gate.grade(g(6), ok).passed
    for wrong in ("constructive", "destructive"):
        assert not qc_gate.grade(g(6), {**ok, "choice": wrong}).passed
    assert not qc_gate.grade(g(6), {**ok, "nums": {**ok["nums"], "A_re": 0.6, "A_im": 0}}).passed      # magnitudes added as 0.6


def test_s6_diagnosis_matches_the_model():
    assert qi.diagnose(0.3, 0.3j) == S[SID(6)]["gate"]["parts"]["choice"]["key"]


# ---- AppTest -----------------------------------------------------------------------------------------------
def _app():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC0-M4')"
    return AppTest.from_string(code, default_timeout=90).run()


def _btn(at, key):
    return next(b for b in at.button if b.key == key)


def _ev(at):
    return at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else {}


def _fill(at, sid, fields):
    for k, v in fields.items():
        at.text_input(key=f"qc_{sid}_{k}").set_value(v)


def test_renders_with_no_credit_and_five_gates():
    at = _app()
    assert not at.exception and not _ev(at)
    assert [b.key for b in at.button if b.key.endswith("_submit")] == [f"qc_{SID(i)}_submit" for i in range(2, 7)]


def test_which_path_toggle_switches_rule():
    at = _app()
    assert any("Interference is possible" in s.value for s in at.success)
    at.toggle(key=f"qc_{SID(1)}_info").set_value(True).run()
    assert any("P = P1 + P2" in w.value for w in at.warning) and not _ev(at)


def test_lab_controls_drive_amplitude_then_square():
    at = _app()
    sid = SID(2)
    m = lambda: {x.label: x.value for x in reversed(list(at.metric))}      # first occurrence (stage S2) wins
    assert m()["Total amplitude |A|"] == "0.7" and m()["Coherent probability |A|^2"] == "0.49"       # exploration pair (0.2, 0.5), not the assessed fixture (0.3, 0.3)
    at.selectbox(key=f"qc_{sid}_p2").set_value("pi").run()
    assert m()["Total amplitude |A|"] == "0.3" and m()["Coherent probability |A|^2"] == "0.09"
    assert m()["Classical sum P1 + P2 (not the coherent rule)"] == "0.29"       # 0.2^2 + 0.5^2
    _btn(at, f"qc_{sid}_resetctl").click().run()
    assert m()["Total amplitude |A|"] == "0.7" and not _ev(at)


def test_s2_full_cycle_with_misconception_hints_reveal_reset():
    at = _app()
    sid = SID(2)
    _fill(at, sid, {"A_re": "0.6", "A_im": "0", "f_p": "0.18"})
    at.radio(key=f"qc_{sid}_choice").set_value("increases").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert any("classical rule" in w.value for w in at.warning) and any("Hint 1" in i.value for i in at.info)
    _btn(at, f"qc_{sid}_submit").click().run()
    assert any("Hint 2" in i.value for i in at.info)
    _btn(at, f"qc_{sid}_reveal").click().run()
    assert sid not in _ev(at)
    at.text_input(key=f"qc_{sid}_f_p").set_value("0.36").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True
    _btn(at, f"qc_{sid}_reset").click().run()
    assert sid not in _ev(at)


def test_s3_banner_and_pass():
    at = _app()
    assert any("One-output-channel model" in i.value for i in at.info)
    sid = SID(3)
    _fill(at, sid, {"A_re": "1", "A_im": "0", "f_p": "1"})
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True


def test_s4_cancellation_pass_and_wrong_answer():
    at = _app()
    sid = SID(4)
    _fill(at, sid, {"A_re": "0", "A_im": "0", "f_p": "0.25"})
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert sid not in _ev(at) and any("Do not subtract probabilities" in w.value for w in at.warning)
    at.text_input(key=f"qc_{sid}_f_p").set_value("0").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True


def test_s5_model_switch_and_gate():
    at = _app()
    sid = SID(5)
    assert any(x.label.startswith("Selected-event") and x.value == "0.64" for x in at.metric)
    at.radio(key=f"qc_{sid}_model").set_value("incoherent").run()
    assert any(x.label.startswith("Selected-event") and x.value == "0.32" for x in at.metric)
    at.selectbox(key=f"qc_{sid}_rel").set_value("pi").run()
    assert any(x.label.startswith("Selected-event") and x.value == "0.32" for x in at.metric)           # incoherent value ignores phase
    at.radio(key=f"qc_{sid}_model").set_value("coherent").run()
    assert any(x.label.startswith("Selected-event") and x.value == "0" for x in at.metric)
    _fill(at, sid, {"f_coh": "1/2", "f_inc": "1/4"})
    at.radio(key=f"qc_{sid}_choice").set_value("b").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert sid not in _ev(at) and any("own model" in w.value for w in at.warning)
    at.radio(key=f"qc_{sid}_choice").set_value("a").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True


def test_s6_quarter_turn_pass_and_diagnosis_feedback():
    at = _app()
    sid = SID(6)
    assert [x.value for x in at.metric if x.label == "Coherent probability |A|^2"][-1] == "0.2"       # S6 exploration pair (0.4, 0.2i), not the assessed (0.3, 0.3i)
    _fill(at, sid, {"A_re": "0.3", "A_im": "0.3", "f_p": "0.18"})
    at.radio(key=f"qc_{sid}_choice").set_value("constructive").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert sid not in _ev(at) and any("aligned" in w.value or "imaginary axis" in w.value for w in at.warning)
    at.radio(key=f"qc_{sid}_choice").set_value("partial").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True


def test_earlier_missions_still_render():
    for mid in ("QC0-M1", "QC0-M2", "QC0-M3"):
        code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
        assert not AppTest.from_string(code, default_timeout=60).run().exception
