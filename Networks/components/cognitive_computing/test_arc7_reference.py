"""Arc 7 oracle tests: the independent exact-arithmetic LIF reference must itself match the hand-worked values of the approved design (v1 = 0.1, v2 = 0.19, v3 = 0.271, v8 ~ 0.5695, v9 ~ 0.6126 -> spike
at step 9) and obey the declared conventions on tiny fixtures, before it is trusted to check the production engine. The oracle imports only the standard library."""

from __future__ import annotations

import ast
import math
import pathlib
from fractions import Fraction as Fr

import pytest

from components.cognitive_computing import cc7_reference as R

PKG = pathlib.Path(__file__).resolve().parent
ONE = [1] * 40


def test_the_worked_example_matches_the_design_exactly():
    pre = R.ref_pre_reset(ONE, "0.9")
    assert pre[0] == Fr(1, 10) and pre[1] == Fr(19, 100) and pre[2] == Fr(271, 1000)
    assert float(pre[7]) == pytest.approx(0.5695, abs=5e-5) and float(pre[8]) == pytest.approx(0.6126, abs=5e-5)
    spikes, volts, _c = R.ref_lif(ONE, "0.9", "0.6")
    assert spikes[0] == 9 and volts[8] == 0 and volts[9] == Fr(1, 10)                       # reset to zero at the event step; the next step restarts from 0


def test_closed_form_matches_the_recurrence_for_constant_input():
    for a in ("0.8", "0.9", "0.95"):
        for i in ("0.5", "1", "1.5"):
            pre = R.ref_pre_reset([float(i)] * 25, a)
            assert all(pre[k - 1] == R.ref_closed_form(a, i, k) for k in range(1, 26))


def test_equality_with_the_threshold_fires_exactly_in_rational_arithmetic():
    spikes, _v, _c = R.ref_lif([1, 1, 1], "0.5", "0.5")
    assert spikes[0] == 1                                                                  # v1 = 1/2 == threshold: the declared rule is v >= threshold
    assert R.ref_lif([1] * 3, "0.5", "0.5000001")[0] == [] or R.ref_lif([1] * 3, "0.5", "0.5000001")[0][0] > 1


def test_no_spike_and_all_spike_edge_cases():
    assert R.ref_lif([0] * 20, "0.9", "0.6")[0] == []
    assert R.ref_lif([0.5] * 100, "0.9", "0.6")[0] == []
    assert R.ref_lif([100] * 5, "0.1", "0.6")[0] == [1, 2, 3, 4, 5]                      # a huge drive spikes at every step when nothing pauses it
    assert R.ref_latency([], 5) is None and R.ref_isis([]) == [] and R.ref_isis([7]) == []


def test_refractory_mask_counter_and_voltage_hold():
    spikes, volts, counters = R.ref_lif(ONE, "0.9", "0.6", refractory=3)
    assert spikes[:3] == [9, 21, 33]
    assert counters[8:13] == [3, 2, 1, 0, 0] and all(v == 0 for v in volts[8:12]) and volts[12] == Fr(1, 10)
    paused = {t for s in spikes for t in range(s + 1, s + 4)}
    assert not (paused & set(spikes))


def test_reset_off_keeps_the_voltage_and_refires_every_step():
    spikes, volts, _c = R.ref_lif(ONE, "0.9", "0.6", reset=False)
    assert spikes[:4] == [9, 10, 11, 12] and volts[9] > volts[8]


def test_count_rate_latency_and_isi_conventions():
    s = [9, 18, 27, 36]
    assert R.ref_count(s, 9, 27) == 3 and R.ref_count(s, 10, 26) == 1 and R.ref_rate(s, 9, 27) == Fr(3, 19)
    assert R.ref_latency(s, 5) == 4 and R.ref_latency(s, 10) == 8 and R.ref_latency(s, 40) is None and R.ref_isis(s) == [9, 9, 9]


def test_alpha_from_tau_is_the_exact_exponential_retention():
    assert R.ref_alpha(10, 1) == pytest.approx(math.exp(-0.1)) and R.ref_alpha(10, 1) == pytest.approx(0.904837, abs=1e-6) and R.ref_alpha(5, 1) == pytest.approx(0.818731, abs=1e-6)


def test_stimulus_builders_and_decoder_rules():
    cur = R.ref_pulses((5, 11))
    assert cur[4:6] == [4, 4] and cur[10:12] == [4, 4] and sum(cur) == 16 and len(cur) == 80
    assert R.ref_constant(0.9)[:5] == [0, 0, 0, 0, 0.9]
    assert R.ref_decode(6, 13, 13) == "sustained" and R.ref_decode(1, None, 13) == "brief" and R.ref_decode(2, 13, 13) == "near" and R.ref_decode(2, 14, 13) == "far" and R.ref_decode(0, None, 13) == "silent"
    assert R.ref_tuning_drive(0.4) == pytest.approx(2.0) and R.ref_tuning_drive(0.4, gain=0.6) == pytest.approx(1.2)
    assert R.ref_nearest((2.0, 9.0), {"near": (2.0, 6.5), "far": (2.0, 21.0)}) == "near" and R.ref_nearest((1, 1), {"b": (0, 0), "a": (0, 0)}) == "a"        # ties break by label


def test_the_oracle_imports_only_the_standard_library():
    tree = ast.parse((PKG / "cc7_reference.py").read_text(encoding="utf-8"))
    mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | {(n.module or "").split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert mods <= {"__future__", "math", "fractions"}
