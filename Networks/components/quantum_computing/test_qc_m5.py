"""QC0-M5 tests. Expected values are hand-derived; sampler checked against an independent SplitMix64 reference."""
import math
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_gate, qc_math

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = qc_content.load_mission("QC0-M5")
S = {s["id"]: s for s in M["stages"]}
SID = lambda n: f"QC0-M5-S{n}"


def ref_u(seed, n):
    mod, s, out = 2 ** 64, seed, []
    for _ in range(n):
        s = (s + 0x9E3779B97F4A7C15) % mod
        z = (s ^ (s >> 30)) * 0xBF58476D1CE4E5B9 % mod
        z = (z ^ (z >> 27)) * 0x94D049BB133111EB % mod
        out.append(((z ^ (z >> 31)) >> 11) / float(1 << 53))
    return out


def test_stage_ids_and_classes():
    assert list(S) == [SID(i) for i in range(1, 7)]
    assert [S[SID(i)]["cls"] for i in range(1, 7)] == ["F", "F", "G", "G", "F", "G"]


def test_report_arithmetic_independent():
    k = S[SID(3)]["interaction"]["report"]
    assert k["k0"] + k["k1"] == k["n"] and k["k0"] / k["n"] == 0.71 and k["n"] * k["p0"] == 75
    n6 = S[SID(6)]["gate"]["parts"]["nums"]["key"]
    assert n6 == {"f0": 0.71, "exp": 75, "dev": -4} and 71 - 100 * 0.75 == -4


def test_post_measurement_logic_behind_s4():
    p, post = qc_math.post_measurement_state(qc_math.KET_PLUS, qc_math.KET1)
    assert abs(p - 0.5) < 1e-12 and all(abs(a - b) < 1e-12 for a, b in zip(post, [0, 1]))
    assert qc_math.born_probabilities(post) == [0.0, 1.0]                      # immediate repeat of Z on |1>
    assert all(abs(x - 0.5) < 1e-12 for x in qc_math.born_probabilities(qc_math.KET_PLUS))
    with pytest.raises(qc_math.QCMathError):
        qc_math.post_measurement_state(qc_math.KET1, qc_math.KET0)             # zero-probability outcome refused


def test_s2_state_pairs_have_identical_z_and_different_phase():
    st_ = S[SID(5)]["interaction"]["states"]
    ps = {k: qc_math.born_probabilities([complex(*a) for a in v["amps"]]) for k, v in st_.items()}
    assert all(all(abs(x - 0.5) < 1e-9 for x in p) for p in ps.values())
    assert st_["plus"]["amps"] != st_["minus"]["amps"]


def g(n):
    return {**S[SID(n)]["gate"], "id": SID(n)}


def test_s3_gate():
    ok = {"nums": {"exp": 75, "obs": 71, "freq": 0.71}, "choice": "b"}
    assert qc_gate.grade(g(3), ok).passed
    for wrong in "acd":
        assert not qc_gate.grade(g(3), {**ok, "choice": wrong}).passed and wrong in g(3)["wrong_feedback"]
    assert qc_gate.grade(g(3), {**ok, "nums": {**ok["nums"], "exp": 71}}).failed == ("nums:exp",)


def test_s4_gate():
    assert qc_gate.grade(g(4), {"same": 1, "fresh0": 0.5, "fresh1": 0.5}).passed
    r = qc_gate.grade(g(4), {"same": 0.5, "fresh0": 0.5, "fresh1": 0.5})
    assert r.failed == ("same",)                                            # every-measurement-is-fresh answer


def test_s6_gate():
    ok = {"nums": {"f0": 0.71, "exp": 75, "dev": -4}, "interp": ["fluct", "basis", "phase"]}
    assert qc_gate.grade(g(6), ok).passed
    assert not qc_gate.grade(g(6), {**ok, "interp": ["fluct", "basis"]}).passed                  # missing a justified statement
    r = qc_gate.grade(g(6), {**ok, "interp": ["fluct", "basis", "phase", "amps"]})
    assert not r.passed and "interp:amps" in r.failed
    assert not qc_gate.grade(g(6), {**ok, "nums": {**ok["nums"], "dev": 4}}).passed              # sign of the deviation matters


# ---- AppTest ------------------------------------------------------------------------------------------------
def _app():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC0-M5')"
    return AppTest.from_string(code, default_timeout=90).run()


def _btn(at, key):
    return next(b for b in at.button if b.key == key)


def _ev(at):
    return at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else {}


def _fill(at, sid, fields):
    for k, v in fields.items():
        at.text_input(key=f"qc_{sid}_{k}").set_value(v)


def test_renders_no_credit_three_gates():
    at = _app()
    assert not at.exception and not _ev(at)
    assert [b.key for b in at.button if b.key.endswith("_submit")] == [f"qc_{SID(i)}_submit" for i in (3, 4, 6)]


def test_single_shot_records_seeded_outcomes_and_grants_nothing():
    at = _app()
    sid = SID(1)
    for _ in range(3):
        _btn(at, f"qc_{sid}_run").click().run()
    assert at.session_state[f"qc_{sid}_count"] == 3
    want = [0 if u < 0.75 else 1 for u in ref_u(105, 3)]
    assert any("Your record" in m.value and ", ".join(map(str, want)) in m.value for m in at.markdown)
    _btn(at, f"qc_{sid}_clear").click().run()
    assert at.session_state[f"qc_{sid}_count"] == 0 and not _ev(at)


def test_repeated_shots_counts_match_reference_and_seed_controls():
    at = _app()
    sid = SID(2)
    at.select_slider(key=f"qc_{sid}_n").set_value(1000).run()
    k0 = sum(1 for u in ref_u(105, 1000) if u < 0.75)
    assert str(k0) in [m.value for m in at.metric if m.label == "Observed zeros"] and k0 == 742
    _btn(at, f"qc_{sid}_new").click().run()
    assert at.session_state[f"qc_{sid}_seed"] == 106
    at.toggle(key=f"qc_{sid}_expert").set_value(True).run()
    at.number_input(key=f"qc_{sid}_seedin").set_value(7).run()
    k7 = sum(1 for u in ref_u(7, 1000) if u < 0.75)
    assert str(k7) in [m.value for m in at.metric if m.label == "Observed zeros"]
    at.radio(key=f"qc_{sid}_pred").set_value("one").run()
    assert any("smaller probability" in i.value for i in at.info) and not _ev(at)


def test_s3_gate_cycle():
    at = _app()
    sid = SID(3)
    _fill(at, sid, {"f_exp": "75", "f_obs": "71", "f_freq": "0.71"})
    at.radio(key=f"qc_{sid}_choice").set_value("a").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert sid not in _ev(at) and any("Expected does not mean guaranteed" in w.value for w in at.warning)
    assert any("Hint 1" in i.value for i in at.info)
    at.radio(key=f"qc_{sid}_choice").set_value("b").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True
    _btn(at, f"qc_{sid}_reset").click().run()
    assert sid not in _ev(at)


def test_s4_timeline_follows_the_ideal_post_state_and_gate():
    at = _app()
    sid = SID(4)
    txt = lambda: " ".join(m.value for m in at.markdown)
    assert "outcome **0**" in txt() and "P(0) = 1.0000, P(1) = 0.0000" in txt()           # exploration state (sqrt(3)/2, 1/2), seed 105: first outcome 0, repeat gives 0
    at.radio(key=f"qc_{sid}_branch").set_value("fresh").run()
    assert "P(0) = 0.7500, P(1) = 0.2500" in txt()
    _fill(at, sid, {"f_same": "0.5", "f_fresh0": "0.5", "f_fresh1": "0.5"})
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert sid not in _ev(at) and any("not every measurement is a fresh trial" in w.value.lower() for w in at.warning)
    at.text_input(key=f"qc_{sid}_f_same").set_value("1").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True


def test_s5_identical_z_statistics_warning_and_prediction():
    at = _app()
    sid = SID(5)
    assert any("Identical Z statistics" in w.value for w in at.warning)               # default A=plus, B=minus
    at.selectbox(key=f"qc_{sid}_B").set_value("plus").run()
    assert any("same state twice" in i.value for i in at.info)
    at.radio(key=f"qc_{sid}_pred").set_value("basis").run()
    assert not _ev(at)


def test_s6_gate_cycle_with_decoy_and_reveal():
    at = _app()
    sid = SID(6)
    _fill(at, sid, {"f_f0": "0.71", "f_exp": "75", "f_dev": "-4"})
    for k in ("fluct", "basis", "phase", "amps"):
        at.checkbox(key=f"qc_{sid}_st_{k}").set_value(True)
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert sid not in _ev(at) and any("Hint 1" in i.value for i in at.info)
    _btn(at, f"qc_{sid}_submit").click().run()
    assert any("Hint 2" in i.value for i in at.info)
    _btn(at, f"qc_{sid}_reveal").click().run()
    assert sid not in _ev(at)
    at.checkbox(key=f"qc_{sid}_st_amps").set_value(False).run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True
    _btn(at, f"qc_{sid}_reset").click().run()
    assert sid not in _ev(at)


def test_progress_counts_three_gates():
    at = _app()
    sid = SID(4)
    _fill(at, sid, {"f_same": "1", "f_fresh0": "0.5", "f_fresh1": "1/2"})
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert "Mission gates passed: 1 of 3" in str(at.get("progress")[0].proto.text)


def test_earlier_missions_still_render():
    for mid in ("QC0-M1", "QC0-M2", "QC0-M3", "QC0-M4"):
        code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
        assert not AppTest.from_string(code, default_timeout=60).run().exception
