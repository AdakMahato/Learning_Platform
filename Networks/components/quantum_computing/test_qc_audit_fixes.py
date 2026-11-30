"""Regression tests for defects found by the independent per-arc content review (2026-11-17)."""
import math

import numpy as np
import pytest

from components.quantum_computing import qc_content, qc_gate, qc_inputs as qi


def _stage(mid, sid):
    return next(s for s in qc_content.load_mission(mid)["stages"] if s["id"] == sid)


def _numeric_parts(gate):
    parts = gate["parts"].values() if gate["kind"] == "composite" else [gate]
    for p in parts:
        if p["kind"] == "numeric":
            yield p


@pytest.mark.parametrize("mid,sid", [("QC3-M6", "QC3-M6-S4"), ("QC3-M6", "QC3-M6-S6"), ("QC3-M8", "QC3-M8-S7")])
def test_gates_with_irrational_keys_accept_the_six_decimals_the_course_prints_and_reject_a_different_quantity(mid, sid):
    gate = {**_stage(mid, sid)["gate"], "id": sid}
    irrational = [(p, f, v) for p in _numeric_parts(gate) for f, v in p["key"].items() if abs(v - round(v, 6)) > 1e-10]
    assert irrational, "the review found irrational keys here"
    for p, f, v in irrational:
        assert qc_gate.numeric_limit(p, v) >= 5e-5
        assert abs(round(v, 6) - v) <= qc_gate.numeric_limit(p, v)                      # the printed 6-decimal value passes
        assert abs(round(v, 4) - v) <= qc_gate.numeric_limit(p, v)                      # and so does a 4-decimal rounding
        assert abs((v + 0.01) - v) > qc_gate.numeric_limit(p, v)                        # a different quantity does not


def test_exact_keys_keep_the_strict_radius():
    assert qc_gate.numeric_limit({"tol": 1e-9}, 0.75) == 1e-9
    assert qc_gate.numeric_limit({"tol": 1e-9}, 750) == 750e-9


def test_parser_accepts_the_notation_the_course_uses_and_gate_accepts_it():
    spec = {"id": "t", "kind": "numeric", "key": {"x": 1 / math.sqrt(2)}, "tol": 1e-9}
    for text in ("1/sqrt(2)", "sqrt(2)/2", "0.7071", "0.707107"):
        assert qc_gate.grade(spec, {"x": qi.parse_real(text).value}).passed, text
    assert not qc_gate.grade(spec, {"x": qi.parse_real("0.707").value}).passed            # 3 decimals is off by 1e-4 > 5e-5


def test_expression_parser_is_a_grammar_not_eval():
    assert qi.parse_real("(4+sqrt(3))/8").value == pytest.approx((4 + math.sqrt(3)) / 8, abs=1e-15)
    assert qi.parse_real("1/3").exact is not None and qi.parse_real("1/sqrt(2)").exact is None
    for bad in ("__import__('os').system('x')", "1;2", "2**8", "lambda: 1", "sqrt(2", "1/0"):
        assert not qi.parse_real(bad).ok


def test_qc1_m4_s3_teaching_no_longer_solves_the_gate_instance():
    st = _stage("QC1-M4", "QC1-M4-S3")
    assert st["gate"]["key"] == {"a": 4, "b": 1}
    assert "(5, 3)" in st["teaching"] and "`a = 4`" not in st["teaching"] and "2a = 8" not in st["teaching"]
    assert np.allclose(np.linalg.solve([[1, 1], [1, -1]], [5, 3]), [4, 1])


def test_qc2_m3_s3_set_b_is_orthogonal_but_not_orthonormal():
    gate = _stage("QC2-M3", "QC2-M3-S3")["gate"]
    v1, v2 = np.array([1, 1j]), np.array([1j, 1])
    assert np.isclose(np.vdot(v1, v2), 0) and np.isclose(np.vdot(v1, v1).real, 2) and np.isclose(np.vdot(v2, v2).real, 2)
    assert gate["parts"]["bo"]["key"] == {"z_re": 0, "z_im": 0} and gate["parts"]["bn"]["key"] == {"n1": 2, "n2": 2}
    assert gate["parts"]["kinds"]["key"] == {"A": "onb", "B": "notn"}


def test_qc3_m8_s2_tests_a_right_size_non_unitary_operator():
    gate = _stage("QC3-M8", "QC3-M8-S2")["gate"]
    assert gate["parts"]["ops"]["key"]["dsc"] == "invalid"
    D = np.diag([1, 2])
    assert not np.allclose(D.conj().T @ D, np.eye(2)) and D.shape == (2, 2)


def test_sd_gates_accept_a_rounded_standard_deviation():
    for mid, sid, part in (("QC0-M7", "QC0-M7-S4", "sd"),):
        gate = {**_stage(mid, sid)["gate"], "id": sid}
        spec = gate["parts"][part]
        assert abs(13.7 - 13.693063937629153) <= qc_gate.numeric_limit(spec, 13.693063937629153)
        assert abs(13.75 - 13.693063937629153) > qc_gate.numeric_limit(spec, 13.693063937629153)
