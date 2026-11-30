"""Arc 8 oracle tests: the independent reference must itself match the hand-worked values of the approved design (d = 1: m1 = 0.05, m2 = 0.0975, m3 = 0.142625; d = 2: A = [[-1, -1], [3, -3]],
B = [1, -3]; P0 = 1, P1 = 2r - 1, P2 = 6r^2 - 6r + 1) before it is trusted to check the production engine. The oracle imports only the standard library."""

from __future__ import annotations

import ast
import math
import pathlib
from fractions import Fraction as Fr

import pytest

from components.cognitive_computing import cc8_reference as R

PKG = pathlib.Path(__file__).resolve().parent


def test_the_one_dimensional_worked_example_is_exact():
    st = R.ref_states([1] * 3, "1", "0.05", 1)
    assert [s[0] for s in st] == [Fr(1, 20), Fr(39, 400), Fr(1141, 8000)] and float(st[2][0]) == 0.142625
    assert R.ref_a(1) == [[-1]] and R.ref_b(1) == [1]


def test_the_two_dimensional_matrix_sign_convention():
    assert R.ref_a(2) == [[-1, -1], [3, -3]] and R.ref_b(2) == [1, -3]
    assert R.ref_a(3) == [[-1, -1, -1], [3, -3, -3], [-5, 5, -5]] and R.ref_b(3) == [1, -3, 5]
    for d in range(1, 7):
        a = R.ref_a(d)
        assert all(a[i][j] == -(2 * i + 1) for i in range(d) for j in range(d) if i < j) and all(abs(a[i][j]) == 2 * i + 1 for i in range(d) for j in range(d))
        assert [R.ref_b(d)[i] for i in range(d)] == [(2 * i + 1) * (-1) ** i for i in range(d)]


def test_shifted_legendre_values_polynomials_and_endpoints():
    for r in (0, 0.25, 0.5, 0.75, 1):
        assert R.ref_legendre(0, r) == 1 and R.ref_legendre(1, r) == 2 * Fr(str(r)) - 1 and R.ref_legendre(2, r) == 6 * Fr(str(r)) ** 2 - 6 * Fr(str(r)) + 1
    assert R.ref_legendre(3, 0.3) == Fr(44, 100)
    for i in range(6):
        assert R.ref_legendre(i, 0) == (-1) ** i * 1 and abs(R.ref_legendre(i, 1)) == 1                           # P_i(0) = (-1)^i * 1, |P_i(1)| = 1


def test_constant_input_settles_in_the_constant_mode_and_reconstructs_the_constant():
    m = R.ref_states([1.0] * 500, 1.0, 0.01, 3)[-1]
    assert m[0] == pytest.approx(1.0, abs=2e-3) and abs(m[1]) < 2e-3 and abs(m[2]) < 2e-3
    for r in (0, 0.3, 1):
        assert R.ref_reconstruct(m, r) == pytest.approx(1.0, abs=5e-3)


def test_one_euler_step_uses_the_previous_state_for_every_component():
    m = [0.5, 0.2]
    new = R.ref_step(m, 0.05, 0.8, 2)
    assert new == pytest.approx([0.5 + 0.05 * (-0.7 + 0.8), 0.2 + 0.05 * (0.9 - 2.4)])
    sequential = list(m)
    sequential[0] = m[0] + 0.05 * (-sequential[0] - sequential[1] + 0.8)
    sequential[1] = m[1] + 0.05 * (3 * sequential[0] - 3 * sequential[1] - 2.4)            # the WRONG order (uses the already-updated component)
    assert sequential[1] != pytest.approx(new[1])


def test_stability_growth_estimate_separates_stable_from_unstable_ratios():
    assert R.ref_spectral_radius_of_euler(1, 0.05) == pytest.approx(0.95, abs=1e-6)
    assert R.ref_spectral_radius_of_euler(6, 0.2) == pytest.approx(1.6802, abs=0.01)                                       # the unsafe fixture amplifies its state
    assert R.ref_spectral_radius_of_euler(6, 0.05) == pytest.approx(0.9006, abs=0.01) and R.ref_spectral_radius_of_euler(2, 0.05) == pytest.approx(math.sqrt(0.81 + 0.005), abs=0.005)


def test_error_metrics_operation_count_and_scoring_protocol():
    assert R.ref_mae([(1, 0), (2, 0)]) == 1.5 and R.ref_rmse([(3, 0), (4, 0)]) == pytest.approx(math.sqrt(12.5)) and R.ref_ops(4, 500) == 10000 and R.ref_ops(1, 1) == 2
    mae, rmse, cells = R.ref_experiment_mae("two_tone", 1.0, 0.01, 4)
    assert cells == 81 * 21 and 0.10 < mae < 0.11 and rmse > mae


def test_signals_are_deterministic_bounded_and_pulses_are_where_the_design_puts_them():
    assert R.ref_signal("pulse", 2.0) - R.ref_signal("pulse", 1.99) > 0.9 and R.ref_signal("pulse", 2.3) < 0.5
    assert R.ref_signal("pulse_train", 0.1) == 1.0 and R.ref_signal("pulse_train", 0.3) == 0.0 and R.ref_signal("mixed", 4.1) == 1.2
    assert all(abs(R.ref_signal(s, k * 0.05)) <= 1.6 for s in ("trend_wave", "pulse", "two_tone", "mixed", "fast_wave", "pulse_train") for k in range(1, 101))


def test_the_oracle_imports_only_the_standard_library():
    tree = ast.parse((PKG / "cc8_reference.py").read_text(encoding="utf-8"))
    mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert mods <= {"__future__", "math", "fractions"}
