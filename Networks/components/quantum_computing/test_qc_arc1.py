"""QC1 independent-oracle tests: every numeric gate key in Arc 1 is recomputed with numpy (not with the production helpers),
plus qc_cplx behaviour tests (conjugate-first, shapes, normalization refusal, projector signs) and lab smoke tests."""
import math
import pathlib

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_cplx as cx

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = {m: {s["id"]: s for s in qc_content.load_mission(m)["stages"]} for m in [f"QC1-M{i}" for i in range(1, 9)]}


def key(mid, n, part=None):
    g = M[mid][f"{mid}-S{n}"]["gate"]
    return (g["parts"][part] if part else g)["key"]


def cvec(d, name="r0c0"):
    return complex(d[f"{name}_re"], d[f"{name}_im"])


def grid(d, rows, cols, name=""):
    return np.array([[complex(d[f"r{i}c{j}_re"], d[f"r{i}c{j}_im"]) for j in range(cols)] for i in range(rows)])


def test_arc1_has_50_stages_and_39_gates_in_8_missions():
    assert sum(len(v) for v in M.values()) == 50
    assert sum(1 for v in M.values() for s in v.values() if s["cls"] == "G") == 39
    assert [len(M[f"QC1-M{i}"]) for i in range(1, 9)] == [6, 6, 6, 6, 6, 6, 6, 8]


# ---- M1/M2 ---------------------------------------------------------------------------------------------------
def test_m1_m2_keys():
    k = key("QC1-M1", 2); assert complex(k["z_re"], k["z_im"]) == (2 + 3j) + (-1 + 4j)
    k = key("QC1-M1", 3); assert complex(k["z_re"], k["z_im"]) == (1 + 1j) * (2 - 1j)
    z = 3 + 4j
    c = key("QC1-M1", 4, "conj"); assert complex(c["c_re"], c["c_im"]) == np.conj(z)
    v = key("QC1-M1", 4, "vals"); assert v == {"zzs": (z * np.conj(z)).real, "modsq": abs(z) ** 2, "mod": abs(z)}
    v = key("QC1-M1", 6, "vals"); assert v == {"mod": abs(z), "modsq": abs(z) ** 2}
    x = key("QC1-M2", 2, "comp"); assert x["x"] == 0.5 and abs(x["y"] - np.sin(np.pi / 3)) < 1e-15 and x["r"] == abs(np.exp(1j * np.pi / 3))
    k = key("QC1-M2", 3, "z"); assert abs(complex(k["z_re"], k["z_im"]) - np.exp(1j * 3 * np.pi / 4)) < 1e-15
    k = key("QC1-M2", 6, "conv"); assert k["rad"] == np.deg2rad(180) and k["deg"] == np.rad2deg(np.pi / 2)
    k = key("QC1-M2", 6, "e"); assert abs(complex(k["z_re"], k["z_im"]) - np.exp(1j * np.pi)) < 1e-15


# ---- M3/M4 ---------------------------------------------------------------------------------------------------
def test_m3_m4_keys():
    k = key("QC1-M3", 2, "sum"); assert [k["r0c0"], k["r1c0"]] == list(np.array([1, 2]) + np.array([3, -1]))
    k = key("QC1-M3", 3); got = grid(k, 2, 1).ravel(); assert np.allclose(got, (2 - 1j) * np.array([1, 1j]))
    k = key("QC1-M3", 4); assert k["n1"] == np.linalg.norm([3, 4]) and abs(k["n2"] - np.linalg.norm([1, 1j])) < 1e-15
    k = key("QC1-M3", 6, "v"); assert [k["r0c0"], k["r1c0"]] == list(2 * np.array([1, 0]) - np.array([0, 1]))
    d = key("QC1-M4", 2, "det"); assert d == {"dA": np.linalg.det(np.array([[1, 0], [0, 1]])), "dB": np.linalg.det(np.array([[1, 2], [0, 0]]))}
    k = key("QC1-M4", 3); sol = np.linalg.solve(np.array([[1, 1], [1, -1]]), [5, 3]); assert np.allclose([k["a"], k["b"]], sol)
    d = key("QC1-M4", 4, "det"); assert np.isclose(d["dA"], np.linalg.det(np.array([[1, 1], [1, -1]]))) and np.isclose(d["dB"], np.linalg.det(np.array([[1, 2], [2, 4]])))
    k = key("QC1-M4", 6, "coef"); assert np.allclose([k["a"], k["b"]], np.linalg.solve(np.array([[1, 1], [1, -1]]), [4, 2]))
    assert not np.allclose(1 * np.array([1, 1]) + 3 * np.array([1, -1]), [4, 2])                       # the displayed wrong answer really is wrong


# ---- M5/M6 ---------------------------------------------------------------------------------------------------
def test_m5_m6_keys():
    u, v = np.array([1, 1j]), np.array([1j, 1])
    k = key("QC1-M5", 2, "cu"); assert np.allclose(grid(k, 2, 1).ravel(), np.conj(u))
    k = key("QC1-M5", 2, "ip"); assert complex(k["z_re"], k["z_im"]) == np.vdot(u, v)                  # np.vdot conjugates its first argument
    k = key("QC1-M5", 3); assert k["sq"] == np.vdot(u, u).real and abs(k["n"] - np.linalg.norm(u)) < 1e-15
    k = key("QC1-M5", 4, "ip"); assert np.vdot(np.array([1, 1j]), np.array([1, -1j])) == complex(k["z_re"], k["z_im"])
    u, v = np.array([1, 1j]), np.array([1j, -1])
    assert complex(**{"real": key("QC1-M5", 6, "uv")["z_re"], "imag": key("QC1-M5", 6, "uv")["z_im"]}) == np.vdot(u, v)
    assert complex(**{"real": key("QC1-M5", 6, "vu")["z_re"], "imag": key("QC1-M5", 6, "vu")["z_im"]}) == np.vdot(v, u) == np.conj(np.vdot(u, v))
    n = key("QC1-M5", 6, "nsq"); assert n == {"nu": np.vdot(u, u).real, "nv": np.vdot(v, v).real}
    # M6
    assert key("QC1-M6", 1, "shape") == {"rows": np.outer(np.ones(2), np.ones(3)).shape[0], "cols": 3}
    k = key("QC1-M6", 2); assert np.allclose(grid(k, 2, 2), np.outer(np.array([1, 1j]), np.conj(np.array([2, 1]))))
    plus = np.array([1, 1]) / np.sqrt(2)
    k = key("QC1-M6", 3, "P"); assert np.allclose([[k["r0c0"], k["r0c1"]], [k["r1c0"], k["r1c1"]]], np.outer(plus, plus))
    k = key("QC1-M6", 6); assert np.allclose(grid(k, 2, 2), np.outer(np.array([1, 1j]), np.conj(np.array([1, 1j]))))
    A = np.outer(np.array([1, 1j]), np.conj(np.array([1, 1j])))
    assert np.allclose(A, [[1, -1j], [1j, 1]]) and np.allclose(A, A.conj().T) and np.allclose(A @ A, 2 * A) and not np.allclose(A @ A, A) and np.trace(A) == 2
    P = A / 2
    assert np.allclose(P @ P, P) and np.trace(P) == 1
    nm = key("QC1-M6", 4, "nums"); assert nm == {"trA": np.trace(A).real, "k": 2}


def test_projector_signs_follow_the_exact_ket_and_bra():
    for ket, off in ((np.array([1, 1j]) / np.sqrt(2), -0.5j), (np.array([1, -1j]) / np.sqrt(2), 0.5j)):
        P = cx.outer(ket, ket)
        assert abs(P[0][1] - off) < 1e-12 and abs(P[1][0] - np.conj(off)) < 1e-12 and cx.is_hermitian(P) and cx.is_idempotent(P)


# ---- M7/M8 ---------------------------------------------------------------------------------------------------
def test_m7_m8_keys():
    ket = np.array([1 + 1j, 2j])
    k = key("QC1-M7", 1); assert np.allclose(grid(k, 1, 2).ravel(), ket.conj())
    k = key("QC1-M7", 2, "n"); assert abs(k["norm"] - np.linalg.norm([1, 1j])) < 1e-15
    k = key("QC1-M7", 2, "out"); assert np.allclose(grid(k, 2, 1).ravel(), np.array([1, 1j]) / np.sqrt(2))
    psi = np.array([1, 1j]) / np.sqrt(2)
    k = key("QC1-M7", 4, "out"); assert np.allclose(grid(k, 2, 1).ravel(), 1j * psi)
    inv = key("QC1-M7", 4, "inv"); assert np.isclose(np.linalg.norm(1j * psi), inv["n"]) and np.isclose(abs((1j * psi)[0]) ** 2, inv["p0"])
    k = key("QC1-M7", 5, "out"); assert np.allclose([k["r0c0"], k["r1c0"]], np.array([1, -1]) / np.sqrt(2))
    v = np.array([1 + 1j, 1 - 1j])
    led = key("QC1-M7", 6, "led")
    assert np.isclose(abs(v[0]) ** 2, led["m1"]) and np.isclose(abs(v[1]) ** 2, led["m2"]) and np.isclose(np.linalg.norm(v) ** 2, led["nsq"]) and np.isclose(np.linalg.norm(v), led["n"]) and np.isclose(1 / np.linalg.norm(v), led["f"])
    k = key("QC1-M7", 6, "out"); assert np.allclose(grid(k, 2, 1).ravel(), v / np.linalg.norm(v))
    # M8
    k = key("QC1-M8", 3); assert complex(k["z_re"], k["z_im"]) == (1 + 1j) * (1 - 1j)
    n = key("QC1-M8", 4); assert np.isclose(n["n"], np.linalg.norm(v)) and np.isclose(n["f"], 1 / np.linalg.norm(v))
    psi = v / np.linalg.norm(v)
    Pm = np.outer(psi, psi.conj())
    k = key("QC1-M8", 5, "P"); assert np.allclose(grid(k, 2, 2), Pm) and np.allclose(Pm, [[0.5, 0.5j], [-0.5j, 0.5]])
    assert np.allclose(Pm, Pm.conj().T) and np.allclose(Pm @ Pm, Pm) and np.isclose(np.trace(Pm), 1) and np.linalg.matrix_rank(Pm) == 1 and abs(np.linalg.det(Pm)) < 1e-12
    k = key("QC1-M8", 7, "bra"); assert np.allclose(grid(k, 1, 2).ravel(), psi.conj())
    k = key("QC1-M8", 7, "P"); assert np.allclose(grid(k, 2, 2), Pm)
    assert key("QC1-M8", 7, "norm") == {"n": 2}


# ---- qc_cplx behaviour -----------------------------------------------------------------------------------------
def test_inner_is_conjugate_first_and_conjugate_symmetric():
    u, v = [1, 1j], [1j, -1]
    assert abs(cx.inner_terms(u, v)["value"] - np.vdot(u, v)) < 1e-15
    assert abs(cx.inner_terms(v, u)["value"] - np.conj(cx.inner_terms(u, v)["value"])) < 1e-15
    assert cx.inner_terms([1, 1j], [1, 1j])["value"] == 2                                   # real, nonnegative
    with pytest.raises(ValueError):
        cx.inner_terms([1, 2], [1, 2, 3])


def test_dimension_and_shape_refusals():
    with pytest.raises(ValueError):
        cx.add([1, 2], [1, 2, 3])
    with pytest.raises(ValueError):
        cx.matmul([[1], [2]], [[1], [2], [3]])                                                # (2x1)(3x1)
    assert len(cx.outer([1, 1j], [1, 2, 3])) == 2 and len(cx.outer([1, 1j], [1, 2, 3])[0]) == 3
    with pytest.raises(ValueError):
        cx.trace(cx.outer([1, 1j], [1, 2, 3]))                                                 # trace needs a square matrix
    with pytest.raises(ValueError):
        cx.add([1, complex(float("nan"), 0)], [1, 2])


def test_normalize_refuses_zero_and_near_zero_and_repairs_over_normalized():
    with pytest.raises(ValueError, match="zero vector"):
        cx.normalize([0, 0])
    with pytest.raises(ValueError, match="safety threshold"):
        cx.normalize([1e-12, 0])
    r = cx.normalize([1, 1j])
    assert abs(r["norm"] - math.sqrt(2)) < 1e-15 and abs(cx.norm(r["vector"]) - 1) < 1e-15
    assert [cx.classify_for_normalization(x) for x in ([0, 0], [1e-12, 0], [1, 1j], [1, 0])] == ["zero", "near_zero", "repairable", "normalized"]


def test_basis_solve_refuses_dependent_pair():
    a, b = cx.solve_basis_2d((1, 1), (1, -1), (3, 1))
    assert abs(a - 2) < 1e-12 and abs(b - 1) < 1e-12
    with pytest.raises(ValueError, match="dependent"):
        cx.solve_basis_2d((1, 2), (2, 4), (1, 1))
    a, b = cx.solve_basis_2d((1, 1j), (1j, 1), (1 + 1j, 1 + 1j))
    assert np.allclose(a * np.array([1, 1j]) + b * np.array([1j, 1]), [1 + 1j, 1 + 1j])


def test_global_vs_relative_phase_invariants():
    psi = np.array([1, 1]) / np.sqrt(2)
    g = cx.phase_all(psi, 1.0)
    r = cx.phase_one(psi, 1, math.pi)
    assert np.allclose(np.abs(g), np.abs(psi)) and np.allclose(np.abs(r), np.abs(psi))
    assert abs(g[1] / g[0] - 1) < 1e-12                                                       # relative phase unchanged
    assert abs(r[1] / r[0] + 1) < 1e-12                                                       # relative phase now pi


# ---- lab smoke -------------------------------------------------------------------------------------------------
def _app(mid):
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
    return AppTest.from_string(code, default_timeout=120).run()


def test_dimension_mismatch_is_refused_in_the_lab():
    at = _app("QC1-M3")
    at.selectbox(key="qc_QC1-M3-S2_lab_v").set_value("(1, 2, 3)").run()
    assert any("Refused" in e.value and "dimension" in e.value for e in at.error)


def test_normalize_requires_explicit_button_press():
    at = _app("QC1-M7")
    assert "qc_QC1-M7-S2_lab_done" not in at.session_state
    next(b for b in at.button if b.key == "qc_QC1-M7-S2_lab_apply").click().run()
    v = at.session_state["qc_QC1-M7-S2_lab_done"]["vector"]       # exploration vector (1+i, 1-i), norm 2; the assessed vector is (1, i)
    assert v[0] == pytest.approx((1 + 1j) / 2) and v[1] == pytest.approx((1 - 1j) / 2)


def test_zero_vector_lab_message_and_conj_toggle():
    at = _app("QC1-M7")
    assert any("ZERO vector" in m.value for m in at.markdown)
    at.selectbox(key="qc_QC1-M7-S3_lab_v").set_value("(1e-12, 0)").run()
    assert any("safety threshold" in m.value for m in at.markdown)
    at2 = _app("QC1-M1")
    at2.toggle(key="qc_QC1-M1-S4_lab_conj").set_value(False).run()
    assert not at2.exception
