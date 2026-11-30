"""Independent oracle for Cognitive Computing Arc 7. It imports ONLY the standard library (no production engine, no scenario module): the LIF state machine is written out as a plain loop in EXACT
rational arithmetic (fractions.Fraction built from the decimal strings), so an equality-at-threshold step is decided exactly rather than by floating-point luck. The few fixed teaching values
are duplicated here on purpose (see the comments) so the oracle stays simple enough to inspect.

Convention (identical to the engine's, restated): steps t = 1..T, v_0 = 0, refractory counter 0. A step that is not refractory computes v = a*v_prev + (1 - a)*I_t; a spike is recorded iff v >= v_th
(equality counts); the voltage then resets to 0 in the same step (when reset is on) and the counter is set to R. A refractory step ignores the input, holds the voltage, cannot spike, and
decrements the counter by one."""

from __future__ import annotations

import math
from fractions import Fraction


def _q(x) -> Fraction:
    return Fraction(str(x))


def ref_lif(current, alpha, v_th, refractory=0, reset=True):
    """Returns (spike_steps, v_after_each_step as Fractions, counter_after_each_step)."""
    a, th, one = _q(alpha), _q(v_th), Fraction(1)
    v, counter = Fraction(0), 0
    spikes, volts, counters = [], [], []
    for t in range(1, len(current) + 1):
        if counter > 0:
            counter -= 1
        else:
            v = a * v + (one - a) * _q(current[t - 1])
            if v >= th:
                spikes.append(t)
                if reset:
                    v = Fraction(0)
                counter = refractory
        volts.append(v)
        counters.append(counter)
    return spikes, volts, counters


def ref_pre_reset(current, alpha, refractory_free=True):
    """The no-reset, no-refractory recurrence v_t = a v_(t-1) + (1 - a) I_t as Fractions (the 'what would the voltage do' trace)."""
    a, one, v, out = _q(alpha), Fraction(1), Fraction(0), []
    for i in current:
        v = a * v + (one - a) * _q(i)
        out.append(v)
    return out


def ref_closed_form(alpha, i, k) -> Fraction:
    """For constant input from v_0 = 0 with no reset: v_k = I (1 - a^k) (checked independently of the recurrence)."""
    return _q(i) * (1 - _q(alpha) ** k)


def ref_alpha(tau, dt) -> float:
    return math.exp(-float(dt) / float(tau))


def ref_count(spikes, a, b) -> int:
    return sum(1 for s in spikes if a <= s <= b)


def ref_rate(spikes, a, b) -> Fraction:
    return Fraction(ref_count(spikes, a, b), b - a + 1)


def ref_latency(spikes, onset):
    for s in spikes:
        if s >= onset:
            return s - onset
    return None


def ref_isis(spikes):
    return [spikes[k + 1] - spikes[k] for k in range(len(spikes) - 1)]


# --- stimuli (duplicated literals: the family definition of pulse_signature_v1) --------------------------------------------------------------------------------------------
def ref_pulses(onsets, amp=4, length=2, steps=80):
    cur = [0] * steps
    for o in onsets:
        for k in range(length):
            if 1 <= o + k <= steps:
                cur[o + k - 1] = amp
    return cur


def ref_constant(value, steps=80, onset=5):
    return [0 if t < onset else value for t in range(1, steps + 1)]


def ref_tuning_drive(s, gain=1.0, center=0.4, width=0.18, peak=2.0) -> float:
    return peak * gain * math.exp(-((s - center) ** 2) / (2.0 * width ** 2))


def ref_decode(count, isi, isi_thr, sustained_count=4) -> str:
    if count >= sustained_count:
        return "sustained"
    if count == 0:
        return "silent"
    if count == 1:
        return "brief"
    return "near" if isi <= isi_thr else "far"


def ref_nearest(point, book) -> str:
    dist = {k: math.sqrt((point[0] - v[0]) ** 2 + (point[1] - v[1]) ** 2) for k, v in book.items()}
    return min(sorted(dist), key=lambda k: dist[k])
