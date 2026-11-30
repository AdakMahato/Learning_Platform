"""QC0-M3 tests: amplitude model, phasor figure, probability budget + explicit repair, link-feedback ordering, complex entry, AppTest flows."""
import cmath
import math
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_amplitudes as qa
from components.quantum_computing import qc_content, qc_figures, qc_gate, qc_inputs, qc_math
from components.quantum_computing.qc_test_support import place_order

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = qc_content.load_mission("QC0-M3")
S = {s["id"]: s for s in M["stages"]}
SID = lambda n: f"QC0-M3-S{n}"


# ---------------------------------------------------------------- content contract
def test_stage_ids_classes_and_gate_kinds_match_the_contract():
    assert list(S) == [SID(i) for i in range(1, 7)]
    assert [S[SID(i)]["cls"] for i in range(1, 7)] == ["F", "G", "G", "G", "G", "G"]
    assert all(S[SID(i)]["gate"]["kind"] in ("composite", "order") for i in range(2, 7))


# ---------------------------------------------------------------- the 0 + 0.8i fixture and complex entry
def test_beta_is_zero_real_and_point_eight_imaginary():
    c = qc_inputs.parse_complex_pair("0", "0.8", "beta")
    assert c.ok and c.value == complex(0.0, 0.8)
    s = qa.summarise(c.value)
    assert s.real == 0.0 and s.imag == 0.8 and s.modulus == 0.8
    assert math.isclose(s.modulus_sq, 0.64, abs_tol=1e-15)
    assert math.isclose(s.phase, math.pi / 2) and math.isclose(s.phase_deg, 90.0)
    assert qa.format_complex(c.value) == "0.8i"
    # independent routes to |beta|^2: (0.8i)(-0.8i) and 0.8**2
    assert math.isclose(((0.8j) * (-0.8j)).real, s.modulus_sq) and math.isclose(0.8 ** 2, s.modulus_sq)


@pytest.mark.parametrize("re_t,im_t,want", [("0", "0", 0j), ("0", "-0.8", -0.8j), ("3/5", "4/5", 0.6 + 0.8j), ("sqrt(3)/2", "1/2", complex(math.sqrt(3) / 2, 0.5)), ("0.6", "0", 0.6 + 0j), ("-0.5", "0", -0.5 + 0j)])
def test_complex_entry_values_are_exact_and_not_normalised(re_t, im_t, want):
    c = qc_inputs.parse_complex_pair(re_t, im_t)
    assert c.ok and c.value == want


@pytest.mark.parametrize("re_t,im_t", [("", "0.8"), ("0", ""), ("nan", "0"), ("0", "inf"), ("1/0", "0"), ("0.8i", "0"), ("abc", "1")])
def test_invalid_complex_entry_is_refused_with_messages(re_t, im_t):
    c = qc_inputs.parse_complex_pair(re_t, im_t, "beta")
    assert not c.ok and c.value is None and c.errors and all("beta" in e for e in c.errors)


@pytest.mark.parametrize("z,text", [(0.6 + 0j, "0.6"), (0.8j, "0.8i"), (-0.8j, "-0.8i"), (1j, "i"), (0.6 + 0.8j, "0.6+0.8i"), (0.6 - 0.8j, "0.6-0.8i"), (0j, "0"), (-0.5 + 0j, "-0.5")])
def test_format_complex(z, text):
    assert qa.format_complex(z) == text


def test_summary_rejects_nonfinite_and_zero_has_no_phase():
    with pytest.raises(ValueError):
        qa.summarise(complex(float("nan"), 0))
    with pytest.raises(ValueError):
        qa.summarise(complex(0, float("inf")))
    s = qa.summarise(0j)
    assert s.is_zero and s.modulus == 0 and s.phase is None and s.phase_deg is None and s.modulus_sq == 0


@pytest.mark.parametrize("deg", [0, 90, 180, 270])
def test_unit_phasor_endpoints_are_exact_and_unit_length(deg):
    z = qa.unit_phasor(deg)
    assert {0: 1 + 0j, 90: 1j, 180: -1 + 0j, 270: -1j}[deg] == z
    assert qa.summarise(z).modulus == 1.0
    assert abs(z - cmath.exp(1j * math.radians(deg))) < 1e-12        # independent route


def test_from_polar_axis_values_have_no_float_noise():
    z = qa.from_polar(0.6, math.pi / 2)
    assert z.real == 0.0 and math.isclose(z.imag, 0.6)
    assert qa.from_polar(0.5, math.pi).imag == 0.0
    with pytest.raises(ValueError):
        qa.from_polar(-0.1, 0)


# ---------------------------------------------------------------- phasor figure
def test_phasor_figure_uses_the_same_model_and_equal_axes():
    fig = qc_figures.phasor_fig({"beta": 0.8j})
    arrow = next(t for t in fig.data if t.name and t.name.startswith("beta"))
    assert list(arrow.x) == [0, 0.0] and list(arrow.y) == [0, 0.8]
    assert fig.layout.yaxis.scaleanchor == "x" and fig.layout.yaxis.scaleratio == 1
    assert fig.layout.xaxis.title.text == "Real part (Re)" and fig.layout.yaxis.title.text == "Imaginary part (Im)"
    assert tuple(fig.layout.xaxis.range) == tuple(fig.layout.yaxis.range)


def test_phasor_figure_updates_with_input_and_handles_zero_and_long_arrows():
    a = qc_figures.phasor_fig({"z": 0.6 + 0j})
    b = qc_figures.phasor_fig({"z": 0.6j})
    assert list(next(t for t in a.data if t.name.startswith("z")).y)[1] == 0 and list(next(t for t in b.data if t.name.startswith("z")).y)[1] == 0.6
    zero = qc_figures.phasor_fig({"z": 0j})
    assert any("zero amplitude" in (t.name or "") for t in zero.data)                  # no division by zero, no arrow direction
    big = qc_figures.phasor_fig({"z": 3 + 4j})
    assert big.layout.xaxis.range[1] >= 5                                              # the arrow is never clipped


def test_budget_figure_reports_status_in_text_not_only_colour():
    for amps, word in (((0.6, 0.6), "UNDER"), ((0.6, 0.8), "NORMALIZED"), ((0.9, 0.9), "OVER")):
        b = qa.budget(amps)
        assert word in qc_figures.budget_fig(b, ["a", "b"]).layout.title.text


# ---------------------------------------------------------------- probability budget and repair
def test_budget_under_normalized_pair_matches_the_contract():
    b = qa.budget((0.6, 0.6))
    assert math.isclose(b.total, 0.72) and b.status == "under" and math.isclose(b.delta, -0.28)
    assert math.isclose(math.sqrt(b.total), 0.848528137423857)


def test_budget_normalized_over_and_tolerance():
    assert qa.budget((0.6, 0.8)).status == "normalized"
    assert qa.budget((1 / math.sqrt(2), 1 / math.sqrt(2))).status == "normalized"
    o = qa.budget((0.9, 0.9))
    assert o.status == "over" and math.isclose(o.delta, 0.62)
    assert qa.budget((0.6, 0.8 + 1e-6)).status == "over"                               # outside 1e-9, not silently accepted


def test_budget_uses_squared_modulus_of_complex_amplitudes():
    b = qa.budget((0.6, 0.8j))
    assert b.status == "normalized" and math.isclose(b.contributions[1], 0.64)
    with pytest.raises(ValueError):
        qa.budget([])
    with pytest.raises(ValueError):
        qa.budget((0.6, float("nan")))


def test_repair_is_one_common_factor_and_revalidates():
    r = qa.repair((0.6, 0.6))
    assert math.isclose(r.factor, 1.178511301977579) and math.isclose(r.factor, 1 / math.sqrt(0.72))
    assert all(math.isclose(a.real, 1 / math.sqrt(2)) for a in r.after)
    assert r.before == (0.6 + 0j, 0.6 + 0j)                                            # original retained
    assert r.after_budget.status == "normalized" and r.before_budget.status == "under"
    assert "single factor" in r.operation
    # independent: qc_math.normalise gives the same direction
    assert all(abs(x - y) < 1e-12 for x, y in zip(r.after, qc_math.normalise([0.6, 0.6])))


def test_repair_preserves_ratio_and_phase_and_handles_over_budget():
    r = qa.repair((0.9, 0.9j))
    assert math.isclose(abs(r.after[0]) / abs(r.after[1]), 1.0) and abs(cmath.phase(r.after[1]) - math.pi / 2) < 1e-12
    assert r.after_budget.status == "normalized" and r.before_budget.status == "over"
    r2 = qa.repair((0.6, 0.8))
    assert math.isclose(r2.factor, 1.0)                                                # already normalized: factor 1


@pytest.mark.parametrize("bad", [(0, 0), (0j, 0j), (float("nan"), 0.5), (float("inf"), 0.1)])
def test_repair_refuses_zero_and_nonfinite_vectors(bad):
    with pytest.raises(ValueError):
        qa.repair(bad)


# ---------------------------------------------------------------- concept-map gate: link feedback
def og():
    return {**S[SID(6)]["gate"], "id": "x"}


def test_s6_correct_order_passes():
    r = qc_gate.grade(og(), ["amplitude", "magnitude", "square", "probability", "check"])
    assert r.passed and len(r.confirmed) == 4


def test_s6_wrong_links_are_named_without_revealing_the_answer():
    r = qc_gate.grade(og(), ["amplitude", "square", "magnitude", "probability", "check"])
    assert not r.passed and set(r.failed) == {"amplitude>square", "square>magnitude", "magnitude>probability"}
    assert "check" not in " ".join(r.failed) and "supported" in r.message and "magnitude, square" not in r.message
    r = qc_gate.grade(og(), ["probability", "check", "amplitude", "square", "magnitude"])
    assert not r.passed and r.confirmed == ("probability>check",) and set(r.failed) == {"check>amplitude", "amplitude>square", "square>magnitude"}


def test_s6_duplicate_or_missing_cards_do_not_pass():
    assert not qc_gate.grade(og(), ["amplitude", "amplitude", "square", "probability", "check"]).passed
    assert not qc_gate.grade(og(), ["amplitude", "magnitude"]).passed


# ---------------------------------------------------------------- gate keys against independent arithmetic
def test_gate_fixtures_match_independent_arithmetic():
    n = S[SID(2)]["gate"]["parts"]["nums"]["key"]
    assert math.isclose(n["prob"], 0.6 ** 2) and math.isclose(n["comp"], 1 - 0.6 ** 2) and math.isclose(n["comp"], 0.8 ** 2)
    b = S[SID(3)]["gate"]["parts"]["nums"]["key"]
    assert math.isclose(b["norm_sq"], 0.72) and math.isclose(b["norm"], math.sqrt(0.72), rel_tol=1e-14)
    assert math.isclose(b["factor"], 1 / math.sqrt(0.72), rel_tol=1e-14) and math.isclose(b["repaired"], 0.6 / math.sqrt(0.72), rel_tol=1e-14)
    a = S[SID(5)]["gate"]["parts"]
    assert a["amps"]["key"] == {"a_re": 0.6, "a_im": 0.0, "b_re": 0.0, "b_im": 0.8} and a["probs"]["key"] == {"p0": 0.36, "p1": 0.64, "norm_sq": 1.0}


def test_s4_probabilities_from_the_engine():
    for sign in (1, -1):
        p = qc_math.born_probabilities([1 / math.sqrt(2), sign / math.sqrt(2)])
        assert all(abs(x - 0.5) < 1e-12 for x in p)


# ---------------------------------------------------------------- AppTest
def _app():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC0-M3')"
    return AppTest.from_string(code, default_timeout=90).run()


def _btn(at, key):
    return next(b for b in at.button if b.key == key)


def _fill(at, sid, fields):
    for k, v in fields.items():
        at.text_input(key=f"qc_{sid}_{k}").set_value(v)


def _ev(at):
    return at.session_state["qc_evidence"] if "qc_evidence" in at.session_state else {}


def test_page_renders_all_stages_without_exception_and_without_credit():
    at = _app()
    assert not at.exception
    assert [b.key for b in at.button if b.key.endswith("_submit")] == [f"qc_{SID(i)}_submit" for i in range(2, 7)]
    assert not _ev(at)
    assert len(at.get("plotly_chart")) >= 5


def test_s1_rotation_updates_text_and_exposes_no_credit():
    at = _app()
    at.radio(key=f"qc_{SID(1)}_deg").set_value(90).run()
    txt = " ".join(m.value for m in at.markdown)
    assert "Re = 0,  Im = 1,  |z| = 1" in txt and "(90 deg)" in txt
    at.radio(key=f"qc_{SID(1)}_q").set_value("a").run()
    assert not _ev(at)


def test_s2_slider_and_phase_change_the_model_and_phase_leaves_probability_unchanged():
    at = _app()
    sid = SID(2)
    at.slider(key=f"qc_{sid}_r").set_value(0.5).run()
    m = {x.label: x.value for x in at.metric}
    assert m["Magnitude |alpha|"] == "0.5" and m["Probability |alpha|^2"] == "0.25"
    at.selectbox(key=f"qc_{sid}_phi").set_value("pi").run()
    m2 = {x.label: x.value for x in at.metric}
    assert m2["Probability |alpha|^2"] == "0.25"
    at.checkbox(key=f"qc_{sid}_two").set_value(True).run()
    assert {x.label: x.value for x in at.metric}["Other outcome 1 - |alpha|^2"] == "0.75"
    _btn(at, f"qc_{sid}_resetctl").click().run()
    assert {x.label: x.value for x in at.metric}["Magnitude |alpha|"] == "0.5" and not _ev(at)


def test_s2_full_gate_cycle_hints_reveal_pass_reset():
    at = _app()
    sid = SID(2)
    _fill(at, sid, {"f_mag": "0.6", "f_prob": "0.6", "f_comp": "0.64"})
    at.radio(key=f"qc_{sid}_ph").set_value("pi/2").run()
    assert _btn(at, f"qc_{sid}_reveal").disabled
    _btn(at, f"qc_{sid}_submit").click().run()
    assert any("Hint 1" in i.value for i in at.info) and not any("Hint 2" in i.value for i in at.info)
    _btn(at, f"qc_{sid}_submit").click().run()
    assert any("Hint 2" in i.value for i in at.info)
    _btn(at, f"qc_{sid}_reveal").click().run()
    assert sid not in _ev(at) and at.session_state["qc_attempts"][sid].revealed
    at.text_input(key=f"qc_{sid}_f_prob").set_value("0.36").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True
    _btn(at, f"qc_{sid}_reset").click().run()
    assert sid not in _ev(at)


def test_s3_meter_never_autocorrects_and_repair_is_explicit():
    at = _app()
    sid = SID(3)
    key = f"qc_{sid}"
    txt = lambda: " ".join(m.value for m in at.markdown)
    assert "UNDER budget" in txt() and "deficit = 0.28" in txt()
    assert at.text_input(key=f"{key}_a").value == "0.6" and at.text_input(key=f"{key}_b").value == "0.6"
    # changing inputs, loading and a wrong submission must not repair
    at.text_input(key=f"{key}_a").set_value("0.9")
    at.text_input(key=f"{key}_b").set_value("0.9")
    at.run()
    assert "OVER budget" in txt() and "excess = 0.62" in txt() and f"{key}_repaired" not in at.session_state
    _fill(at, sid, {"f_norm_sq": "0.1", "f_norm": "0.1", "f_factor": "0.1", "f_repaired": "0.1"})
    for sn in ("operation", "why", "check"):
        at.radio(key=f"{key}_ex_{sn}").set_value("bad" if sn == "operation" else "ok")
    at.run()
    _btn(at, f"{key}_submit").click().run()
    assert at.text_input(key=f"{key}_a").value == "0.9" and f"{key}_repaired" not in at.session_state
    assert any("squared magnitudes do" in w.value for w in at.warning)
    # explicit repair
    _btn(at, f"{key}_apply").click().run()
    snap = at.session_state[f"{key}_repaired"]
    assert snap["orig"] == (0.9 + 0j, 0.9 + 0j) and abs(snap["rep"].after_budget.total - 1) < 1e-12
    assert at.text_input(key=f"{key}_a").value == "0.9"                                  # the learner's input is untouched
    assert len(at.table) >= 1
    # editing after repair marks the repair stale
    at.text_input(key=f"{key}_a").set_value("0.3").run()
    assert any("inputs changed" in w.value for w in at.warning)
    _btn(at, f"{key}_resetin").click().run()
    assert f"{key}_repaired" not in at.session_state and at.text_input(key=f"{key}_a").value == "0.6"


def test_s3_zero_vector_and_invalid_inputs():
    at = _app()
    key = f"qc_{SID(3)}"
    at.text_input(key=f"{key}_a").set_value("0")
    at.text_input(key=f"{key}_b").set_value("0")
    at.run()
    _btn(at, f"{key}_apply").click().run()
    assert any("zero vector" in e.value for e in at.error) and f"{key}_repaired" not in at.session_state
    at.text_input(key=f"{key}_a").set_value("-0.5")
    at.text_input(key=f"{key}_b").set_value("0.5")
    at.run()
    assert any("nonnegative" in e.value for e in at.error)
    at.text_input(key=f"{key}_a").set_value("nan").run()
    assert any("finite" in c.value or "use a decimal" in c.value for c in at.caption)


def test_s3_gate_pass_and_reset():
    at = _app()
    sid = SID(3)
    _fill(at, sid, {"f_norm_sq": "0.72", "f_norm": "0.848528137423857", "f_factor": "1.178511301977579", "f_repaired": "sqrt(2)/2"})
    for sn in ("operation", "why", "check"):
        at.radio(key=f"qc_{sid}_ex_{sn}").set_value("ok")
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True
    _btn(at, f"qc_{sid}_reset").click().run()
    assert sid not in _ev(at)


def test_s4_toggle_keeps_probabilities_and_gate_passes():
    at = _app()
    sid = SID(4)
    at.radio(key=f"qc_{sid}_ph").set_value("pi").run()
    assert "P(0) = 0.3600, P(1) = 0.6400" in " ".join(m.value for m in at.markdown) and "-0.8000" in " ".join(m.value for m in at.markdown)       # exploration pair 0.6|0> -/+ 0.8|1>, not the assessed |+>/|->
    _fill(at, sid, {"f_plus_p0": "1/2", "f_minus_p0": "0.5"})
    at.radio(key=f"qc_{sid}_stm").set_value("b").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert sid not in _ev(at) and any("ignores relative phase" in w.value for w in at.warning)
    at.radio(key=f"qc_{sid}_stm").set_value("a").run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True


def test_s5_exact_beta_fixture_end_to_end():
    at = _app()
    sid = SID(5)
    # no credit for exploring
    at.selectbox(key=f"qc_{sid}_am").set_value(0.8).run()
    assert not _ev(at)
    _fill(at, sid, {"alpha_re": "0.6", "alpha_im": "0", "beta_re": "0", "beta_im": "0.8", "f_p0": "0.36", "f_p1": "0.64", "f_norm_sq": "1"})
    at.run()
    caps = " ".join(c.value for c in at.caption)
    assert "beta = 0.8i" in caps and "Re = 0" in caps and "Im = 0.8" in caps and "|beta| = 0.8" in caps and "|beta|^2 = 0.64" in caps and "1.5708 rad (90 deg)" in caps
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True
    _btn(at, f"qc_{sid}_reset").click().run()
    assert sid not in _ev(at) and at.text_input(key=f"qc_{sid}_beta_im").value == ""


def test_s5_field_errors_and_wrong_sign_of_imaginary_part():
    at = _app()
    sid = SID(5)
    _fill(at, sid, {"alpha_re": "0.6", "alpha_im": "", "beta_re": "x", "beta_im": "0.8", "f_p0": "0.36", "f_p1": "0.64", "f_norm_sq": "1"})
    at.run()
    assert _btn(at, f"qc_{sid}_submit").disabled and any("alpha (imaginary part)" in c.value for c in at.caption) and any("beta (real part)" in c.value for c in at.caption)
    _fill(at, sid, {"alpha_im": "0", "beta_re": "0", "beta_im": "-0.8"})
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert sid not in _ev(at) and "amps:b_im" in str(at.session_state["qc_attempts"][sid].last.failed)
    assert any("Hint 1" in i.value for i in at.info)


def test_s5_negative_probability_misconception_is_answered_with_feedback():
    at = _app()
    sid = SID(5)
    _fill(at, sid, {"alpha_re": "0.6", "alpha_im": "0", "beta_re": "0", "beta_im": "0.8", "f_p0": "0.36", "f_p1": "-0.64", "f_norm_sq": "1"})
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert any("negative" in c.value for c in at.caption) and sid not in _ev(at)


def test_s6_link_feedback_hints_reveal_pass_reset():
    at = _app()
    sid = SID(6)
    place_order(at, f"qc_{sid}_order", ["amplitude", "square", "magnitude", "probability", "check"])
    _btn(at, f"qc_{sid}_submit").click().run()
    assert "NOT SUPPORTED" in " ".join(m.value for m in at.markdown) and any("Hint 1" in i.value for i in at.info)
    assert sid not in _ev(at)
    _btn(at, f"qc_{sid}_submit").click().run()
    assert any("Hint 2" in i.value for i in at.info)
    _btn(at, f"qc_{sid}_reveal").click().run()
    assert at.session_state["qc_attempts"][sid].revealed and sid not in _ev(at)
    at.radio(key=f"qc_{sid}_order_sel").set_value("square").run()
    _btn(at, f"qc_{sid}_order_down").click().run()                      # the learner repairs the order with the Move down control
    assert at.session_state[f"qc_{sid}_order"] == ["amplitude", "magnitude", "square", "probability", "check"]
    _btn(at, f"qc_{sid}_submit").click().run()
    assert _ev(at)[sid] is True
    _btn(at, f"qc_{sid}_reset").click().run()
    assert sid not in _ev(at)


def test_mission_progress_counts_only_passed_gates():
    at = _app()
    sid = SID(3)
    _fill(at, sid, {"f_norm_sq": "0.72", "f_norm": "0.848528137423857", "f_factor": "1.178511301977579", "f_repaired": "sqrt(2)/2"})
    for sn in ("operation", "why", "check"):
        at.radio(key=f"qc_{sid}_ex_{sn}").set_value("ok")
    at.run()
    _btn(at, f"qc_{sid}_submit").click().run()
    assert "Mission gates passed: 1 of 5" in str(at.get("progress")[0].proto.text)


def test_m1_and_m2_still_render_and_grade():
    for mid, n in (("QC0-M1", 3), ("QC0-M2", 4)):
        code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
        at = AppTest.from_string(code, default_timeout=60).run()
        assert not at.exception and len([b for b in at.button if b.key.endswith("_submit")]) == n
