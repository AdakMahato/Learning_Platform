"""QC0-M7 specific tests: independent arithmetic for the synthetic benchmark and binomial values, lab widgets, hygiene."""
import math
import pathlib
import re

from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_gate

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = qc_content.load_mission("QC0-M7")
S = {s["id"]: s for s in M["stages"]}


def test_ids_classes():
    assert [(k, v["cls"]) for k, v in S.items()] == [(f"QC0-M7-S{i}", "G") for i in range(1, 7)]


def test_benchmark_arithmetic():
    k = S["QC0-M7-S2"]["gate"]["parts"]["nums"]["key"]
    assert k == {"q_total": 12 + 90, "best": min(40, 20, 8)}


def test_binomial_values_independent():
    n, p = 1000, 0.75
    assert S["QC0-M7-S4"]["gate"]["parts"]["e"]["key"]["v"] == n * p
    assert abs(S["QC0-M7-S4"]["gate"]["parts"]["sd"]["key"]["v"] - math.sqrt(187.5)) < 1e-12
    # exact variance by direct summation of the binomial pmf
    pmf = [math.comb(n, j) * p ** j * (1 - p) ** (n - j) for j in range(n + 1)] if n <= 1000 else None
    mean = sum(j * q for j, q in enumerate(pmf))
    var = sum((j - mean) ** 2 * q for j, q in enumerate(pmf))
    assert abs(mean - 750) < 1e-6 and abs(var - 187.5) < 1e-6


def test_sd_tolerance_is_one_hundredth_and_expected_count_is_exact():
    g = {**S["QC0-M7-S4"]["gate"], "id": "x"}
    ok = {"e": {"v": 750}, "sd": {"v": 13.693}, "why": "prec"}
    assert qc_gate.grade(g, ok).passed
    assert qc_gate.grade(g, {**ok, "sd": {"v": 13.7}}).passed                          # audit decision 2026-11-17: a learner rounding to 1 decimal is correct (tolerance 1e-2 absolute)
    assert qc_gate.grade(g, {**ok, "sd": {"v": 13.69}}).passed
    assert qc_gate.grade(g, {**ok, "sd": {"v": 13.75}}).failed == ("sd:v",) and qc_gate.grade(g, {**ok, "sd": {"v": 13.5}}).failed == ("sd:v",)
    assert qc_gate.grade(g, {**ok, "e": {"v": 750.5}}).failed == ("e:v",)
    assert qc_gate.grade(g, {**ok, "sd": {"v": 187.5}}).failed == ("sd:v",)          # variance given instead of SD


def test_s5_gate_requires_essentials_and_one_context_item():
    g = {**S["QC0-M7-S5"]["gate"], "id": "x"}
    full = {"core": ["seed", "backend", "version", "shots"], "extra": ["timing"]}
    assert qc_gate.grade(g, full).passed
    assert not qc_gate.grade(g, {**full, "core": ["seed", "backend", "version"]}).passed
    assert not qc_gate.grade(g, {**full, "extra": []}).passed
    assert not qc_gate.grade(g, {**full, "extra": ["algo"]}).passed
    assert not qc_gate.grade(g, {**full, "core": full["core"] + ["chart"]}).passed


def test_s6_rubric_parts():
    g = {**S["QC0-M7-S6"]["gate"], "id": "x"}
    ok = {"a": "theory", "b": "unsup", "caveats": ["baseline", "quality"]}
    assert qc_gate.grade(g, ok).passed
    assert not qc_gate.grade(g, {**ok, "caveats": ["baseline"]}).passed
    assert not qc_gate.grade(g, {**ok, "caveats": ["baseline", "quality", "colour"]}).passed
    assert not qc_gate.grade(g, {**ok, "a": "hw"}).passed


def test_no_real_world_claims_or_supremacy_language():
    t = (ROOT / "courses" / "quantum_computing" / "content" / "qc0_m7.yaml").read_text(encoding="utf-8").lower()
    for bad in ("ibm", "google", "supremacy", "instantly", "always faster"):
        assert bad not in t, bad
    assert not re.search(r"\b20[12]\d\b", t)


def _app():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC0-M7')"
    return AppTest.from_string(code, default_timeout=90).run()


def test_benchmark_lab_updates_with_view_and_baselines():
    at = _app()
    sid = "QC0-M7-S2"
    txt = lambda: " ".join(m.value for m in at.markdown)
    assert "Quantum 12 s versus strongest SHOWN baseline 8 s: quantum is NOT faster" in txt()
    at.checkbox(key=f"qc_{sid}_lab_b_spec").set_value(False)
    at.run()
    at.checkbox(key=f"qc_{sid}_lab_b_gpu").set_value(False)
    at.run()
    assert "strongest SHOWN baseline 40 s: quantum is faster" in txt()              # the misleading comparison the stage warns about
    at.radio(key=f"qc_{sid}_lab_view").set_value("end").run()
    assert "Quantum 102 s versus strongest SHOWN baseline 40 s: quantum is NOT faster" in txt()


def test_shots_lab_numbers_and_axis_preview():
    at = _app()
    vals = lambda: {m.label: m.value for m in at.metric}
    assert vals()["Expected successes N p"] == "750" and vals()["Count SD sqrt(N p (1-p))"] == "13.69"
    at.select_slider(key="qc_QC0-M7-S4_lab_n").set_value(10000).run()
    assert vals()["Expected successes N p"] == "7500" and vals()["SD of the estimate of p"] == "0.00433"
    at.selectbox(key="qc_QC0-M7-S3_lab_y").set_value("Energy (J)").run()
    assert any("energy claim" in m.value for m in at.markdown)
