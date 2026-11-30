"""QC2 independent-oracle tests: Arc 2 numeric gate keys recomputed with numpy; ordering/tensor/trace/basis-change facts; lab smoke tests."""
import pathlib

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_math as qm

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = {m: {s["id"]: s for s in qc_content.load_mission(m)["stages"]} for m in [f"QC2-M{i}" for i in range(1, 9)]}
S2 = 1 / np.sqrt(2)


def key(mid, n, part=None):
    g = M[mid][f"{mid}-S{n}"]["gate"]
    return (g["parts"][part] if part else g)["key"]


def cgrid(d, rows, cols):
    return np.array([[complex(d[f"r{i}c{j}_re"], d[f"r{i}c{j}_im"]) for j in range(cols)] for i in range(rows)])


def rgrid(d, rows, cols):
    return np.array([[d[f"r{i}c{j}"] for j in range(cols)] for i in range(rows)], dtype=float)


def test_arc2_counts():
    assert [len(M[f"QC2-M{i}"]) for i in range(1, 9)] == [6] * 7 + [8]
    assert sum(1 for v in M.values() for s in v.values() if s["cls"] == "G") == 42


def test_m1_m2_keys():
    assert key("QC2-M1", 3, "cx") == {"r": -1 * 2}
    k = key("QC2-M2", 2, "iv"); assert np.allclose(cgrid(k, 2, 1).ravel(), 1j * np.array([1, 0]))
    k = key("QC2-M2", 3, "coef"); assert np.allclose(complex(k["a_re"], k["a_im"]) * np.array([1, 0]) + complex(k["b_re"], k["b_im"]) * np.array([0, 1]), [2, 1j])
    z = np.array([1 + 1j, 2 - 1j]); rc = key("QC2-M2", 5, "rc")
    assert [rc["x1"], rc["x2"], rc["x3"], rc["x4"]] == [z[0].real, z[0].imag, z[1].real, z[1].imag]
    assert key("QC2-M2", 5, "dims") == {"cd": 2, "rd": 2 * 2}


def test_m3_keys_inner_product_axioms():
    u, v, al = np.array([1, 1j]), np.array([1j, -1]), 1 + 1j
    ip = lambda a, b: np.vdot(a, b)
    for part, want in (("uv", ip(u, v)), ("vu", ip(v, u)), ("second", ip(u, al * v)), ("first", ip(al * u, v))):
        k = key("QC2-M3", 1, part); assert complex(k["z_re"], k["z_im"]) == want, part
    assert ip(v, u) == np.conj(ip(u, v)) and ip(al * u, v) == np.conj(al) * ip(u, v) and ip(u, al * v) == al * ip(u, v)
    k = key("QC2-M3", 2); assert k["sq"] == np.vdot([1, 1j], [1, 1j]).real
    k = key("QC2-M3", 3, "bn"); assert k == {"n1": np.vdot([1, 1j], [1, 1j]).real, "n2": np.vdot([1j, 1], [1j, 1]).real}
    G = np.array([[ip(a, b) for b in ([1, 1j], [1j, 1])] for a in ([1, 1j], [1j, 1])])
    assert not np.allclose(G, np.eye(2)) and np.allclose(G, 2 * np.eye(2)) and G[0, 1] == 0      # orthogonal, not orthonormal
    kz = key("QC2-M3", 3, "bo"); assert complex(kz["z_re"], kz["z_im"]) == G[0, 1]


def test_m4_keys_dirac():
    psi = np.array([1, 1j])
    k = key("QC2-M4", 2); assert np.allclose(cgrid(k, 1, 2).ravel(), psi.conj())
    k = key("QC2-M4", 4); assert np.allclose(cgrid(k, 2, 2), np.outer(psi, np.conj([2, 1])))
    A = key("QC2-M4", 6, "A"); Am = cgrid(A, 2, 2); assert np.allclose(Am, np.outer(psi, psi.conj())) and np.allclose(Am @ Am, 2 * Am)
    P = cgrid(key("QC2-M4", 6, "P"), 2, 2); assert np.allclose(P, Am / 2) and np.allclose(P @ P, P) and np.isclose(np.trace(P), 1)


def test_m5_keys_basis_change_vs_evolution():
    H = np.array([[1, 1], [1, -1]]) * S2
    c = rgrid(key("QC2-M5", 2, "c"), 2, 1).ravel(); assert np.allclose(c, H.conj().T @ [1, 0]) and np.allclose(H @ c, [1, 0])
    D = np.diag([1, 2]); DdD = D.conj().T @ D; assert key("QC2-M5", 3, "dd") == {"d1": DdD[0, 0], "d2": DdD[1, 1]}
    Sg = np.diag([1, 1j])
    for U, ok in ((H, True), (Sg, True), (D, False)):
        assert np.allclose(U.conj().T @ U, np.eye(2)) == ok
    # H is its own adjoint, so H-dagger v == H v numerically; for S they differ -> the semantic distinction matters
    assert np.allclose(H.conj().T, H) and not np.allclose(Sg.conj().T, Sg)
    v = np.array([1, 1j]); assert not np.allclose(Sg.conj().T @ v, Sg @ v)
    c6 = rgrid(key("QC2-M5", 6, "c"), 2, 1).ravel(); assert np.allclose(c6, H.conj().T @ [3, 1]) and np.allclose(c6, [2 * np.sqrt(2), np.sqrt(2)])
    assert np.allclose(rgrid(key("QC2-M5", 6, "rec"), 2, 1).ravel(), H @ c6)
    a, b = np.array([1, 1j]), np.array([1, -1]); assert np.isclose(np.vdot(H @ a, H @ b), np.vdot(a, b))


def test_m6_keys_tensor_order():
    assert key("QC2-M6", 1, "d") == {"dim": 2 ** 3}
    assert key("QC2-M6", 2, "idx") == {"i": int(np.argmax(np.kron([0, 1], [1, 0])))}               # |1>(x)|0> -> index 2
    u, v = np.array([1, 2]), np.array([1j, 1])
    assert np.allclose(cgrid(key("QC2-M6", 3, "w"), 4, 1).ravel(), np.kron(u, v))
    nn = key("QC2-M6", 3, "n"); assert (nn["nu"], nn["nv"]) == (5, 2) and np.isclose(nn["nw"], np.linalg.norm(np.kron(u, v)) ** 2) and np.isclose(nn["nw"], nn["nu"] * nn["nv"])
    w = np.kron([1, 0], np.array([1, 1j]) * S2); assert np.allclose(cgrid(key("QC2-M6", 4), 4, 1).ravel(), w)
    assert key("QC2-M6", 5, "idx") == {"a": int(np.argmax(np.kron([1, 0], [0, 1]))), "b": int(np.argmax(np.kron([0, 1], [1, 0])))}
    w = np.kron([1, 1j], [1, 0]); assert np.allclose(cgrid(key("QC2-M6", 6, "w"), 4, 1).ravel(), w) and np.isclose(np.linalg.norm(w) ** 2, key("QC2-M6", 6, "n")["nsq"])
    assert abs(qm.kron_vec([1, 0], [0, 1])[1] - 1) < 1e-15 and qm.basis_label(2, 2) == "10"


def test_m7_keys_trace():
    A, B = np.array([[1, 2], [3, 4]]), np.diag([1, -2, 4]); assert key("QC2-M7", 1) == {"tA": np.trace(A), "tB": np.trace(B)}
    P = cgrid(key("QC2-M7", 3, "P"), 2, 2); psi = np.array([1, 1j]) * S2; assert np.allclose(P, np.outer(psi, psi.conj())) and np.isclose(np.trace(P), 1)
    a, b, c = np.array([[0, 0], [0, 1]]), np.array([[0, 0], [1, 0]]), np.array([[0, 1], [0, 0]])
    a2, b2 = np.array([[1, 0, 0], [0, 1, 0]]), np.array([[1, 0], [0, 2], [0, 0]])
    k = key("QC2-M7", 4, "v")
    assert k == {"tab": np.trace(a @ b), "tba": np.trace(b @ a), "trect": np.trace(a2 @ b2), "tabc": np.trace(a @ b @ c), "tacb": np.trace(a @ c @ b)}
    assert np.trace(a2 @ b2) == np.trace(b2 @ a2) and (a2 @ b2).shape == (2, 2) and (b2 @ a2).shape == (3, 3)
    assert np.trace(a @ b @ c) == np.trace(b @ c @ a) == np.trace(c @ a @ b) and np.trace(a @ b @ c) != np.trace(a @ c @ b)
    U = np.array([[1, 1], [1, -1]]) * S2; Ap = U.conj().T @ A @ U; assert np.isclose(np.trace(Ap), np.trace(A))
    Pm, Am, Bm = 0.5 * np.ones((2, 2)), np.array([[1, 2], [0, 0]]), np.diag([2, -1])
    assert all(np.isclose(np.trace(x), 1) for x in (Pm, Am, Bm))
    assert np.allclose(Pm, Pm.T) and min(np.linalg.eigvalsh(Pm)) >= -1e-12 and not np.allclose(Am, Am.T) and min(np.linalg.eigvalsh(Bm)) < 0


def test_m8_keys_register():
    w = np.kron(np.kron([1, 0], [S2, S2]), [0, 1])
    assert np.allclose(rgrid(key("QC2-M8", 3), 8, 1).ravel(), w) and [i for i, x in enumerate(w) if x] == [1, 3]
    assert np.isclose(np.linalg.norm(w) ** 2, key("QC2-M8", 4)["nsq"]) and int(np.log2(len(w))) == key("QC2-M8", 4)["n"]
    P = np.outer(w, w); e = key("QC2-M8", 5, "ent")
    assert np.allclose([e["p11"], e["p13"], e["p31"], e["p33"], e["p55"]], [P[1, 1], P[1, 3], P[3, 1], P[3, 3], P[5, 5]])
    assert np.isclose(np.trace(P), e["tr"]) and np.allclose(P @ P, P) and P.shape == (8, 8)
    rev = np.kron(np.kron([0, 1], [S2, S2]), [1, 0]); assert [i for i, x in enumerate(rev) if x] == [4, 6]
    f = key("QC2-M8", 6, "fix")["f"]; assert np.isclose(np.linalg.norm(f * np.array([0, 1, 0, 1, 0, 0, 0, 0])), 1)
    r = key("QC2-M8", 7, "reg"); assert r["dim"] == 8 and np.isclose(r["amp"], S2) and (r["i1"], r["i2"]) == (1, 3)


# ---- labs -----------------------------------------------------------------------------------------------------
def _app(mid):
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
    return AppTest.from_string(code, default_timeout=120).run()


def test_labs_render_and_respond():
    at = _app("QC2-M1")
    assert not at.exception
    at.selectbox(key="qc_QC2-M1-S1_lab_c").set_value("Positive reals over R").run()
    assert any("NOT a vector space" in m.value for m in at.markdown)
    at.selectbox(key="qc_QC2-M1-S3_lab_s").set_value(-1).run()
    assert any("OUTSIDE S" in m.value for m in at.markdown)
    at6 = _app("QC2-M6")
    at6.radio(key="qc_QC2-M6-S2_lab_a").set_value("1").run()
    at6.radio(key="qc_QC2-M6-S2_lab_b").set_value("0").run()
    assert any("index 2" in m.value for m in at6.markdown)
    at7 = _app("QC2-M7")
    at7.selectbox(key="qc_QC2-M7-S1_lab_m").set_value("rectangular 2x3").run()
    assert any("Trace undefined" in e.value for e in at7.error)
    at5 = _app("QC2-M5")
    at5.radio(key="qc_QC2-M5-S4_lab_m").set_value("evolve").run()
    assert any("FIXED basis" in m.value for m in at5.markdown)
