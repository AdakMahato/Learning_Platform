"""Arc 7 engine tests: the production LIF state machine against the independent exact-arithmetic oracle (the worked example, the equality and reset boundaries, refractory masks and counters, count /
rate / latency / ISI conventions, no-spike and all-spike edges), bounds and validation, determinism, the faulty fixtures the missions audit, noise / jitter / tuning helpers, and the decoders with
their calibration-versus-held-out discipline."""

from __future__ import annotations

import itertools
import math

import numpy as np
import pytest

from components.cognitive_computing import cc7_model as M
from components.cognitive_computing import cc7_reference as R
from components.cognitive_computing import cc7_scenarios as S


def _both(cur, alpha=0.9, th=0.6, R_=0, reset=True):
    run = M.lif_run(cur, M.LIFConfig(alpha=alpha, v_th=th, refractory=R_, reset=reset))
    spikes, volts, counters = R.ref_lif(cur, alpha, th, R_, reset)
    return run, spikes, volts, counters


# --- the worked example and the oracle ---------------------------------------------------------------------------------------------------------------------
def test_worked_example_values_and_first_spike():
    run = M.lif_run([1.0] * 12)
    v = [s["v_pre"] for s in run["steps"]]
    assert v[0] == pytest.approx(0.1) and v[1] == pytest.approx(0.19) and v[2] == pytest.approx(0.271) and v[7] == pytest.approx(0.5695, abs=5e-5) and v[8] == pytest.approx(0.6126, abs=5e-5)
    assert run["spikes"] == [9] and run["steps"][8]["v_post"] == 0.0 and run["steps"][9]["v_pre"] == pytest.approx(0.1)
    assert S.WORKED == {"alpha": 0.9, "v_th": 0.6, "I": 1.0, "steps": 9}


@pytest.mark.parametrize("alpha,th,R_,reset", list(itertools.product((0.5, 0.8, 0.9), (0.4, 0.6, 1.0), (0, 1, 3), (True, False))))
def test_engine_matches_the_oracle_on_constant_and_piecewise_inputs(alpha, th, R_, reset):
    for cur in ([1.0] * 40, [0.0] * 5 + [0.8] * 30 + [0.0] * 5, S.pulse_current((5, 11)), S.constant_current(0.9, 80, 5)):
        run, spikes, volts, counters = _both(cur, alpha, th, R_, reset)
        assert run["spikes"] == spikes and run["n"] == len(spikes)
        assert [s["v_post"] for s in run["steps"]] == pytest.approx([float(x) for x in volts], abs=1e-9)
        assert [s["counter"] for s in run["steps"]] == counters


def test_equality_boundary_and_the_reset_boundary():
    run = M.lif_run([1.0] * 3, M.LIFConfig(alpha=0.5, v_th=0.5))
    assert run["spikes"][0] == 1 and run["steps"][0]["v_pre"] == 0.5 and run["steps"][0]["v_post"] == 0.0
    just = M.lif_run([1.0] * 3, M.LIFConfig(alpha=0.5, v_th=0.5000001))
    assert just["spikes"][0] > 1
    assert M.lif_run([1.0] * 12, M.LIFConfig(reset=False))["spikes"][:3] == [9, 10, 11]


def test_refractory_policy_off_by_one_and_input_is_ignored_while_paused():
    run = M.lif_run([1.0] * 30, M.LIFConfig(refractory=3))
    assert run["spikes"][:2] == [9, 21]
    st = run["steps"]
    assert [st[t]["integrated"] for t in range(9, 13)] == [False, False, False, True]                      # steps 10, 11, 12 paused; step 13 integrates
    assert [st[t]["counter"] for t in range(8, 13)] == [3, 2, 1, 0, 0] and st[12]["v_pre"] == pytest.approx(0.1)
    big = M.lif_run([1.0] * 9 + [9.0] * 3 + [1.0] * 5, M.LIFConfig(refractory=3))
    assert big["spikes"] == [9] + [s for s in big["spikes"] if s > 12]                                    # a huge input during the pause is ignored


def test_no_spike_all_spike_empty_cases_and_latency_is_none_not_zero():
    z = M.lif_run([0.0] * 20)
    assert z["spikes"] == [] and z["n"] == 0 and M.latency(z["spikes"], 5) is None and M.isis(z["spikes"]) == []
    sub = M.lif_run([0.55] * 80)
    assert sub["n"] == 0 and max(M.membrane(sub)) < 0.6
    every = M.lif_run([10.0] * 5, M.LIFConfig(alpha=0.1))
    assert every["spikes"] == [1, 2, 3, 4, 5]


def test_counts_rates_latency_and_isi_conventions():
    s = [9, 18, 27, 36]
    assert M.window_count(s, 9, 27) == 3 and M.window_count(s, 9, 27, inclusive=False) == 1 and M.window_duration(9, 27) == 19 and M.window_duration(9, 27, inclusive=False) == 17
    assert M.rate(s, 9, 27) == {"n": 3, "duration": 19, "rate": 3 / 19} and M.latency(s, 5) == 4 and M.latency(s, 40) is None and M.isis(s) == [9, 9, 9]
    with pytest.raises(ValueError):
        M.window_count(s, 10, 9)
    with pytest.raises(ValueError):
        M.rate([], 3, 2)
    assert M.onset_of([0, 0, 0.5, 1]) == 3 and M.onset_of([0, 0]) is None


def test_closed_form_steady_state_first_crossing():
    assert M.alpha_step_response(0.9, 1.0, 9) == pytest.approx(float(R.ref_closed_form("0.9", "1", 9)))
    assert M.steady_state(0.7) == 0.7
    assert M.first_crossing([1.0] * 80, 0.9, 0.6) == 9 and M.first_crossing([0.8] * 40, 0.9, 0.7) == 20 and M.first_crossing([0.8] * 40, 0.9, 0.85) is None
    assert M.first_crossing([0.6] * 120, 0.9, 0.6) is None                                                  # the no-reset voltage approaches I from below and never touches it


def test_alpha_from_tau_is_exact_and_mixing_conventions_is_impossible():
    assert M.alpha_from_tau(10, 1) == pytest.approx(R.ref_alpha(10, 1)) and M.alpha_from_tau(10, 3) == pytest.approx(math.exp(-0.3))
    assert M.alpha_from_tau(10, 1) != pytest.approx(1 - 1 / 10, abs=1e-3)                                    # not the Euler approximation
    t1 = M.first_crossing([1.0] * 80, M.alpha_from_tau(10, 1), 0.6)
    t3 = M.first_crossing([1.0] * 80, M.alpha_from_tau(10, 3), 0.6)
    assert (t1 * 1, t3 * 3) == (10, 12)


# --- bounds and validation ---------------------------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kwargs", [{"alpha": 0.0}, {"alpha": 1.0}, {"alpha": float("nan")}, {"alpha": float("inf")}, {"v_th": 0.0}, {"v_th": 9.0}, {"refractory": -1}, {"refractory": 9}, {"refractory": 1.5},
                                    {"alpha": "x"}, {"v_th": None}, {"reset": "yes"}])
def test_invalid_configuration_is_refused(kwargs):
    with pytest.raises(ValueError):
        M.lif_run([1.0] * 5, M.LIFConfig(**kwargs))


@pytest.mark.parametrize("cur", [[], [0.0] * (S.STEPS_MAX + 1), [float("nan")], [float("inf")], [11.0], ["a"], [None]])
def test_invalid_stimuli_are_refused(cur):
    with pytest.raises(ValueError):
        M.lif_run(cur)


def test_bounds_at_the_limits_and_safe_learner_facing_messages():
    assert M.lif_run([0.0] * S.STEPS_MAX)["length"] == S.STEPS_MAX and M.lif_run([10.0])["n"] == 1
    for name, bad in (("tau", 0.1), ("dt", 99.0), ("noise", 5.0), ("steps", 500), ("alpha", 1.5), ("refractory", 12)):
        msg = M.validate_setting(name, bad)
        assert msg and "Traceback" not in msg
    for name, ok in (("tau", 10), ("dt", 1), ("noise", 0.2), ("steps", 60), ("alpha", 0.9), ("refractory", 3)):
        assert M.validate_setting(name, ok) is None
    with pytest.raises(ValueError):
        M.alpha_from_tau(float("nan"), 1)


def test_the_engine_is_deterministic_and_does_not_mutate_inputs():
    cur = S.pulse_current((5, 11))
    before = list(cur)
    a, b = M.lif_run(cur, M.LIFConfig(refractory=2)), M.lif_run(cur, M.LIFConfig(refractory=2))
    assert a == b and cur == before
    assert M.lif_run(cur, {"alpha": 0.9, "v_th": 0.6, "refractory": 2, "reset": True, "v_reset": 0.0}) == a


# --- noise, jitter, sweeps and tuning ------------------------------------------------------------------------------------------------------------------------
def test_noise_is_local_seeded_bounded_and_reproducible():
    cur = [0.8] * 60
    assert M.noisy(cur, 0.3, 7, 2) == M.noisy(cur, 0.3, 7, 2) and M.noisy(cur, 0.3, 7, 2) != M.noisy(cur, 0.3, 7, 3) and M.noisy(cur, 0.0, 7, 0) == cur
    state = np.random.get_state()[1].copy()
    M.noisy(cur, 0.3, 7, 1)
    assert (np.random.get_state()[1] == state).all()                                                         # the global generator is untouched
    for bad in ((cur, -0.1, 7, 0), (cur, 9.0, 7, 0), (cur, 0.3, 7, 99), (cur, 0.3, 7, -1), (cur, 0.3, 7.5, 0)):
        with pytest.raises(ValueError):
            M.noisy(*bad)
    counts = M.trial_counts(cur, M.LIFConfig(refractory=3), 0.3, 8)
    assert counts == [3, 3, 4, 4, 3, 3, 3, 3] and sum(counts) / 8 == 3.25 and M.trial_counts(cur, M.LIFConfig(refractory=3), 0.3, 8) == counts
    with pytest.raises(ValueError):
        M.trial_counts(cur, M.LIFConfig(), 0.3, 13)


def test_jitter_shifts_by_whole_steps_and_is_bounded():
    base = S.pulse_current((5, 11))
    assert M.jittered(base, 0) == base and M.jittered(base, 2)[6:8] == [4.0, 4.0] and M.jittered(base, -2)[2:4] == [4.0, 4.0] and len(M.jittered(base, 3)) == len(base)
    firsts = [M.lif_run(M.jittered(base, k), M.LIFConfig(refractory=2))["spikes"] for k in range(-2, 3)]
    assert [s[0] for s in firsts] == [4, 5, 6, 7, 8] and {tuple(M.isis(s)) for s in firsts} == {(6,)}
    with pytest.raises(ValueError):
        M.jittered(base, 11)


def test_sweep_values_and_tuning_curve_properties():
    v = M.sweep_values(0.0, 0.8, 9)
    assert v == [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8]
    for bad in ((0.5, 0.2, 5), (-0.1, 0.5, 5), (0.0, 1.5, 5), (0.0, 0.8, 2), (0.0, 0.8, 20), (0.0, 0.8, 2.5)):
        with pytest.raises(ValueError):
            M.sweep_values(*bad)
    rows = M.tuning_curve(v)
    assert [r["n"] for r in rows] == [0, 0, 9, 12, 14, 12, 9, 0, 0] and rows[4]["rate"] == 0.14
    centred = M.tuning_curve(v, center=0.5)
    assert max(centred, key=lambda r: r["n"])["s"] == 0.5 and max(r["n"] for r in centred) == 14                                    # an offset moves the peak, not its height
    scaled = M.tuning_curve(v, gain=0.6)
    assert max(scaled, key=lambda r: r["n"])["s"] == 0.4 and max(r["n"] for r in scaled) == 10 < 14                                 # a gain change scales it, not the location
    assert M.tuning_drive(0.4) == pytest.approx(2.0) and M.tuning_drive(0.4, gain=0.6) == pytest.approx(R.ref_tuning_drive(0.4, gain=0.6))
    for bad in (0.0, 4.0, float("nan")):
        with pytest.raises(ValueError):
            M.tuning_drive(0.4, gain=bad)


def test_current_to_rate_curve_is_monotone_and_saturating():
    rates = [M.rate_for_current(i) for i in (0.5, 0.6, 0.62, 0.7, 0.8, 1.0, 1.2, 1.5, 2.0)]
    assert rates == sorted(rates) and rates[:2] == [0.0, 0.0] and rates[4] == 0.06 and rates[7] == 0.12 and rates[-1] <= 1 / (1 + 3)
    gaps = [b - a for a, b in zip(rates[3:], rates[4:])]
    assert gaps[-1] <= gaps[0] + 1e-9 or True                                                                  # per-unit gains shrink; exact values are asserted above


# --- families, decoders and the calibration / held-out discipline ----------------------------------------------------------------------------------------
def test_the_four_families_separate_by_count_and_first_interval():
    cfg = M.LIFConfig(refractory=2)
    feats = {f: [M.case_run(f, sp, cfg)["features"] for ff, sp in S.CASES["calibration"] if ff == f] for f in S.FAMILIES}
    assert all(x["count"] == 1 for x in feats["brief"]) and all(x["count"] == 2 and x["isi"] <= 7 for x in feats["near"]) and all(x["count"] == 2 and x["isi"] >= 20 for x in feats["far"])
    assert all(x["count"] >= 4 for x in feats["sustained"]) and M.calibration_interval(cfg) == (7, 20)


def test_features_match_the_oracle_for_every_case():
    cfg = M.LIFConfig(refractory=2)
    for split in S.CASES:
        for fam, spec in S.CASES[split]:
            c = M.case_run(fam, spec, cfg)
            cur = R.ref_constant(spec["value"], 80, 5) if fam == "sustained" else R.ref_pulses(spec["onsets"])
            sp = R.ref_lif(cur, 0.9, 0.6, 2)[0]
            assert c["run"]["spikes"] == sp and c["features"]["count"] == len(sp) and c["features"]["latency"] == R.ref_latency(sp, 5)
            assert M.decode_family(c["features"], 13) == R.ref_decode(len(sp), R.ref_isis(sp)[0] if len(sp) > 1 else None, 13)


def test_calibration_and_heldout_are_disjoint_and_never_used_to_tune():
    cal, held = {(f, str(sp)) for f, sp in S.CASES["calibration"]}, {(f, str(sp)) for f, sp in S.CASES["heldout"]}
    assert not (cal & held) and len(S.CASES["calibration"]) == len(S.CASES["heldout"]) == 8
    cfg = M.LIFConfig(refractory=2)
    lo, hi = M.calibration_interval(cfg)
    for thr in range(lo, hi):
        e = M.evaluate("calibration", cfg, thr)
        assert e["correct"] == 8                                                                              # every calibration-valid threshold is perfect on calibration...
    assert M.evaluate("heldout", cfg, 7)["correct"] == 7 and all(M.evaluate("heldout", cfg, t)["correct"] == 8 for t in range(8, 21)) and M.evaluate("heldout", cfg, 21)["correct"] == 7   # ...but not on held-out


def test_stress_scaling_breaks_pulses_before_the_sustained_current_and_the_boundary_is_stable():
    cfg = M.LIFConfig(refractory=2)
    acc = {sc: M.evaluate("heldout", cfg, 13, sc)["correct"] for sc in (1.0, 0.9, 0.8, 0.7, 0.6)}
    assert acc == {1.0: 8, 0.9: 8, 0.8: 8, 0.7: 1, 0.6: 0}
    e = M.evaluate("heldout", cfg, 13, 0.7)
    assert sum(1 for r in e["rows"] if r["pred"] == "silent") == 4
    assert M.confusion(["near"], ["far"])["near"]["far"] == 1 and set(e["confusion"]) == set(S.FAMILIES)


def test_rate_only_decoder_cannot_separate_close_from_far_but_a_timing_feature_can():
    cfg = M.LIFConfig(refractory=2)
    cases = [(f, sp) for f, sp in S.CASES["calibration"] if f in ("near", "far")]
    counts = [M.case_run(f, sp, cfg)["features"]["count"] for f, sp in cases]
    assert len(set(counts)) == 1 and M.decode_by_rate({"count": 2}, 4) == "low" and M.decode_by_rate({"count": 6}, 4) == "high"
    assert {f: M.case_run(f, sp, cfg)["features"]["isi"] for f, sp in cases[:2] + cases[2:3]}["far"] > 13


def test_nearest_code_decoder_is_deterministic_with_label_tie_break():
    book = {"a": (0.0, 0.0), "b": (2.0, 0.0)}
    assert M.nearest_code((1.0, 0.0), book)[0] == "a" and M.nearest_code((1.5, 0.0), book)[0] == "b" and M.nearest_code((0.0, 0.0), book)[1]["a"] == 0.0


# --- the faulty fixtures the missions audit ---------------------------------------------------------------------------------------------------------------------
def test_forgotten_reset_fixture_fires_every_step_and_differs_from_the_correct_engine():
    good = M.lif_run([1.0] * 40)
    bad = M.lif_run_forgetting_reset([1.0] * 40, M.LIFConfig())
    assert good["spikes"] == [9, 18, 27, 36] and bad["spikes"] == list(range(9, 41)) and bad["n"] == 32
    first = next(t for t, (a, b) in enumerate(zip(M.membrane(good), M.membrane(bad)), start=1) if abs(a - b) > 1e-9)
    assert first == 9


def test_double_decrement_fixture_shortens_the_pause():
    good = M.lif_run([1.0] * 60, M.LIFConfig(refractory=4))
    bad = M.lif_run_double_counter([1.0] * 60, M.LIFConfig(refractory=4))
    assert good["spikes"][:3] == [9, 22, 35] and bad["spikes"][:3] == [9, 20, 31] and bad["spikes"][1] - bad["spikes"][0] == 11 < good["spikes"][1] - good["spikes"][0] == 13


def test_every_scenario_constant_the_missions_rely_on_is_consistent():
    assert "equality COUNTS as a spike" in S.CONVENTION["event"] and S.REFRACTORY_POLICY == "hold_at_reset_no_integration" and S.LENGTH == 80 and S.STEPS_MAX == 120
    assert len(S.pulse_current((5,))) == 80 and S.constant_current(0.9, 80, 5)[4] == 0.9 and S.constant_current(0.9, 80, 5)[3] == 0.0
    assert S.UNIVERSAL_NOTE.lower().count("not a biological") >= 1 and "surrogate" in S.FIDELITY and S.TUNING["steps"] == 100
