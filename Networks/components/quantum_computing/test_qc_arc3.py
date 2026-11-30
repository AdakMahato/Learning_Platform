"""QC3 independent-oracle tests. Oracle map (QC3-O01..O21 of UCS619_ARC3_DESIGN_REVISED.md section 5) -> test below, with the independent route used.
The expected values are analytic or computed with numpy / a separate SplitMix64 reference, never with the production sampler alone."""
import math
import pathlib

import numpy as np
import pytest
from streamlit.testing.v1 import AppTest

from components.quantum_computing import qc_content, qc_math as qm, qc_qiskit_bridge as br

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = {m: {s["id"]: s for s in qc_content.load_mission(m)["stages"]} for m in [f"QC3-M{i}" for i in range(1, 9)]}
S2 = 1 / np.sqrt(2)
H = np.array([[1, 1], [1, -1]]) * S2
PLUS, MINUS = np.array([S2, S2]), np.array([S2, -S2])


def key(mid, n, part=None):
    g = M[mid][f"{mid}-S{n}"]["gate"]
    return (g["parts"][part] if part else g)["key"]


def probs(psi, basis):
    return [abs(np.vdot(b, psi)) ** 2 for b in basis]


def ref_u(seed, n):
    mod, s, out = 2 ** 64, seed, []
    for _ in range(n):
        s = (s + 0x9E3779B97F4A7C15) % mod
        z = (s ^ (s >> 30)) * 0xBF58476D1CE4E5B9 % mod
        z = (z ^ (z >> 27)) * 0x94D049BB133111EB % mod
        out.append(((z ^ (z >> 31)) >> 11) / float(1 << 53))
    return out


def test_arc3_counts():
    assert [len(M[f"QC3-M{i}"]) for i in range(1, 9)] == [6, 6, 6, 6, 6, 6, 6, 8]
    cls = [s["cls"] for v in M.values() for s in v.values()]
    assert (cls.count("G"), cls.count("F"), cls.count("O"), cls.count("H")) == (46, 3, 1, 0)
    assert [i for m in M.values() for i, s in m.items() if s["cls"] == "F"] == ["QC3-M1-S1", "QC3-M5-S5", "QC3-M6-S5"] and [i for m in M.values() for i, s in m.items() if s["cls"] == "O"] == ["QC3-M8-S5"]


# ---- O01 .. O21 --------------------------------------------------------------------------------------------------
def test_o01_normalized_state_and_z_probabilities():
    psi = np.array([np.sqrt(3) / 2, 0.5j]); assert np.isclose(np.vdot(psi, psi).real, 1) and np.allclose(probs(psi, np.eye(2)), [.75, .25])
    assert np.allclose(qm.born_probabilities(psi), [.75, .25])


def test_o02_o03_hadamard():
    assert np.allclose(H.conj().T @ H, np.eye(2)) and np.allclose(H @ [1, 0], PLUS) and np.allclose(H @ [0, 1], MINUS)


def test_o04_o05_o06_x_basis_via_h_then_z():
    assert np.allclose(probs(np.array([1, 0]), [PLUS, MINUS]), [.5, .5]) and np.allclose(probs(PLUS, [PLUS, MINUS]), [1, 0])
    assert np.allclose(np.abs(H @ MINUS) ** 2, [0, 1])
    k = key("QC3-M5", 4, "v"); assert k == {"z0p": .5, "z0m": .5, "p0p": 1, "p0m": 0}


def test_o07_o08_rotated_basis():
    for th, want in ((np.pi / 3, [.75, .25]), (np.pi / 2, [.5, .5])):
        c, s = np.cos(th / 2), np.sin(th / 2)
        assert np.allclose(probs(np.array([1, 0]), [[c, s], [-s, c]]), want)
    assert key("QC3-M6", 3) == {"p0": .75, "p1": .25}


def test_o09_o10_o18_o19_pure_versus_ensemble():
    z, x = [np.array([1, 0]), np.array([0, 1])], [PLUS, MINUS]
    ens = lambda basis: [np.mean([probs(m, basis)[i] for m in z]) for i in range(2)]
    assert np.allclose(probs(PLUS, z), [.5, .5]) and np.allclose(ens(z), [.5, .5])
    assert np.allclose(probs(PLUS, x), [1, 0]) and np.allclose(probs(MINUS, x), [0, 1]) and np.allclose(ens(x), [.5, .5])
    assert key("QC3-M7", 2) == {"pp": 1, "mp": .5, "mm": .5} and key("QC3-M7", 5) == {"zp": .5, "xp": 0, "xm": 1, "mp": .5}


def test_o11_expected_count_and_sd():
    assert 1000 * .75 == 750 and np.isclose(np.sqrt(187.5), 13.693063937629153)
    assert np.isclose(key("QC3-M4", 5, "sd")["sd"], np.sqrt(1000 * .75 * .25))


def test_o12_observable_and_projectors():
    A = np.diag([0, 1]); assert np.allclose(A, A.conj().T)
    w, v = np.linalg.eigh(A); assert list(w) == [0, 1]
    P0, P1 = np.outer([1, 0], [1, 0]), np.outer([0, 1], [0, 1])
    k0, k1 = key("QC3-M3", 1, "P0"), key("QC3-M3", 1, "P1")
    assert np.allclose([[k0["r0c0"], k0["r0c1"]], [k0["r1c0"], k0["r1c1"]]], P0) and np.allclose([[k1["r0c0"], k1["r0c1"]], [k1["r1c0"], k1["r1c1"]]], P1)
    assert np.allclose(A @ P0, 0 * P0) and np.allclose(A @ P1, P1)


def test_o13_probability_axioms():
    p = probs(np.array([np.sqrt(3) / 2, .5j]), np.eye(2))
    assert min(p) >= 0 and np.isclose(sum(p), 1) and np.isclose(1 - p[0], p[1])
    assert key("QC3-M3", 3, "v") == {"sum": 1, "comp": .25, "union": 1}


def test_o14_phase_dependent_x_probabilities():
    psi = np.array([S2, S2 * np.exp(1j * np.pi / 3)])
    assert np.allclose(probs(psi, [PLUS, MINUS]), [.75, .25]) and key("QC3-M5", 6, "v") == {"pp": .75, "pm": .25}


def test_o15_rotated_complex_with_cross_terms():
    psi = np.array([S2, S2 * np.exp(1j * np.pi / 3)]); c, s = np.cos(np.pi / 6), np.sin(np.pi / 6)
    p = probs(psi, [[c, s], [-s, c]])
    assert np.allclose(p, [(4 + np.sqrt(3)) / 8, (4 - np.sqrt(3)) / 8])
    k = key("QC3-M6", 4, "p"); assert np.allclose([k["p0"], k["p1"]], p)
    x = key("QC3-M6", 4, "x"); assert np.isclose(x["x0"], np.sqrt(3) / 8) and np.isclose(x["x1"], -np.sqrt(3) / 8)
    direct = abs(c * psi[0]) ** 2 + abs(s * psi[1]) ** 2 + 2 * (np.conj(c * psi[0]) * s * psi[1]).real
    assert np.isclose(direct, p[0])


def test_o16_o21_splitmix_fixtures_against_independent_reference():
    assert sum(1 for u in ref_u(105, 1000) if u < .75) == 742 == qm.sample_binary(.75, 1000, 105)[0]
    assert sum(1 for u in ref_u(105, 1000) if u < .5) == 473 == qm.sample_binary(.5, 1000, 105)[0]
    assert key("QC3-M8", 4, "ab") == {"k0": 742, "k1": 258} and key("QC3-M8", 4, "c") == {"c0": 473, "c1": 527}


def test_o17_wilson_interval_direct_formula():
    def wilson(k, n, z=1.96):
        p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
        return c - h, c + h
    lo, hi = wilson(742, 1000); assert abs(lo - .713991) < 5e-7 and abs(hi - .768156) < 5e-7
    lo, hi = wilson(473, 1000); assert abs(lo - .442217) < 5e-7 and abs(hi - .503989) < 5e-7
    for k in (0, 1000):
        a, b = wilson(k, 1000); assert -1e-12 <= a <= b <= 1 + 1e-12
    w = key("QC3-M4", 6, "w"); assert abs(w["lo"] - wilson(742, 1000)[0]) < 5e-7 and abs(w["hi"] - wilson(742, 1000)[1]) < 5e-7
    cw = key("QC3-M8", 6, "cw"); assert abs(cw["lo"] - wilson(473, 1000)[0]) < 5e-7 and abs(cw["hi"] - wilson(473, 1000)[1]) < 5e-7
    assert abs(key("QC3-M8", 6, "csd")["sd"] - np.sqrt(1000 * .5 * .5)) < 1e-12


def test_o20_wrong_sign_reverses():
    th = np.pi / 3
    ry = lambda t: np.array([[np.cos(t / 2), -np.sin(t / 2)], [np.sin(t / 2), np.cos(t / 2)]])
    right = np.abs(ry(-th) @ PLUS) ** 2; wrong = np.abs(ry(th) @ PLUS) ** 2
    assert np.allclose(right, [(2 + np.sqrt(3)) / 4, (2 - np.sqrt(3)) / 4]) and np.allclose(wrong, right[::-1])
    k = key("QC3-M6", 6, "p"); assert np.allclose([k["p0"], k["p1"]], right)
    d = key("QC3-M8", 7, "p"); assert np.allclose([d["right0"], d["right1"], d["wrong0"], d["wrong1"]], [*right, *wrong])
    b0 = np.array([np.cos(th / 2), np.sin(th / 2)]); assert np.isclose(abs(np.vdot(b0, PLUS)) ** 2, right[0])     # direct overlap agrees


# ---- other QC3 keys -----------------------------------------------------------------------------------------
def test_m1_m2_keys():
    assert key("QC3-M1", 3, "n") == {"a": 1, "b": 2, "c": 0} and np.isclose(key("QC3-M1", 3, "f")["f"], 1 / np.sqrt(2))
    assert key("QC3-M1", 6, "n")["b"] == 2 and np.isclose(0.25 + 0.75, 1)
    S = np.diag([1, 1j]); out = S @ PLUS
    k = key("QC3-M2", 3, "out"); assert np.allclose([complex(k["r0c0_re"], k["r0c0_im"]), complex(k["r1c0_re"], k["r1c0_im"])], out)
    D = np.diag([1, 2]); assert (D.conj().T @ D)[1, 1] == key("QC3-M2", 2, "dd")["d22"]
    X = np.array([[0, 1], [1, 0]]); assert np.allclose(H @ X @ [1, 0], MINUS) and np.allclose(X @ H @ [1, 0], PLUS)
    k = key("QC3-M2", 6, "v"); assert np.allclose([k["r0c0"], k["r1c0"]], H @ [1, 0])


def test_m3_m4_keys():
    psi = np.array([np.sqrt(3) / 2, .5j]); k = key("QC3-M3", 2, "ov"); assert np.isclose(np.vdot([0, 1], psi), complex(k["z_re"], k["z_im"]))
    k = key("QC3-M3", 6); v = np.array([(1 + 1j) / np.sqrt(6), 2 / np.sqrt(6)]); assert np.allclose([k["p0"], k["p1"]], np.abs(v) ** 2) and np.isclose(np.linalg.norm(v), 1)
    p1 = np.array([0, 1j / 2]); k = key("QC3-M4", 2, "post1"); assert np.allclose(p1 / np.sqrt(.25), [complex(k["r0c0_re"], k["r0c0_im"]), complex(k["r1c0_re"], k["r1c0_im"])])
    p = qm.post_measurement_state([np.sqrt(3) / 2, .5j], [0, 1])[1]; assert abs(abs(p[1]) - 1) < 1e-12


def test_m8_keys():
    assert key("QC3-M8", 3, "b") == {"bp": .75, "bm": .25}
    k = key("QC3-M8", 6, "a"); assert k == {"diff": 742 - 750, "freq": .742}
    k = key("QC3-M8", 6, "c"); assert k == {"diff": 473 - 500, "freq": .473}
    r = key("QC3-M8", 8, "wilson"); assert 0.713991 == r["lo"] and 0.768156 == r["hi"]
    assert key("QC3-M8", 8, "amp") == {"b_re": 0, "b_im": .5} and key("QC3-M8", 8, "freq") == {"f0": .742, "f1": .258}


# ---- Qiskit bridge (no Qiskit needed) -----------------------------------------------------------------------
@pytest.mark.parametrize("fid", ["A", "B", "C"])
def test_bridge_analytic_probabilities_match_fixture_theory(fid):
    assert np.allclose(br.analytic_probabilities(fid), br.FIXTURES[fid]["theory"])


def test_bridge_bit_order_and_label_mapping():
    assert br.qiskit_counts_to_course({"0": 600, "1": 400}, "B") == {"+": 600, "-": 400}
    assert br.qiskit_counts_to_course({"1": 10, "0": 90}, "C") == {"b0": 90, "b1": 10}
    assert br.qiskit_counts_to_course({"01": 7, "10": 3}, "A") == {"0": 3, "1": 7}               # multi-bit key: the LAST character is classical bit 0 ("01" -> bit0 = 1)
    with pytest.raises(ValueError):
        br.qiskit_counts_to_course({"2": 5}, "A")


def _rec(fid="B", counts=None, shots=1000):
    return {"fixture_id": fid, "state_amplitudes": [], "measurement_basis": "X", "basis_change_ops": [], "theory": [.75, .25], "shots": shots, "counts": counts or {"0": 750, "1": 250},
            "backend": "aer_simulator", "simulator_seed": 7, "qiskit_version": "x", "aer_version": "y", "transpiler_seed": 7, "optimization_level": 1, "circuit_depth": 2, "circuit_size": 3,
            "classical_bit_map": br.FIXTURES[fid]["labels"]}


def test_bridge_record_validation_and_comparison():
    c = br.compare_to_theory(_rec())
    assert abs(c["p0_theory"] - .75) < 1e-12 and c["k0"] == 750 and c["theory_inside_interval"] and abs(c["expected"] - 750) < 1e-9
    assert br.validate_record({}) and "missing field: backend" in br.validate_record({"fixture_id": "A"})
    assert any("sum to" in p for p in br.validate_record(_rec(counts={"0": 5, "1": 5})))
    bad = _rec(); bad["classical_bit_map"] = {"0": "-", "1": "+"}
    assert any("classical_bit_map" in p for p in br.validate_record(bad))
    with pytest.raises(ValueError):
        br.parse_record("not json")


def test_main_app_modules_never_import_qiskit():
    import ast, pathlib
    for f in (ROOT / "components" / "quantum_computing").glob("*.py"):
        if f.name.startswith("test_"):
            continue
        tree = ast.parse(f.read_text(encoding="utf-8"))
        names = [n.module if isinstance(n, ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in (n.names if isinstance(n, ast.Import) else [n])]
        assert not [x for x in names if x and x.split(".")[0] in ("qiskit", "qiskit_aer", "qiskit_ibm_runtime")], f.name


def test_qiskit_lab_stage_renders_without_the_sdk_and_validates_a_pasted_record():
    code = f"import sys; sys.path.insert(0, r'{ROOT}')\nfrom components.quantum_computing.qc_stage_ui import render_mission\nrender_mission('QC3-M8')"
    at = AppTest.from_string(code, default_timeout=120).run()
    assert not at.exception and "qiskit" not in __import__("sys").modules
    if not br.qiskit_available():
        assert any("Qiskit lab environment not configured" in i.value for i in at.info)
    import json
    at.text_area(key="qc_QC3-M8-S5_lab_rec").set_value(json.dumps(_rec())).run()
    assert any("analytic P(first label) = 0.750000" in m.value for m in at.markdown)
    at.text_area(key="qc_QC3-M8-S5_lab_rec").set_value("{broken").run()
    assert any("not valid JSON" in e.value for e in at.error)


def test_optional_qiskit_execution_is_blocked_when_sdk_absent():
    if br.qiskit_available():
        pytest.skip("SDK present: the optional execution test belongs in the isolated lab environment")
    pytest.skip("BLOCKED: qiskit / qiskit_aer are not installed in this environment; the optional run_fixture.py execution path was NOT RUN")
