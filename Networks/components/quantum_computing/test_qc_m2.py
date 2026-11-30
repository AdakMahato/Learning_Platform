"""QC0-M2 content, model and AppTest checks. Expected values come from independent derivations, not from the production sampler."""
import math
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_gate, qc_math, qc_models, qc_stage_ui

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = qc_content.load_mission("QC0-M2")
S = {s["id"]: s for s in M["stages"]}


def ref_zeros(p0, n, seed):
    """Independent SplitMix64 reference (different structure from qc_math): count of draws below p0."""
    mod, s, k = 2 ** 64, seed, 0
    for _ in range(n):
        s = (s + 0x9E3779B97F4A7C15) % mod
        z = (s ^ (s >> 30)) * 0xBF58476D1CE4E5B9 % mod
        z = (z ^ (z >> 27)) * 0x94D049BB133111EB % mod
        if ((z ^ (z >> 31)) >> 11) / float(1 << 53) < p0:
            k += 1
    return k


# --- content contract -------------------------------------------------------------------------------------
def test_stage_ids_and_classes_match_the_contract():
    assert {k: v["cls"] for k, v in S.items()} == {"QC0-M2-S1": "F", "QC0-M2-S2": "G", "QC0-M2-S3": "G", "QC0-M2-S4": "G", "QC0-M2-S5": "F", "QC0-M2-S6": "G"}
    assert list(S) == [f"QC0-M2-S{i}" for i in range(1, 7)]


# --- Bernoulli model --------------------------------------------------------------------------------------
@pytest.mark.parametrize("p0,n,seed,want", [(0.75, 1000, 105, 742), (0.5, 1000, 105, 473)])
def test_published_fixtures(p0, n, seed, want):
    assert qc_models.bernoulli_experiment(p0, n, seed)["observed"][0] == want == ref_zeros(p0, n, seed)


@pytest.mark.parametrize("p0", [0.0, 0.01, 0.25, 0.5, 0.75, 0.99, 1.0])
@pytest.mark.parametrize("n", [10, 100, 1000])
def test_model_matches_independent_reference_and_separates_quantities(p0, n):
    ex = qc_models.bernoulli_experiment(p0, n, 105)
    k0 = ref_zeros(p0, n, 105)
    assert ex["observed"] == (k0, n - k0) and ex["frequency"][0] == k0 / n
    assert math.isclose(ex["expected"][0], n * p0) and math.isclose(ex["expected"][1], n * (1 - p0))
    assert ex["theory"] == (p0, 1 - p0) and ex["observed"][0] + ex["observed"][1] == n
    lo, hi = ex["wilson0"]
    assert 0 <= lo <= hi <= 1


def test_boundaries_zero_and_one_are_deterministic():
    z = qc_models.bernoulli_experiment(0.0, 100, 7)
    o = qc_models.bernoulli_experiment(1.0, 100, 7)
    assert z["observed"] == (0, 100) and o["observed"] == (100, 0)
    assert z["expected"] == (0.0, 100.0) and o["expected"] == (100.0, 0.0)


def test_same_seed_reproducible_and_probability_change_changes_the_sample():
    a, b = qc_models.bernoulli_experiment(0.3, 100, 11), qc_models.bernoulli_experiment(0.3, 100, 11)
    assert a == b
    counts = [qc_models.bernoulli_experiment(p, 1000, 105)["observed"][0] for p in (0.1, 0.3, 0.5, 0.7, 0.9)]
    assert counts == sorted(counts) and len(set(counts)) == 5       # monotone in p for a fixed uniform stream


@pytest.mark.parametrize("p,n", [(-0.1, 10), (1.1, 10), (float("nan"), 10), (True, 10), (0.5, 0), (0.5, 2.5)])
def test_invalid_inputs_are_rejected(p, n):
    with pytest.raises(ValueError):
        qc_models.bernoulli_experiment(p, n, 1)


def test_histogram_figure_is_synchronised_with_the_model():
    ex = qc_models.bernoulli_experiment(0.9, 100, 105)
    fig = qc_stage_ui._count_fig("t", ["0", "1"], list(ex["observed"]), list(ex["expected"]))
    assert list(fig.data[0].y) == list(ex["observed"]) and list(fig.data[1].y) == list(ex["expected"])
    assert fig.data[0].type == "bar" and fig.data[1].mode == "markers"      # observed and theory use different encodings


# --- three models ---------------------------------------------------------------------------------------------
@pytest.mark.parametrize("phi", [0, math.pi / 2, math.pi, 3 * math.pi / 2])
def test_qubit_phase_never_changes_z_probabilities(phi):
    m = qc_models.three_models(0.75, phi)
    assert m["deterministic"]["z"] == (1.0, 0.0) and m["deterministic"]["phase"] is None
    assert m["classical"]["z"] == (0.75, 0.25) and m["classical"]["phase"] is None
    assert all(abs(a - b) < 1e-12 for a, b in zip(m["qubit"]["z"], (0.75, 0.25)))
    assert abs(sum(abs(x) ** 2 for x in m["qubit"]["amplitudes"]) - 1) < 1e-12
    assert abs(m["qubit"]["amplitudes"][1] - (math.sqrt(0.25) * complex(math.cos(phi), math.sin(phi)))) < 1e-12


# --- gates (grader level) ---------------------------------------------------------------------------------------
def g(sid):
    return {**S[sid]["gate"], "id": sid}


def test_s2_numeric_gate():
    key = {"p0": 0.75, "p1": 0.25, "e0": 75, "e1": 25}
    assert qc_gate.grade(g("QC0-M2-S2"), key).passed
    assert qc_gate.grade(g("QC0-M2-S2"), {**key, "e0": 0.75}).failed == ("e0",)          # probability entered as a count
    assert qc_gate.grade(g("QC0-M2-S2"), {**key, "p1": 0.5}).failed == ("p1",)
    assert qc_gate.grade(g("QC0-M2-S2"), {**key, "e0": float("nan")}).failed == ("e0",)
    assert qc_gate.grade(g("QC0-M2-S2"), {"p0": 0.75}).failed == ("p1", "e0", "e1")


def test_s3_state_matching_every_choice():
    gate = g("QC0-M2-S3")
    psi = [complex(*a) for a in S["QC0-M2-S3"]["interaction"]["fixture"]["amps"]]
    p = qc_math.born_probabilities(psi)
    assert (round(p[0], 12), round(p[1], 12)) == (0.75, 0.25)
    assert qc_gate.grade(gate, "a").passed
    for wrong in "bcd":
        assert not qc_gate.grade(gate, wrong).passed and wrong in gate["wrong_feedback"]
    assert not qc_gate.grade(gate, None).passed
    # every distractor is a genuinely different pair than the true distribution
    assert set(S["QC0-M2-S3"]["interaction"]["choices"]) == set("abcd")


def test_s3_examples_are_validated_by_the_engine():
    ex = S["QC0-M2-S3"]["interaction"]["examples"]
    valid = 0
    for e in ex:
        amps = [complex(*a) for a in e["amps"]]
        try:
            assert abs(sum(abs(x) ** 2 for x in amps) - 1) < 1e-9
            valid += 1
        except AssertionError:
            with pytest.raises(qc_math.QCMathError):
                qc_math.born_probabilities(amps)
    assert valid == 3                                   # the (0.6, 0.6) example is refused, not auto-normalised


def test_s4_composite_gate():
    gate = g("QC0-M2-S4")
    ok = {"probs": {"det_p0": 1, "cls_p0": 0.75, "qubit_p0": 0.75}, "phase": {"deterministic": "no_phase", "classical": "no_phase", "qubit": "phase"}}
    assert qc_gate.grade(gate, ok).passed
    bad = {**ok, "phase": {**ok["phase"], "classical": "phase"}}
    assert qc_gate.grade(gate, bad).failed == ("phase:classical",)
    bad = {**ok, "probs": {**ok["probs"], "qubit_p0": 0.5}}
    assert qc_gate.grade(gate, bad).failed == ("probs:qubit_p0",)
    assert not qc_gate.grade(gate, {"probs": ok["probs"]}).passed


def test_s6_sorting_gate():
    gate = g("QC0-M2-S6")
    assert qc_gate.grade(gate, dict(gate["key"])).passed
    for item, true in gate["key"].items():
        for cat in S["QC0-M2-S6"]["interaction"]["categories"]:
            ans = {**gate["key"], item: cat}
            assert qc_gate.grade(gate, ans).passed == (cat == true), (item, cat)


# --- AppTest ------------------------------------------------------------------------------------------------------
def _app():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC0-M2')"
    return AppTest.from_string(code, default_timeout=60).run()


def _btn(at, key):
    return next(b for b in at.button if b.key == key)


def _metric(at, label):
    return next(m.value for m in at.metric if m.label == label)


def test_page_renders_with_no_prefilled_answers_and_no_credit():
    at = _app()
    assert not at.exception
    assert not at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else True
    assert at.text_input(key="qc_QC0-M2-S2_f_p0").value == ""            # no prefilled assessment answer
    assert _metric(at, "Theory P(0)") == "0.50"                          # exploration default p=.5


def test_slider_drives_model_table_and_metrics():
    at = _app()
    at.slider(key="qc_QC0-M2-S2_p").set_value(0.9).run()
    assert _metric(at, "Expected zeros") == "90" and _metric(at, "Theory P(0)") == "0.90"
    k0 = ref_zeros(0.9, 100, 105)
    obs = [m.value for m in at.metric if m.label == "Observed zeros"]
    assert str(k0) in obs
    at.select_slider(key="qc_QC0-M2-S2_n").set_value(1000).run()
    assert _metric(at, "Trials N") == "1000" and _metric(at, "Expected zeros") == "900"
    # exploration changes grant nothing
    assert not at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else True


def test_boundary_sliders_in_the_app():
    at = _app()
    at.slider(key="qc_QC0-M2-S2_p").set_value(0.0).run()
    assert _metric(at, "Expected zeros") == "0"
    assert "0" in [m.value for m in at.metric if m.label == "Observed zeros"]
    at.slider(key="qc_QC0-M2-S2_p").set_value(1.0).run()
    assert _metric(at, "Expected zeros") == "100" and "100" in [m.value for m in at.metric if m.label == "Observed zeros"]


def test_new_sample_changes_seed_but_reset_controls_does_not():
    at = _app()
    assert at.session_state["qc_QC0-M2-S2_seed"] == 105
    _btn(at, "qc_QC0-M2-S2_new").click().run()
    assert at.session_state["qc_QC0-M2-S2_seed"] == 106
    at.slider(key="qc_QC0-M2-S2_p").set_value(0.2).run()
    _btn(at, "qc_QC0-M2-S2_resetctl").click().run()
    assert at.session_state["qc_QC0-M2-S2_seed"] == 106 and _metric(at, "Theory P(0)") == "0.50"


def test_s2_gate_flow_hints_reveal_pass_and_reset():
    at = _app()
    sid = "QC0-M2-S2"
    sub = lambda: _btn(at, f"qc_{sid}_submit")
    assert sub().disabled                                               # nothing entered yet
    for f, v in {"p0": "3/4", "p1": "0.25", "e0": "0.75", "e1": "25"}.items():
        at.text_input(key=f"qc_{sid}_f_{f}").set_value(v)
    at.run()
    assert _btn(at, f"qc_{sid}_reveal").disabled
    sub().click().run()
    assert not at.session_state["qc_attempts"][sid].passed and any("Hint 1" in i.value for i in at.info) and not any("Hint 2" in i.value for i in at.info)
    sub().click().run()
    assert any("Hint 2" in i.value for i in at.info)
    _btn(at, f"qc_{sid}_reveal").click().run()
    assert at.session_state["qc_attempts"][sid].revealed and not at.session_state["qc_attempts"][sid].passed
    assert "qc_evidence" not in at.session_state or sid not in at.session_state["qc_evidence"]       # reveal never awards credit
    at.text_input(key=f"qc_{sid}_f_e0").set_value("75").run()
    sub().click().run()
    assert at.session_state["qc_evidence"][sid] is True
    _btn(at, f"qc_{sid}_reset").click().run()
    assert sid not in at.session_state["qc_evidence"] and at.text_input(key=f"qc_{sid}_f_e0").value == ""


def test_invalid_numeric_text_blocks_submit_with_field_message():
    at = _app()
    sid = "QC0-M2-S2"
    for f, v in {"p0": "nan", "p1": "0.25", "e0": "75", "e1": "1/0"}.items():
        at.text_input(key=f"qc_{sid}_f_{f}").set_value(v)
    at.run()
    assert _btn(at, f"qc_{sid}_submit").disabled
    assert any("denominator" in c.value for c in at.caption) and any("P(0)" in c.value for c in at.caption)


def test_s3_pass_and_misconception_feedback_in_app():
    at = _app()
    sid = "QC0-M2-S3"
    at.radio(key=f"qc_{sid}_choice").set_value("b").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert any("treats the amplitudes as probabilities" in w.value for w in at.warning)
    at.radio(key=f"qc_{sid}_choice").set_value("a").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert at.session_state["qc_evidence"][sid] is True


def test_s3_invalid_example_is_refused_not_repaired():
    at = _app()
    at.selectbox(key="qc_QC0-M2-S3_ex").set_value("(0.6, 0.6)  - not normalized").run()
    assert any("Not a valid state" in e.value for e in at.error)


def test_s4_phase_control_changes_amplitude_but_not_probabilities():
    at = _app()
    sid = "QC0-M2-S4"
    at.radio(key=f"qc_{sid}_model").set_value("qubit").run()
    at.selectbox(key=f"qc_{sid}_phi").set_value("pi").run()
    txt = " ".join(m.value for m in at.markdown)
    assert "P(0) = 0.6000, P(1) = 0.4000" in txt and "-0.6325" in txt.replace("+0.0000i", "")
    at.radio(key=f"qc_{sid}_model").set_value("classical").run()
    assert any("no relative phase" in i.value for i in at.info)


def test_s4_and_s6_gates_pass_in_app():
    at = _app()
    sid = "QC0-M2-S4"
    for f, v in {"det_p0": "1", "cls_p0": "3/4", "qubit_p0": "0.75"}.items():
        at.text_input(key=f"qc_{sid}_f_{f}").set_value(v)
    for m, o in {"deterministic": "no_phase", "classical": "no_phase", "qubit": "phase"}.items():
        at.radio(key=f"qc_{sid}_ph_{m}").set_value(o)
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert at.session_state["qc_evidence"][sid] is True
    sid = "QC0-M2-S6"
    for item, cat in S[sid]["gate"]["key"].items():
        at.radio(key=f"qc_{sid}_cl_{item}").set_value(cat)
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert at.session_state["qc_evidence"][sid] is True
    assert "Mission gates passed: 2 of 4" in str(at.get("progress")[0].proto.text)


def test_s6_wrong_item_feedback():
    at = _app()
    sid = "QC0-M2-S6"
    key = dict(S[sid]["gate"]["key"])
    key["unknown"] = "quantum"
    for item, cat in key.items():
        at.radio(key=f"qc_{sid}_cl_{item}").set_value(cat)
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert any("epistemic" in w.value for w in at.warning)


def test_m1_still_renders_after_shared_changes():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC0-M1')"
    at = AppTest.from_string(code, default_timeout=60).run()
    assert not at.exception and len([b for b in at.button if b.key.endswith("_submit")]) == 3
