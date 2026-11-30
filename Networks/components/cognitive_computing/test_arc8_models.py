"""Arc 8 engine tests: the production LMU-style engine against the independent oracle (the d = 1 worked trace, the d = 2 and d = 3 matrices, shifted-Legendre values, the Euler recurrence and
the plain-loop scoring protocol), bounds and validation, the stability indicator and the separately bounded instability diagnostic, step-size convergence, matched-time comparison, the
missing-data and noise policies, baselines and the operation proxy."""

from __future__ import annotations

import itertools
import math

import numpy as np
import pytest

from components.cognitive_computing import cc8_model as M
from components.cognitive_computing import cc8_reference as R
from components.cognitive_computing import cc8_scenarios as S


# --- the worked example, matrices and basis -------------------------------------------------------------------------------------------------------------------
def test_the_worked_one_dimensional_trace():
    st = M.lmu_states([1.0] * 3, 1.0, 0.05, 1)
    assert [s[0] for s in st] == pytest.approx([0.05, 0.0975, 0.142625], abs=1e-15) and S.WORKED["m"] == (0.05, 0.0975, 0.142625) and M.ratio(1.0, 0.05) == 0.05
    assert M.a_matrix(1) == [[-1]] and M.b_vector(1) == [1]


def test_matrix_sign_convention_for_d1_d2_and_d3():
    assert M.a_matrix(2) == [[-1, -1], [3, -3]] and M.b_vector(2) == [1, -3] and M.a_matrix(3) == [[-1, -1, -1], [3, -3, -3], [-5, 5, -5]] and M.b_vector(3) == [1, -3, 5]
    for d in range(1, 7):
        assert M.a_matrix(d) == R.ref_a(d) and M.b_vector(d) == R.ref_b(d)


def test_shifted_legendre_matches_the_exact_oracle_and_the_stated_polynomials():
    for i, r in itertools.product(range(6), (0.0, 0.1, 0.25, 0.3, 0.5, 0.75, 1.0)):
        assert M.legendre(i, r) == pytest.approx(float(R.ref_legendre(i, r)), abs=1e-12)
    assert M.legendre(0, 0.3) == 1 and M.legendre(1, 0.25) == pytest.approx(-0.5) and M.legendre(2, 0.5) == pytest.approx(-0.5) and M.legendre_bank(3, 0.25) == pytest.approx([1, -0.5, -0.125])
    with pytest.raises(ValueError):
        M.legendre(6, 0.5)
    with pytest.raises(ValueError):
        M.legendre(-1, 0.5)


@pytest.mark.parametrize("d,theta,dt", list(itertools.product((1, 2, 3, 4, 6), (0.5, 1.0, 2.0), (0.01, 0.025))))
def test_engine_states_match_the_oracle_on_every_supported_shape(d, theta, dt):
    if dt / theta > 0.05:
        pytest.skip("above the main-path cap")
    u = [S.signal("two_tone", (k + 1) * dt) for k in range(round(S.DURATION / dt))]
    eng, ref = M.lmu_states(u, theta, dt, d), R.ref_states(u, theta, dt, d)
    assert np.allclose(np.array(eng), np.array(ref), atol=1e-12)


def test_the_engine_never_updates_a_component_from_an_already_updated_one():
    new = M.step([0.5, 0.2], 0.05, 0.8, 2)
    assert new == pytest.approx(R.ref_step([0.5, 0.2], 0.05, 0.8, 2)) and new == pytest.approx([0.505, 0.125])


def test_reconstruction_rule_and_window_boundaries():
    m = [0.57, -0.34, 0.1]
    assert M.reconstruct(m, 0.25) == pytest.approx(sum(float(R.ref_legendre(i, 0.25)) * m[i] for i in range(3)))
    assert M.reconstruct(m, 0.0) == pytest.approx(0.57 + 0.34 + 0.1) and M.reconstruct(m, 1.0) == pytest.approx(0.57 - 0.34 + 0.1)             # P_i(0) = (-1)^i and |P_i(1)| = 1 at the ends
    for bad in (-0.01, 1.01, float("nan")):
        with pytest.raises(ValueError):
            M.reconstruct(m, bad)
    assert M.lag_ratios(1.0)[0] == 0 and M.lag_ratios(1.0)[-1] == 1.0 and len(M.lag_ratios(1.0)) == 21


# --- bounds, stability and the diagnostic ---------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("theta,dt,d", [(1.0, 0.06, 2), (1.0, 0.1, 4), (0.0, 0.01, 2), (-1.0, 0.01, 2), (1.0, 0.0, 2), (1.0, float("nan"), 2), (float("inf"), 0.01, 2), (1.0, 0.01, 0), (1.0, 0.01, 7), (1.0, 0.01, 2.5), (1.0, 0.01, "x")])
def test_unsupported_main_path_settings_are_refused_with_a_clear_message(theta, dt, d):
    with pytest.raises(ValueError):
        M.check_main(theta, dt, d)
    assert isinstance(M.validate_setting(theta, dt, d), str)


def test_the_cap_boundary_and_the_step_budget():
    assert M.check_main(1.0, 0.05, 6)["rho"] == 0.05 and M.check_main(0.5, 0.025, 6)["rho"] == pytest.approx(0.05)
    assert M.check_main(1.0, 0.005, 1)["steps"] == 1000
    with pytest.raises(ValueError):
        M.check_main(1.0, 0.001, 1)
    with pytest.raises(ValueError):
        M.lmu_states([0.0] * 1001, 1.0, 0.01, 2)
    with pytest.raises(ValueError):
        M.lmu_states([float("nan")], 1.0, 0.01, 2)
    assert M.validate_setting(1.0, 0.01, 4) is None and M.validate_setting(1.1, 0.01, 4) is not None and M.validate_setting(1.0, 0.03, 4) is not None     # supported values only


def test_stability_indicator_matches_eigenvalues_and_the_oracle_growth_estimate():
    for d in range(1, 7):
        for rho in (0.01, 0.05):
            lam = np.linalg.eigvals(np.array(R.ref_a(d), float))
            assert M.stability_indicator(d, rho) == pytest.approx(float(np.max(np.abs(1 + rho * lam))))
            assert M.stability_indicator(d, rho) == pytest.approx(R.ref_spectral_radius_of_euler(d, rho), abs=0.01)
            assert M.stability_indicator(d, rho) < 1.0                                                          # every main-path setting is stable
    assert M.stability_indicator(2, 0.05) == pytest.approx(math.sqrt(0.9 ** 2 + 0.05 ** 2 * 2)) and M.stability_indicator(6, 0.2) > 1.0


def test_euler_stability_thresholds_per_dimension_are_where_the_design_discussion_puts_them():
    cross = {}
    for d in range(2, 7):
        cross[d] = next(r / 1000 for r in range(1, 1000) if M.stability_indicator(d, r / 1000) > 1.0)
    assert cross[6] == pytest.approx(0.094, abs=0.002) and cross[5] == pytest.approx(0.130, abs=0.002) and cross[4] == pytest.approx(0.194, abs=0.002) and cross[3] == pytest.approx(0.325, abs=0.002)


def test_the_instability_diagnostic_is_bounded_flagged_and_never_committable():
    r = M.diagnostic_run(1.0, 0.2, 6, 80)
    assert r["diagnostic"] is True and r["committable"] is False and r["diverged"] and r["first_exceed"] == 12 and r["halted_at"] == 12 and r["main_path_ok"] is False and not r["stable"]
    assert r["norms"][-1] > S.DIAG_BOUND and all(n <= S.DIAG_BOUND for n in r["norms"][:-1])
    slow = M.diagnostic_run(1.0, 0.1, 6, 200)
    assert not slow["stable"] and slow["indicator"] == pytest.approx(1.026, abs=0.001) and not slow["diverged"]                 # unstable, but slow enough to stay under the bound within 200 steps
    ok = M.diagnostic_run(1.0, 0.04, 6, 100)
    assert ok["stable"] and ok["main_path_ok"] and not ok["diverged"]
    for bad in ((1.0, 0.6, 6, 80), (1.0, 0.2, 7, 80), (1.0, 0.2, 6, 201), (1.0, 0.2, 6, 0), (1.0, 0.0, 6, 80), (1.0, 0.2, 6, float("nan"))):
        with pytest.raises(ValueError):
            M.diagnostic_run(*bad)
    with pytest.raises(ValueError):
        M.check_main(1.0, 0.2, 6)                                                                                  # the same setting is refused on the main path


def test_the_diagnostic_matches_the_oracle_recurrence():
    r = M.diagnostic_run(1.0, 0.2, 6, 80)
    m = [0.0] * 6
    for k in range(r["halted_at"]):
        m = R.ref_step(m, 0.2, 1.0, 6)
        assert r["states"][k] == pytest.approx(m, rel=1e-12)


# --- convergence, matched time and the scoring protocol ---------------------------------------------------------------------------------------------------------
def test_a_finer_step_follows_the_continuous_response_more_closely():
    exact = 1 - math.exp(-0.2)
    errs = {dt: abs(M.lmu_states([1.0] * round(0.2 / dt), 1.0, dt, 1)[-1][0] - exact) for dt in (0.05, 0.025, 0.01)}
    assert errs[0.05] > errs[0.025] > errs[0.01] and errs[0.05] / errs[0.025] == pytest.approx(2.0, rel=0.15)           # first-order convergence: halving dt halves the error
    assert M.lmu_states([1.0] * 4, 1.0, 0.05, 1)[-1][0] != pytest.approx(M.lmu_states([1.0] * 4, 1.0, 0.025, 1)[-1][0], abs=1e-3)       # the same index is NOT the same time


def test_experiment_matches_the_plain_loop_protocol_and_is_scored_on_the_same_cells():
    for sig, th, dt, d in (("two_tone", 1.0, 0.01, 4), ("pulse", 1.5, 0.025, 3), ("mixed", 0.5, 0.01, 2), ("fast_wave", 1.0, 0.05, 6)):
        e = M.experiment(sig, th, dt, d)
        mae, rmse, cells = R.ref_experiment_mae(sig, th, dt, d)
        assert e["mae"] == pytest.approx(mae, abs=1e-9) and e["rmse"] == pytest.approx(rmse, abs=1e-9) and e["cells"] == cells and e["excluded"] == 0
    a, b = M.experiment("two_tone", 1.0, 0.05, 4), M.experiment("two_tone", 1.0, 0.01, 4)
    assert a["times"] == b["times"] and a["lags"] == b["lags"] and a["cells"] == b["cells"]                       # different dt, identical evaluation cells
    assert a["mae"] > b["mae"]


def test_error_falls_with_dimension_on_smooth_signals_but_not_forever_at_a_fixed_step():
    maes = [M.experiment("two_tone", 1.0, 0.01, d)["mae"] for d in range(1, 7)]
    assert maes[:5] == sorted(maes[:5], reverse=True) and maes[5] > maes[4]                                          # the fixed Euler step adds error that grows with d
    assert all(M.experiment("pulse", 1.0, 0.01, d)["mae"] > M.experiment("pulse", 1.0, 0.01, d + 1)["mae"] for d in range(1, 6))
    assert M.experiment("two_tone", 2.0, 0.01, 4)["mae"] > M.experiment("two_tone", 1.0, 0.01, 4)["mae"] > M.experiment("two_tone", 0.5, 0.01, 4)["mae"]


def test_a_constant_input_gives_a_constant_mode_state_and_a_flat_reconstruction():
    m = M.lmu_states([1.0] * 500, 1.0, 0.01, 4)[-1]
    assert m[0] == pytest.approx(1.0, abs=2e-3) and all(abs(x) < 2e-3 for x in m[1:]) and all(M.reconstruct(m, r) == pytest.approx(1.0, abs=5e-3) for r in (0.0, 0.5, 1.0))


def test_experiment_validates_its_inputs_and_grid_alignment():
    for bad in (("nope", 1.0, 0.01, 4), ("two_tone", 1.0, 0.0125 * 1.01, 4), ("two_tone", 1.07, 0.01, 4), ("two_tone", 1.0, 0.01, 7)):
        with pytest.raises(ValueError):
            M.experiment(*bad)
    with pytest.raises(ValueError):
        M.experiment("two_tone", 1.0, 0.01, 4, 0.0, None, "bogus", "truth")
    with pytest.raises(ValueError):
        M.experiment("two_tone", 1.0, 0.01, 4, 0.0, None, "hold", "bogus")
    with pytest.raises(ValueError):
        M.record("two_tone", 0.01, 0.31)


# --- missing data and noise ---------------------------------------------------------------------------------------------------------------------------------
def test_missing_is_not_zero_and_each_policy_does_what_it_says():
    rec = M.record("two_tone", 0.05, 0.0, S.GAP)
    assert sum(rec["missing"]) == 10 and rec["observed"][49] is None and rec["observed"][59] is not None and rec["observed"][48] is not None and rec["missing"][49] and not rec["missing"][59]      # [2.5, 3.0): t = 2.5 .. 2.95
    hold, zero, mask = M.injected(rec, "hold"), M.injected(rec, "zero"), M.injected(rec, "mask")
    assert hold[49] == hold[48] == rec["observed"][48] and zero[49] == 0.0 and mask[49] == 0.0 and rec["observed"][49] is None
    runs = {p: M.experiment("two_tone", 1.0, 0.05, 4, 0.0, S.GAP, p, "truth" if p != "zero" else "record") for p in ("hold", "zero", "mask")}
    assert runs["mask"]["excluded"] == 210 and runs["mask"]["cells"] == runs["hold"]["cells"] - 210 and runs["hold"]["excluded"] == 0
    assert runs["mask"]["states"] == runs["zero"]["states"]                                                          # 'zero' and 'mask' inject the same thing; they differ in what they SCORE
    assert M.experiment("two_tone", 1.0, 0.05, 4, 0.0, S.GAP, "zero", "truth")["mae"] != pytest.approx(runs["zero"]["mae"], abs=1e-3)       # scoring against the zero-filled record changes the number
    assert runs["hold"]["mae"] == pytest.approx(0.2556, abs=2e-4) and runs["mask"]["mae"] == pytest.approx(0.1898, abs=2e-4)


def test_noise_is_seeded_bounded_reproducible_and_judged_against_the_clean_signal():
    a, b = M.record("two_tone", 0.01, 0.2), M.record("two_tone", 0.01, 0.2)
    assert a["observed"] == b["observed"] and a["clean"] == b["clean"] and a["observed"] != a["clean"] and M.record("two_tone", 0.01, 0.0)["observed"] == a["clean"]
    state = np.random.get_state()[1].copy()
    M.record("pulse", 0.01, 0.3)
    assert (np.random.get_state()[1] == state).all()                                                                  # the global generator is untouched
    truth = M.experiment("two_tone", 1.0, 0.01, 4, 0.2, None, "hold", "truth")["mae"]
    rec = M.experiment("two_tone", 1.0, 0.01, 4, 0.2, None, "hold", "record")["mae"]
    assert truth == pytest.approx(0.1073, abs=2e-4) and rec == pytest.approx(0.1712, abs=2e-4) and rec > truth
    assert M.experiment("two_tone", 1.0, 0.01, 4, 0.2, None, "hold", "truth")["states"] != M.experiment("two_tone", 1.0, 0.01, 4)["states"]


# --- baselines, cost and the split ------------------------------------------------------------------------------------------------------------------------------
def test_baselines_and_the_operation_proxy():
    b = M.buffer_baseline("mixed", 1.0, 0.01)
    assert b["mae"] == 0.0 and b["exact"] and b["values_stored"] == 101 and M.buffer_baseline("two_tone", 2.0, 0.05)["values_stored"] == 41
    assert M.leaky_baseline("mixed", 1.0, 0.01)["d"] == 1 and M.leaky_baseline("mixed", 1.0, 0.01)["mae"] > M.experiment("mixed", 1.0, 0.01, 4)["mae"]
    assert M.ops(4, 500) == 10000 and M.ops(1, 1) == 2 and M.ops(6, 1) == R.ref_ops(6, 1) == 42
    with pytest.raises(ValueError):
        M.ops(7, 1)


def test_tuning_and_evaluation_signals_are_disjoint_and_the_signal_set_is_stable():
    assert set(S.TUNING_IDS).isdisjoint(S.EVAL_IDS) and set(S.SIGNAL_IDS) == set(S.TUNING_IDS) | set(S.EVAL_IDS) and len(S.SIGNAL_IDS) == 6
    for sid in S.SIGNAL_IDS:
        assert all(abs(S.signal(sid, k * 0.01)) < 1.6 and S.signal(sid, k * 0.01) == R.ref_signal(sid, k * 0.01) for k in range(1, 501))
    with pytest.raises(ValueError):
        S.signal("nope", 1.0)
    assert S.DATASET_ID == "continuous_signature_v1" and S.GAP_ID == "gap_stress_v1" and S.NOISE_ID == "noise_stress_v1"
    assert all(abs(S.GRID / dt - round(S.GRID / dt)) < 1e-6 for dt in S.DT_CHOICES) and all(abs(th / S.GRID - round(th / S.GRID)) < 1e-9 for th in S.THETA_CHOICES)


def test_every_supported_pair_has_a_valid_main_path_variant_or_is_cleanly_refused():
    accepted = refused = 0
    for th, dt in itertools.product(S.THETA_CHOICES, S.DT_CHOICES):
        msg = M.validate_setting(th, dt, 6)
        if dt / th <= 0.05 + 1e-12:
            assert msg is None, (th, dt, msg)
            accepted += 1
        else:
            assert msg and "cap" in msg, (th, dt, msg)
            refused += 1
    assert accepted >= 20 and refused >= 2
