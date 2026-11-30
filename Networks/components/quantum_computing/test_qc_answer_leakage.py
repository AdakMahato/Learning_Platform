"""Answer-leakage regression (Batch 1 remediation).

Two kinds of tests:
 1. numerical: every exploration fixture that replaced an assessed instance in a lab is recomputed independently with numpy (not with the course engine) and compared
    with what the learner sees;
 2. structural: in the default (pre-interaction) state of every remediated gate stage, the lab / display text must not contain the gate's own non-trivial answer values.
    The screen (tools/qc_leak_audit.py) is a heuristic: stages whose values are task givens, definitions or intentional instrument readings are listed in ALLOW with the reason.
"""
import importlib.util
import math
import pathlib
import re

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("qc_leak_audit", ROOT / "tools" / "qc_leak_audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)

S2 = 1 / math.sqrt(2)
H = np.array([[S2, S2], [S2, -S2]])


def _app(mid):
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('{mid}')"
    return AppTest.from_string(code, default_timeout=120).run()


def _text(at):
    return " ".join(m.value for m in at.markdown) + " " + " ".join(s.value for s in at.success) + " " + " ".join(e.value for e in at.error)


def _vals(text, label):
    m = re.search(re.escape(label) + r"[^0-9\-+]*([\-+]?[0-9.]+)", text)
    return float(m.group(1))


# ------------------------------------------------------------------ numerical, independent of the course engine
def test_qc1_exploration_fixtures_are_correct():
    at = _app("QC1-M1")
    t = _text(at)
    z = 3 * (-1 + 2j)                                                          # first factor "3", second "-1+2i": the lab, not the assessed (1+i)(2-i)
    assert f"Real part ac - bd = {z.real:g}; imaginary part ad + bc = {z.imag:g}" in t
    at = _app("QC1-M3")
    t = _text(at)
    u, v = np.array([1, 1j]), np.array([1j, 1])
    w = u + v
    assert "u + v = (1+i, 1+i)" in t and np.allclose(w, [1 + 1j, 1 + 1j])
    assert "|2|^2 = 4, |1|^2 = 1; their sum is 5" in t and abs(np.linalg.norm([2, 1]) - math.sqrt(5)) < 1e-12 and "2.23607" in t
    assert "(1+i)(i) = " in t and np.allclose((1 + 1j) * np.array([1j, 1]), [-1 + 1j, 1 + 1j]) and "-1+i" in t       # scale lab: c = 1+i on (i, 1)
    at = _app("QC1-M5")
    t = _text(at)
    u = np.array([1, 2j])
    assert np.vdot(u, u).real == 5 and "<u|u> = 1 + 4 = 5" in t.replace("(real, nonnegative)", "").replace("  ", " ").replace(";", "") or "= 5 (real, nonnegative)" in t
    at = _app("QC1-M6")
    t = _text(at)
    P = np.outer([1, 2], np.conj([1, 2]))
    assert np.trace(P) == 5 and np.allclose(P @ P, 5 * P) and "P^2 = 5 times P" in t


def test_qc1_m7_exploration_states():
    at = _app("QC1-M7")
    t = _text(at)
    psi = np.array([0.6, 0.8j])
    out = np.exp(1j * math.pi / 2) * psi                                        # global phase pi/2 on (3, 4i)/5
    assert np.allclose(abs(out) ** 2, [0.36, 0.64]) and "(0.6, 0.8i)" in t.replace("0.6", "0.6").replace("0.800000i", "0.8i") or "0.3600, 0.6400" in t
    assert "(0.36, 0.64)" in t.replace("0.3600, 0.6400", "0.36, 0.64")


def test_qc2_exploration_fixtures_are_correct():
    at = _app("QC2-M3")
    t = _text(at)
    u, v, al = np.array([1, 2j]), np.array([2, 1]), 2j
    uv = np.vdot(u, v)
    assert abs(uv - (2 - 2j)) < 1e-12 and "<u|v> = 2-2i" in t and "<v|u> = 2+2i" in t
    assert abs(np.vdot(u, al * v) - al * uv) < 1e-12 and abs(np.vdot(al * u, v) - np.conj(al) * uv) < 1e-12
    at = _app("QC2-M5")
    t = _text(at)
    vv = np.array([S2, 1j * S2])
    c = H.conj().T @ vv
    assert np.allclose(c, [(1 + 1j) / 2, (1 - 1j) / 2]) and "U-dagger v_old = (0.5+0.5i, 0.5-0.5i)" in t
    at = _app("QC2-M6")
    t = _text(at)
    w = np.kron([1j, 1], [1, 1j])
    assert np.allclose(w, [1j, -1, 1, 1j]) and "(i, -1, 1, i)" in t and abs(np.linalg.norm(w) ** 2 - 4) < 1e-12
    at = _app("QC2-M8")
    t = _text(at)
    reg = np.kron(np.kron([0, 1], [1, 0]), [S2, S2])                              # |1>|0>|+>
    assert [i for i, x in enumerate(reg) if abs(x) > 1e-12] == [4, 5] and "index 4 = |100>" in t
    reg4 = np.kron(reg, [S2, -S2])
    assert len(reg4) == 16 and abs(np.linalg.norm(reg4) - 1) < 1e-12 and "dimension 16 = 2^4" in t


def test_qc2_m7_trace_fixtures():
    A, B, C = np.array([[0, 2], [0, -1]]), np.array([[2, -1], [2, 1]]), np.array([[1, -1], [-1, 2]])
    assert (np.trace(A @ B), np.trace(B @ A), np.trace(A @ B @ C), np.trace(A @ C @ B)) == (3, 3, 2, 1)
    A2, B2 = np.array([[1, 2, 0], [0, 1, 1]]), np.array([[1, 0], [1, 1], [0, 2]])
    assert np.trace(A2 @ B2) == np.trace(B2 @ A2) == 6
    at = _app("QC2-M7")
    t = _text(at)
    assert "Tr(A'B') = 3, Tr(B'A') = 3" in t and "Tr(A'B'C') = 2 but Tr(A'C'B') = 1" in t and "trace 6" in t


def test_qc3_exploration_fixtures_are_correct():
    at = _app("QC3-M2")
    t = _text(at)
    assert np.allclose(H @ [0, 1], [S2, -S2]) and "(0.707107, -0.707107)" in t
    at = _app("QC3-M3")
    t = _text(at)
    psi = np.array([3 / 5, 4j / 5])
    assert abs(abs(psi[1]) ** 2 - 0.64) < 1e-12 and "0.64" in t
    psi2 = np.array([5 / 13, 12j / 13])
    assert abs(abs(psi2[0]) ** 2 - 25 / 169) < 1e-12 and abs(abs(psi2[1]) ** 2 - 144 / 169) < 1e-12 and "0.147929" in t and "0.852071" in t
    at = _app("QC3-M6")
    t = _text(at)
    th = math.pi / 4
    p0, p1 = math.cos(th / 2) ** 2, math.sin(th / 2) ** 2
    assert f"P(b0) = cos^2(theta/2) = {p0:.6f}, P(b1) = sin^2(theta/2) = {p1:.6f}" in t
    al, be = S2, 1j * S2                                                        # complex-input lab: beta phase 90 degrees, theta = pi/4
    c, s = math.cos(th / 2), math.sin(th / 2)
    P0, P1 = abs(c * al + s * be) ** 2, abs(-s * al + c * be) ** 2
    assert f"= {P0:.6f};  P1 = {P1:.6f}" in t and abs(P0 + P1 - 1) < 1e-12
    th6 = math.pi / 6                                                           # circuit lab: |+> at theta = pi/6, correct RY(-theta) then Z
    right = (1 + math.sin(th6)) / 2
    assert f"({right:.6f}, {1 - right:.6f})" in t
    at = _app("QC3-M7")
    t = _text(at)
    pure = np.array([0.6, 0.8])
    assert abs(abs(np.dot([S2, S2], pure)) ** 2 - 0.98) < 1e-12 and abs(abs(np.dot([S2, -S2], pure)) ** 2 - 0.02) < 1e-12
    assert "(0.3600, 0.6400)" in t or "0.3600, 0.6400" in t


def test_qc3_m4_sample_report_fixture():
    n, p = 100, 0.6                                                             # lab default for M4-S5/S6: not the assessed N = 1000, p = 0.75, seed 105
    assert n * p == 60 and abs(math.sqrt(n * p * (1 - p)) - math.sqrt(24)) < 1e-12
    at = _app("QC3-M4")
    t = _text(at)
    assert "Count SD sqrt(N p (1-p)) = 4.8990" in t
    assert "Seed 7" in t


# ------------------------------------------------------------------ structural: no assessed answer in the default lab / display text
REMEDIATED = {
    "QC0-M2": ["QC0-M2-S4"], "QC0-M3": ["QC0-M3-S2", "QC0-M3-S4", "QC0-M3-S5"], "QC0-M4": ["QC0-M4-S2", "QC0-M4-S3", "QC0-M4-S4", "QC0-M4-S5", "QC0-M4-S6"], "QC0-M5": ["QC0-M5-S3", "QC0-M5-S4"],
    "QC1-M1": ["QC1-M1-S3", "QC1-M1-S6"], "QC1-M2": ["QC1-M2-S2", "QC1-M2-S5"], "QC1-M3": ["QC1-M3-S2", "QC1-M3-S3", "QC1-M3-S4", "QC1-M3-S6"], "QC1-M4": ["QC1-M4-S2", "QC1-M4-S4"],
    "QC1-M5": ["QC1-M5-S3", "QC1-M5-S4"], "QC1-M6": ["QC1-M6-S1", "QC1-M6-S2", "QC1-M6-S3", "QC1-M6-S4", "QC1-M6-S6"], "QC1-M7": ["QC1-M7-S1", "QC1-M7-S2", "QC1-M7-S4", "QC1-M7-S5"],
    "QC2-M1": ["QC2-M1-S3"], "QC2-M2": ["QC2-M2-S2", "QC2-M2-S3", "QC2-M2-S5"], "QC2-M3": ["QC2-M3-S1", "QC2-M3-S2", "QC2-M3-S3"], "QC2-M4": ["QC2-M4-S3"], "QC2-M5": ["QC2-M5-S2", "QC2-M5-S4"],
    "QC2-M6": ["QC2-M6-S3", "QC2-M6-S4", "QC2-M6-S5", "QC2-M6-S6"], "QC2-M7": ["QC2-M7-S1", "QC2-M7-S3", "QC2-M7-S4"], "QC2-M8": ["QC2-M8-S3", "QC2-M8-S4", "QC2-M8-S6"],
    "QC3-M1": ["QC3-M1-S3", "QC3-M1-S6"], "QC3-M2": ["QC3-M2-S3", "QC3-M2-S6"], "QC3-M3": ["QC3-M3-S2", "QC3-M3-S3", "QC3-M3-S4"], "QC3-M4": ["QC3-M4-S1", "QC3-M4-S2", "QC3-M4-S3", "QC3-M4-S5", "QC3-M4-S6"],
    "QC3-M5": ["QC3-M5-S4", "QC3-M5-S6"], "QC3-M6": ["QC3-M6-S1", "QC3-M6-S3", "QC3-M6-S4", "QC3-M6-S6"], "QC3-M7": ["QC3-M7-S1", "QC3-M7-S2", "QC3-M7-S5"], "QC3-M8": ["QC3-M8-S3", "QC3-M8-S4", "QC3-M8-S6", "QC3-M8-S7", "QC3-M8-S8"],
}
# stages the heuristic still flags, with the reason they are not answer leaks (each reviewed by hand; see BATCH1_POST_REMEDIATION_DEFECT_DISPOSITION.md)
ALLOW = {
    "QC0-M6-S4": "recognition check on the stack taught in the same stage (reference content, no instance-specific answer)",
    "QC0-M6-S6": "instrument-use gate by design: the checker applies the stated constraints; the gate assesses the justification (reasons)",
    "QC0-M7-S2": "the synthetic benchmark card is the task data; the answers need a sum (12 + 90) and a minimum",
    "QC0-M7-S5": "checklist options only; the card lists what it reports, the learner must find what is absent",
    "QC0-M8-S6": "task givens (sqrt(0.64)) in the statement; probabilities still require the calculation",
    "QC1-M5-S6": "lab status vocabulary for a different vector pair",
    "QC2-M4-S6": "different vectors (trivial atoms)", "QC2-M6-S2": "basis-state definitions (trivial atoms)", "QC2-M8-S2": "standard kets are definitions taught earlier (|0>, |+>, |1>)",
    "QC3-M1-S3": "different candidate in the lab; trivial atoms", "QC3-M1-S6": "different candidate in the lab; trivial atoms",
    "QC3-M3-S1": "lab shows the X observable; trivial atoms for diag(0, 1)", "QC3-M5-S2": "orthonormality gives 1, 1, 0 for ANY orthonormal pair; the worked basis is different",
    "QC3-M6-S2": "the formula U-dagger = RY(-theta) is the taught rule; the gate applies it to a stated circuit", "QC3-M8-S2": "validation verdict hidden in the lab; trivial atoms",
    "QC0-M2-S4": "the task statement quotes the given p = 0.75; the lab default is p = 0.6",
    "QC0-M3-S5": "the task statement gives alpha and beta; the probabilities still have to be computed; the lab default is a different state",
    "QC0-M4-S4": "all key values are 0 (trivial atoms)", "QC0-M4-S6": "the task statement gives a1 and a2; the lab default is a different pair",
    "QC0-M4-S3": "trivial atoms", "QC0-M5-S4": "trivial atoms and a rule statement (a repeat returns the same outcome)",
    "QC1-M1-S3": "trivial atoms", "QC1-M2-S2": "the identity e^(i theta) = cos theta + i sin theta is the taught definition; the lab angle differs from the assessed pi/3", "QC1-M3-S2": "trivial atoms", "QC1-M3-S3": "trivial atoms", "QC1-M3-S4": "different instance (2, 1) vs (3, 4) and (1, i)",
    "QC1-M3-S6": "lab default (3, 1) differs from the assessed (2, -1)", "QC1-M4-S2": "trivial atoms", "QC1-M4-S3": "teaching example (3, 1) differs from the assessed target (5, 3)",
    "QC1-M5-S4": "rule statement", "QC1-M6-S1": "different shape pair (3 x 2 versus 2 x 3)", "QC1-M6-S2": "trivial atoms", "QC1-M6-S3": "different vector", "QC1-M6-S4": "different vector (1, 2)",
    "QC1-M6-S6": "different vector (1, 2)",
    "QC2-M2-S2": "trivial atoms", "QC2-M2-S3": "trivial atoms", "QC2-M2-S5": "the dimensions (2 and 4) are the definition taught for C^2; the real coordinates differ",
    "QC2-M3-S1": "different vectors", "QC2-M3-S3": "trivial atoms", "QC2-M4-S3": "trivial atoms", "QC2-M5-S2": "different vector", "QC2-M5-S4": "different vector", "QC2-M6-S4": "different position of the superposition",
    "QC2-M6-S5": "different (three-qubit) pairs", "QC2-M6-S6": "preview sentence without the dimension", "QC2-M7-S1": "different matrices", "QC2-M7-S3": "different vector",
    "QC2-M7-S4": "different matrices", "QC2-M8-S3": "different register", "QC2-M8-S4": "different (four-qubit) register",
    "QC3-M2-S3": "different state and matrix", "QC3-M2-S6": "different input state", "QC3-M3-S3": "different probabilities", "QC3-M4-S1": "different basis (X)", "QC3-M4-S2": "different state",
    "QC3-M5-S4": "different state", "QC3-M6-S1": "different angle", "QC3-M6-S3": "different angle",
}


@pytest.mark.parametrize("mid", sorted(REMEDIATED))
def test_default_state_does_not_show_the_assessed_values(mid):
    res = audit.audit_missions([mid])
    for sid in REMEDIATED[mid]:
        v = res[sid]
        src = [e for e in v["found_in_visible_text"] if e["where"] != "teaching"]
        nontriv = v["nontrivial_atoms"]
        found = {x for e in src for x in e["atoms_found"]}
        frac = (len(found) / len(nontriv)) if nontriv else 0
        if sid in ALLOW:
            continue
        assert frac < 0.5, f"{sid}: the default lab/display text already shows {sorted(found)} of the gate's values {nontriv}"
        assert not v["label_hits"], f"{sid}: key option text appears verbatim in the visible text: {v['label_hits']}"
