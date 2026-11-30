"""Independent oracle for Cognitive Computing Arc 8. It imports ONLY the standard library (no production engine, no scenario module): the LMU-style matrices come from the documented index
formula written as plain loops, the shifted-Legendre values from the binomial-sum definition in exact rational arithmetic, and the Euler recurrence is a scalar loop. The few fixed teaching
values (signal definitions, grid) are duplicated here on purpose so the oracle stays simple enough to inspect."""

from __future__ import annotations

import math
from fractions import Fraction


def ref_a(d):
    return [[(2 * i + 1) * (-1 if i < j else (-1) ** (i - j + 1)) for j in range(d)] for i in range(d)]


def ref_b(d):
    return [(2 * i + 1) * (-1) ** i for i in range(d)]


def ref_legendre(i, r):
    """P_i(r) = (-1)^i sum_j C(i,j) C(i+j,j) (-r)^j, exact for rational r."""
    r = Fraction(str(r))
    return (-1) ** i * sum(math.comb(i, j) * math.comb(i + j, j) * (-r) ** j for j in range(i + 1))


def ref_step(m, rho, u, d):
    """One explicit Euler step written component by component (previous state used for every component)."""
    A, B = ref_a(d), ref_b(d)
    return [m[i] + rho * (sum(A[i][j] * m[j] for j in range(d)) + B[i] * u) for i in range(d)]


def ref_states(u, theta, dt, d):
    """States after every sample (exact Fractions if theta and dt are given as strings; floats otherwise)."""
    rho = Fraction(str(dt)) / Fraction(str(theta)) if isinstance(dt, str) or isinstance(theta, str) else dt / theta
    m = [Fraction(0) if isinstance(rho, Fraction) else 0.0] * d
    out = []
    for x in u:
        xx = Fraction(str(x)) if isinstance(rho, Fraction) else x
        m = ref_step(m, rho, xx, d)
        out.append(m)
    return out


def ref_reconstruct(m, r):
    return sum(float(ref_legendre(i, r)) * float(m[i]) for i in range(len(m)))


def ref_mae(pairs):
    return sum(abs(a - b) for a, b in pairs) / len(pairs)


def ref_rmse(pairs):
    return math.sqrt(sum((a - b) ** 2 for a, b in pairs) / len(pairs))


def ref_ops(d, steps):
    return steps * (d * d + d)


def ref_spectral_radius_of_euler(d, rho, iters=6000):
    """max |1 + rho*lambda| estimated WITHOUT eigenvalues: the long-run geometric-mean growth per step of repeated application of (I + rho*A) to a fixed vector. A single step's norm ratio
    oscillates when the dominant eigenvalues are a complex pair, so the average of log growth over many steps is used (it converges to log of the spectral radius)."""
    A = ref_a(d)
    M = [[(1.0 if i == j else 0.0) + rho * A[i][j] for j in range(d)] for i in range(d)]
    v = [1.0 + 0.1 * i for i in range(d)]
    total, counted = 0.0, 0
    for k in range(iters):
        v = [sum(M[i][j] * v[j] for j in range(d)) for i in range(d)]
        norm = math.sqrt(sum(x * x for x in v))
        v = [x / norm for x in v]
        if k >= iters // 3:
            total += math.log(norm)
            counted += 1
    return math.exp(total / counted)


def ref_signal(sig, t):
    tau = 2 * math.pi
    if sig == "trend_wave":
        return 0.1 * t + 0.5 * math.sin(tau * 0.4 * t)
    if sig == "pulse":
        return 0.3 * math.sin(tau * 0.25 * t) + (1.0 if 2.0 <= t < 2.3 else 0.0)
    if sig == "two_tone":
        return math.sin(tau * 0.5 * t) + 0.5 * math.sin(tau * 1.0 * t)
    if sig == "mixed":
        return 0.4 * t if t < 2.0 else 0.8 + 0.3 * math.sin(tau * 1.5 * t) if t < 4.0 else 1.2 if t < 4.25 else 0.4 * math.sin(tau * 0.7 * t)
    if sig == "fast_wave":
        return 0.6 * math.sin(tau * 1.5 * t)
    return 1.0 if (t % 1.5) < 0.2 else 0.0


def ref_experiment_mae(sig, theta, dt, d, duration=5.0, grid=0.05):
    """The scoring protocol restated as plain loops: states at every sample, then every (evaluation time, lag) cell on the 0.05 s grid."""
    n = round(duration / dt)
    states = ref_states([ref_signal(sig, (k + 1) * dt) for k in range(n)], theta, dt, d)
    pairs = []
    j = 0
    while theta + j * grid <= duration + 1e-9:
        t = theta + j * grid
        m = states[round(t / dt) - 1]
        for l in range(round(theta / grid) + 1):
            tau = l * grid
            pairs.append((ref_reconstruct(m, tau / theta), ref_signal(sig, t - tau)))
        j += 1
    return ref_mae(pairs), ref_rmse(pairs), len(pairs)
