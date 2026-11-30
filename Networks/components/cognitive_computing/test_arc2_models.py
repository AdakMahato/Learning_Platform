"""Arc 2 pure-engine tests: the Hopfield and Boltzmann engines against the hand-derived literals of the independent oracle
(cc2_reference, which imports only `math`), plus validation, determinism and boundedness."""

from __future__ import annotations

import itertools
import math

import pytest

from components.cognitive_computing import cc2_boltzmann_model as bm
from components.cognitive_computing import cc2_hopfield_model as hm
from components.cognitive_computing import cc2_reference as ref
from components.cognitive_computing import cc2_scenarios as S

W4 = hm.hebbian_weights([S.XI4])
CLOSE = dict(abs=1e-9)


# --- Hopfield: matrix, fields, updates --------------------------------------------------------------------------------------------------------------------------

def test_canonical_matrix_equals_the_hand_derived_matrix():
    assert W4 == tuple(tuple(float(x) for x in r) for r in ref.W4)
    assert all(W4[i][j] == W4[j][i] for i in range(4) for j in range(4)) and all(W4[i][i] == 0 for i in range(4))


def test_unnormalised_hebbian_and_raw_outer_product():
    assert hm.outer_product(S.XI4)[0] == (1, 1, -1, -1) and hm.outer_product(S.XI4)[1][1] == 1       # raw diagonal is 1 before the zero-diagonal rule
    assert hm.hebbian_weights([S.XI4], normalize=False)[0][1] == 1.0


def test_canonical_local_fields_and_first_update():
    for i, h in enumerate(ref.LOCAL_FIELDS_CUE, start=1):
        assert hm.local_field(W4, S.CUE4, i) == pytest.approx(h)
    r = hm.update_unit(W4, S.CUE4, 2)
    assert r["field"] == pytest.approx(0.75) and r["old"] == -1 and r["new"] == 1 and r["changed"] and r["state_after"] == S.XI4
    assert [t["product"] for t in r["terms"]] == [0.25, 0.25, 0.25]


def test_canonical_trace_matches_the_hand_trace_and_uses_the_latest_state():
    run = hm.run_trace(W4, S.CUE4, S.SCHEDULE4)
    for rec, (unit, h, new, after) in zip(run["steps"], ref.HAND_ASYNC_TRACE):
        assert (rec["unit"], rec["new"], rec["state_after"]) == (unit, new, after) and rec["field"] == pytest.approx(h)
    assert run["final"] == S.XI4 and run["flips"] == 1
    # the second step's field must come from the state AFTER step 1 (stale-state bug: all fields from the initial cue would differ)
    stale = hm.local_field(W4, S.CUE4, 1)
    assert run["steps"][1]["state_before"] == S.XI4 and run["steps"][1]["field"] == hm.local_field(W4, S.XI4, 1) and stale != run["steps"][1]["field"]


def test_each_step_uses_the_previous_steps_result_on_a_trace_that_changes_several_units():
    run = hm.run_trace(W4, (-1, -1, -1, -1), (1, 2, 3, 4))
    for a, b in zip(run["steps"], run["steps"][1:]):
        assert b["state_before"] == a["state_after"]
    expect = ref.ref_async(ref.W4, (-1, -1, -1, -1), (1, 2, 3, 4))
    assert [(r["unit"], r["field"], r["new"], r["state_after"]) for r in run["steps"]] == [(u, pytest.approx(h), n, s) for u, h, n, s in expect]


def test_zero_field_retains_the_current_state_and_is_flagged():
    r = hm.run_trace(S.TIE_W, S.TIE_STATE, [S.TIE_UNIT])["steps"][0]
    assert r["field"] == 0 and r["tie"] and not r["changed"] and r["new"] == r["old"] == -1
    assert hm.decide(0.0, 1) == 1 and hm.decide(0.0, -1) == -1 and hm.decide(0.3, -1) == 1 and hm.decide(-0.3, 1) == -1


def test_hamming_distance():
    assert hm.hamming(S.XI4, S.CUE4) == 1 and hm.hamming(S.XI4, S.XI4) == 0 and hm.hamming(S.XI4, tuple(-v for v in S.XI4)) == 4
    with pytest.raises(hm.PatternError):
        hm.hamming((1, -1), (1, -1, 1))


# --- Hopfield: energy ----------------------------------------------------------------------------------------------------------------------------------------------

def test_canonical_energies_and_the_energy_drop():
    assert hm.energy(W4, S.XI4) == pytest.approx(-1.5) and hm.energy(W4, S.CUE4) == pytest.approx(0.0)
    r = hm.update_unit(W4, S.CUE4, 2)
    assert (r["energy_before"], r["energy_after"]) == (pytest.approx(0.0), pytest.approx(-1.5))
    assert hm.run_trace(W4, S.CUE4, S.SCHEDULE4)["energies"] == pytest.approx(list(ref.ENERGY_CHAIN))


def test_pairwise_and_full_sum_forms_agree_for_every_state():
    for s in hm.enumerate_states(4):
        assert hm.energy(W4, s) == pytest.approx(hm.energy_full_sum(W4, s)) == pytest.approx(ref.ref_four_energy(s))
        terms = hm.energy_terms(W4, s)
        assert len(terms) == 6 and hm.energy(W4, s) == pytest.approx(-sum(t["term"] for t in terms))


def test_asynchronous_updates_never_raise_the_energy_exhaustively():
    """Every state x every unit, for several symmetric zero-diagonal networks (including multi-pattern ones)."""
    nets = [W4, hm.hebbian_weights(S.TWO_PATTERN4), hm.hebbian_weights([(1, 1, 1, 1), (1, -1, 1, -1), (1, 1, -1, -1)]), S.TIE_W]
    for W in nets:
        n = len(W)
        for s in hm.enumerate_states(n):
            for u in range(1, n + 1):
                r = hm.update_unit(W, s, u)
                assert r["energy_after"] <= r["energy_before"] + 1e-12
                if r["changed"]:
                    assert r["energy_after"] < r["energy_before"] - 1e-12                 # a flip strictly lowers the energy
                else:
                    assert r["energy_after"] == pytest.approx(r["energy_before"])


def test_synchronous_counterexample_cycles_at_constant_energy():
    run = hm.run_sync(S.SYNC_W, S.SYNC_STATE, 4)
    assert run["states"] == [tuple(s) for s in (ref.TWO_UNIT_SYNC + ((1, -1),))] and all(e == ref.TWO_UNIT_ENERGY for e in run["energies"])
    asyn = hm.run_trace(S.SYNC_W, S.SYNC_STATE, (1, 2))
    assert asyn["energies"][-1] < asyn["energies"][0]                                # one-at-a-time updates do lower it


# --- Hopfield: failure cases ----------------------------------------------------------------------------------------------------------------------------------------

def test_inverse_pattern_is_stable_with_equal_energy():
    inv = tuple(-v for v in S.XI4)
    assert hm.is_stable(W4, S.XI4) and hm.is_stable(W4, inv) and hm.energy(W4, inv) == pytest.approx(hm.energy(W4, S.XI4))
    assert set(hm.find_fixed_points(W4)) == {S.XI4, inv}


def test_two_pattern_network_has_exactly_the_hand_derived_stable_states():
    W = hm.hebbian_weights(S.TWO_PATTERN4)
    assert W == ((0, 0, 0, -0.5), (0, 0, -0.5, 0), (0, -0.5, 0, 0), (-0.5, 0, 0, 0))
    assert set(hm.find_fixed_points(W)) == {(1, 1, -1, -1), (1, -1, 1, -1), (-1, 1, -1, 1), (-1, -1, 1, 1)}


def test_failure_cue_settles_at_a_spurious_attractor_for_every_update_order():
    W, pats = S.memory_weights("alpha_beta_gamma"), S.memory_patterns("alpha_beta_gamma")
    cue = S.cue_for(S.FAILURE_CUE)
    ends = {o: hm.settle(W, cue, order) for o, order in S.SCHEDULES8.items()}
    for o, run in ends.items():
        assert run["converged"] and run["flips"] >= 1 and hm.is_stable(W, run["final"]) and hm.classify_state(run["final"], pats) == "other", o
    assert hm.classify_state(cue, pats) == "other" and hm.hamming(cue, S.PATTERNS8["gamma"]) == 2 and not hm.is_stable(W, cue)


def test_capstone_endpoint_depends_on_the_update_order_and_the_memory_set():
    cue = S.cue_for(S.CAPSTONE_CUE)
    kinds = {}
    for sid in S.CAPSTONE_SETS:
        W, pats = S.memory_weights(sid), S.memory_patterns(sid)
        for o, order in S.SCHEDULES8.items():
            run = hm.settle(W, cue, order)
            kinds[(sid, o)] = (hm.classify_state(run["final"], pats), run["final"] == S.PATTERNS8["beta"])
    assert kinds[("alpha_beta", "forward")] == ("inverse", False) and kinds[("alpha_beta", "reverse")] == ("stored", True)
    assert len({v for v in kinds.values()}) >= 3


def test_single_stored_glyph_is_recovered_exactly():
    Wg = hm.hebbian_weights([S.GLYPH_TARGET_BIPOLAR])
    run = hm.settle(Wg, S.GLYPH_CUE_BIPOLAR)
    assert run["final"] == S.GLYPH_TARGET_BIPOLAR and run["converged"] and run["flips"] == len(S.GLYPH_FLIPS)
    assert hm.hamming(S.GLYPH_CUE_BIPOLAR, S.GLYPH_TARGET_BIPOLAR) == len(S.GLYPH_FLIPS)


def test_traces_are_deterministic_and_bounded():
    a = hm.settle(S.memory_weights("alpha_beta_gamma"), S.cue_for(S.FAILURE_CUE))
    b = hm.settle(S.memory_weights("alpha_beta_gamma"), S.cue_for(S.FAILURE_CUE))
    assert a == b
    with pytest.raises(hm.PatternError):
        hm.run_trace(W4, S.CUE4, [1] * (hm.MAX_STEPS + 1))
    with pytest.raises(hm.PatternError):
        hm.enumerate_states(hm.MAX_ENUM_UNITS + 1)
    assert len(hm.enumerate_states(4)) == 16 and len(set(hm.enumerate_states(4))) == 16


def test_encoding_conversion_round_trips_and_binary_is_never_accepted_as_bipolar():
    assert hm.to_bipolar((1, 1, 0, 0)) == S.XI4 and hm.to_binary(S.XI4) == (1, 1, 0, 0)
    with pytest.raises(hm.PatternError):
        hm.validate_bipolar((1, 0, 1, -1))                                               # 0 is not a bipolar value
    with pytest.raises(hm.PatternError):
        hm.to_bipolar((1, -1, 0, 0))


@pytest.mark.parametrize("bad", [(), [], "++--", None, (1, 2, 1), (1, float("nan")), (True, -1), (1.5, -1), tuple([1] * 37)])
def test_malformed_patterns_are_rejected(bad):
    with pytest.raises((hm.PatternError, TypeError)):
        hm.validate_bipolar(bad)


def test_malformed_weights_schedules_and_indices_are_rejected():
    with pytest.raises(hm.PatternError):
        hm.validate_weights(((0, 1), (2, 0)))                                           # asymmetric
    with pytest.raises(hm.PatternError):
        hm.validate_weights(((1, 0), (0, 0)))                                           # non-zero diagonal
    with pytest.raises(hm.PatternError):
        hm.validate_weights(((0, float("inf")), (float("inf"), 0)))
    with pytest.raises(hm.PatternError):
        hm.validate_weights(((0, 1, 2), (1, 0)))
    for u in (0, 5, -1, 2.0, True):
        with pytest.raises(hm.PatternError):
            hm.update_unit(W4, S.CUE4, u)
    with pytest.raises(hm.PatternError):
        hm.settle(W4, S.CUE4, (1, 2, 3))                                                 # order must name every unit once
    with pytest.raises(hm.PatternError):
        hm.hebbian_weights([(1, 1), (1, 1, 1)])
    with pytest.raises(hm.PatternError):
        hm.hebbian_weights([])


# --- Boltzmann -----------------------------------------------------------------------------------------------------------------------------------------------------

def test_all_eight_energies_match_the_independent_table():
    for s in bm.enumerate_states(3):
        lab = bm.label(s)
        assert bm.energy(s) == pytest.approx(ref.BM_ENERGY[lab], **CLOSE) == pytest.approx(ref.ref_bm_energy(*s), **CLOSE)
    assert [bm.label(s) for s in bm.enumerate_states(3)] == list(ref.BM_LABELS)


@pytest.mark.parametrize("T", [0.5, 1.0, 2.0])
def test_partition_function_and_probabilities_match_the_oracle(T):
    d = bm.distribution(S.BM_W, S.BM_B, T)
    assert d["Z"] == pytest.approx(ref.BM_Z[T], rel=1e-10) and d["Z"] == pytest.approx(ref.ref_bm_dist(T)[0], rel=1e-12)
    assert d["P"] == pytest.approx(list(ref.BM_P[T]), abs=1e-10) and d["P"] == pytest.approx(ref.ref_bm_dist(T)[1], abs=1e-12)
    assert sum(d["P"]) == pytest.approx(1.0, abs=1e-12) and all(p > 0 for p in d["P"])


def test_t1_figures_from_the_specification():
    d = bm.distribution(S.BM_W, S.BM_B, 1.0)
    assert d["Z"] == pytest.approx(13.9818477402, abs=1e-9)
    assert [round(p, 4) for p in d["P"]] == [0.0715, 0.0965, 0.0790, 0.0715, 0.0586, 0.2149, 0.1179, 0.2900]
    assert math.exp(1.4) == pytest.approx(4.0552, abs=5e-5) and d["q"][7] == pytest.approx(math.exp(1.4))
    assert bm.probability_of((1, 1, 1), T=0.5) == pytest.approx(0.4851, abs=5e-5) and bm.probability_of((1, 1, 1), T=2.0) == pytest.approx(0.1984, abs=5e-5)


def test_temperature_changes_probabilities_but_not_energies():
    lo, hi = bm.distribution(T=0.5), bm.distribution(T=2.0)
    assert lo["energies"] == hi["energies"] and lo["P"] != hi["P"]
    assert max(lo["P"]) > max(hi["P"]) and min(lo["P"]) < min(hi["P"])                # the distribution flattens as T rises


def test_conditional_probabilities_and_the_difference_from_the_joint():
    for T, want in ref.BM_COND_V1.items():
        r = bm.conditional_one(1, (0, 1, 1), S.BM_W, S.BM_B, T)
        assert r["field"] == pytest.approx(1.4) and r["p_one"] == pytest.approx(want, abs=1e-9) == pytest.approx(ref.ref_sigmoid(1.4 / T), abs=1e-9)
    assert bm.conditional_one(1, (0, 1, 1))["p_one"] != pytest.approx(bm.probability_of((1, 1, 1)))
    # the conditional agrees with the exact joint: P(v1=1|v2,h) = P(1,v2,h) / (P(0,v2,h)+P(1,v2,h))
    d = bm.distribution()
    ratio = d["P"][7] / (d["P"][3] + d["P"][7])
    assert ratio == pytest.approx(bm.conditional_one(1, (0, 1, 1))["p_one"], abs=1e-12)


def test_visible_marginal_sums_over_the_hidden_unit():
    d = bm.distribution()
    m = bm.marginal(d, (1, 2))
    assert m == pytest.approx(ref.BM_VISIBLE_MARGINAL_T1, abs=1e-9) and sum(m.values()) == pytest.approx(1.0)
    assert m["11"] == pytest.approx(d["P"][6] + d["P"][7])


@pytest.mark.parametrize("T", [0, -1, 0.0, 0.01, 1000, float("nan"), float("inf"), True, "1", None])
def test_invalid_temperatures_are_rejected(T):
    with pytest.raises(bm.BoltzmannError):
        bm.distribution(S.BM_W, S.BM_B, T)


def test_invalid_states_parameters_and_sampler_settings_are_rejected():
    for bad in ((0, 2, 1), (0, 1), "011", (), (True, 0, 1), (0.5, 0, 1)):
        with pytest.raises(bm.BoltzmannError):
            bm.energy(bad)
    with pytest.raises(bm.BoltzmannError):
        bm.distribution(((0, 1), (2, 0)), (0, 0), 1.0)                                  # asymmetric
    with pytest.raises(bm.BoltzmannError):
        bm.distribution(S.BM_W, (0.0, float("nan"), 0.0), 1.0)
    with pytest.raises(bm.BoltzmannError):
        bm.distribution(S.BM_W, (99.0, 0.0, 0.0), 1.0)
    with pytest.raises(bm.BoltzmannError):
        bm.enumerate_states(bm.MAX_UNITS + 1)
    for kw in ({"n_samples": 0}, {"n_samples": bm.MAX_SAMPLES + 1}, {"burn_in": -1}, {"thin": 0}, {"seed": -1}, {"seed": 1.5}, {"order": (1, 2)}, {"init": (0, 1)}):
        with pytest.raises(bm.BoltzmannError):
            bm.gibbs_sample(**kw)
    with pytest.raises(bm.BoltzmannError):
        bm.sampling_summary([], bm.distribution())


def test_large_energies_stay_finite_and_normalised():
    d = bm.normalize_energies([-60.0, 0.0, 60.0, 5.0], 0.05)
    assert all(math.isfinite(p) for p in d["P"]) and sum(d["P"]) == pytest.approx(1.0) and d["P"][0] == pytest.approx(1.0)
    assert d["q"] is None and d["Z"] is None                                           # q and Z overflow here; P is still exact
    assert bm.sigmoid(1e6) == 1.0 and bm.sigmoid(-1e6) == 0.0 and bm.sigmoid(0) == 0.5
    W = ((0, 10, 10), (10, 0, 10), (10, 10, 0))
    assert sum(bm.distribution(W, (10, 10, 10), 0.05)["P"]) == pytest.approx(1.0)


def test_exact_distribution_is_independent_of_the_seed():
    assert bm.distribution(T=1.0) == bm.distribution(T=1.0)
    a, b = bm.gibbs_sample(seed=1), bm.gibbs_sample(seed=2)
    assert bm.distribution(T=1.0)["P"] == bm.distribution(T=1.0)["P"] and len(a["samples"]) == len(b["samples"])


def test_sampler_is_reproducible_uses_a_local_rng_and_stays_valid():
    import random
    random.seed(123)
    before = random.random()
    random.seed(123)
    a = bm.gibbs_sample(seed=42, n_samples=300)
    b = bm.gibbs_sample(seed=42, n_samples=300)
    assert a["samples"] == b["samples"] and a["energies"] == b["energies"]
    assert random.random() == before                                                    # the sampler did not touch the global RNG
    assert all(len(s) == 3 and set(s) <= {0, 1} for s in a["samples"]) and len(a["samples"]) == 300
    assert bm.gibbs_sample(seed=42, n_samples=300, burn_in=10)["samples"] != a["samples"]
    assert a["energies"] == [bm.energy(s) for s in a["samples"]]


def test_sample_summary_matches_the_actual_counts_and_is_not_the_exact_distribution():
    d = bm.distribution()
    run = bm.gibbs_sample(n_samples=200, seed=7)
    sm = bm.sampling_summary(run["samples"], d)
    assert sum(sm["counts"].values()) == 200 == sm["total"]
    for lab in sm["labels"]:
        assert sm["counts"][lab] == sum(1 for s in run["samples"] if bm.label(s) == lab) and sm["freq"][lab] == pytest.approx(sm["counts"][lab] / 200)
        assert sm["diff"][lab] == pytest.approx(sm["freq"][lab] - sm["exact"][lab])
    assert sm["max_abs_diff"] > 0 and sm["freq"] != sm["exact"]                         # a finite sample is not the exact distribution


def test_long_sample_gets_close_to_the_exact_distribution():
    d = bm.distribution()
    sm = bm.sampling_summary(bm.gibbs_sample(n_samples=5000, seed=3)["samples"], d)
    assert sm["max_abs_diff"] < 0.03


def test_cooling_run_is_deterministic_and_bounded():
    a, b = bm.cooling_run(), bm.cooling_run()
    assert a == b and [s["T"] for s in a["stages"]] == [3.0, 2.0, 1.0, 0.5]
    assert a["stages"][-1]["mean_energy"] < a["stages"][0]["mean_energy"]
    with pytest.raises(bm.BoltzmannError):
        bm.cooling_run(temps=(1.0,) * 9)
