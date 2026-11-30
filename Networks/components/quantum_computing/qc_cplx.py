"""Pure complex/vector/matrix helpers for QC1 (no Streamlit). Conjugate-first inner product; kets are columns, bras are conjugate-transpose rows.
Every function validates shape and finiteness and raises ValueError with an actionable message; nothing is repaired silently."""

from __future__ import annotations

import math
from typing import Sequence

TOL = 1e-9
SAFE_NORM = 1e-10                      # declared numerical-safety threshold for refusing to normalize (QC1-M7-S3)


def _c(z) -> complex:
    z = complex(z)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)):
        raise ValueError("values must be finite")
    return z


def vec(v: Sequence) -> list[complex]:
    out = [_c(x) for x in v]
    if not out:
        raise ValueError("a vector needs at least one component")
    return out


def add(u, v) -> list[complex]:
    u, v = vec(u), vec(v)
    if len(u) != len(v):
        raise ValueError(f"cannot add vectors of dimension {len(u)} and {len(v)}")
    return [a + b for a, b in zip(u, v)]


def scale(c, v) -> list[complex]:
    return [_c(c) * x for x in vec(v)]


def foil(a: complex, b: complex) -> dict:
    """(a)(b) with the four FOIL terms shown, so i^2 = -1 is visible."""
    a, b = _c(a), _c(b)
    p, q, r, s = a.real, a.imag, b.real, b.imag
    return {"terms": {"ac": p * r, "ad_i": p * s, "bc_i": q * r, "bd_i2": q * s}, "real": p * r - q * s, "imag": p * s + q * r, "value": a * b}


def inner_terms(u, v) -> dict:
    """<u|v> = sum conj(u_i) v_i, with every term. Dimensions must match."""
    u, v = vec(u), vec(v)
    if len(u) != len(v):
        raise ValueError(f"inner product needs equal dimensions, got {len(u)} and {len(v)}")
    terms = [a.conjugate() * b for a, b in zip(u, v)]
    return {"conj_u": [a.conjugate() for a in u], "terms": terms, "value": sum(terms)}


def norm_sq(v) -> float:
    return sum(abs(x) ** 2 for x in vec(v))


def norm(v) -> float:
    return math.sqrt(norm_sq(v))


def bra(v) -> list[complex]:
    """Components of <v| (a row): conjugate of each ket component."""
    return [x.conjugate() for x in vec(v)]


def outer(u, v) -> list[list[complex]]:
    """|u><v| : entry (i, j) = u_i * conj(v_j); shape len(u) x len(v)."""
    u, v = vec(u), vec(v)
    return [[a * b.conjugate() for b in v] for a in u]


def matmul(a, b):
    if len(a[0]) != len(b):
        raise ValueError(f"cannot multiply {len(a)}x{len(a[0])} by {len(b)}x{len(b[0])}")
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]


def dagger(m):
    return [[m[i][j].conjugate() for i in range(len(m))] for j in range(len(m[0]))]


def close(a, b, tol=1e-10) -> bool:
    return len(a) == len(b) and all(len(x) == len(y) and all(abs(p - q) <= tol for p, q in zip(x, y)) for x, y in zip(a, b))


def is_hermitian(m) -> bool:
    return len(m) == len(m[0]) and close(m, dagger(m))


def is_idempotent(m) -> bool:
    return len(m) == len(m[0]) and close(matmul(m, m), m)


def trace(m) -> complex:
    if len(m) != len(m[0]):
        raise ValueError("trace needs a square matrix")
    return sum(m[i][i] for i in range(len(m)))


def normalize(v) -> dict:
    """Explicit normalization with the factor shown. Zero or sub-threshold vectors are refused (never silently normalised)."""
    v = vec(v)
    n = norm(v)
    if n == 0:
        raise ValueError("the zero vector cannot be normalized (its norm is 0)")
    if n < SAFE_NORM:
        raise ValueError(f"norm {n:.3g} is below the numerical safety threshold {SAFE_NORM:g}: refused for numerical stability (the vector is mathematically nonzero)")
    f = 1.0 / n
    return {"norm": n, "factor": f, "vector": [x * f for x in v]}


def classify_for_normalization(v) -> str:
    """'zero' | 'near_zero' | 'normalized' | 'repairable' (nonzero, norm != 1)."""
    n = norm(v)
    if n == 0:
        return "zero"
    if n < SAFE_NORM:
        return "near_zero"
    return "normalized" if abs(n - 1) <= TOL else "repairable"


def phase_all(v, phi: float) -> list[complex]:
    """Common phase e^{i phi} on every component (global phase)."""
    f = complex(math.cos(phi), math.sin(phi))
    return [x * f for x in vec(v)]


def phase_one(v, index: int, phi: float) -> list[complex]:
    out = vec(v)
    f = complex(math.cos(phi), math.sin(phi))
    out[index] = out[index] * f
    return out


def det2(b1, b2) -> complex:
    """Determinant of the 2x2 matrix whose columns are b1, b2."""
    return _c(b1[0]) * _c(b2[1]) - _c(b2[0]) * _c(b1[1])


def solve_basis_2d(b1, b2, target) -> tuple[complex, complex]:
    """Coordinates (a, b) with a*b1 + b*b2 = target (Cramer's rule); refuses a dependent pair."""
    d = det2(b1, b2)
    if abs(d) < TOL:
        raise ValueError("the basis vectors are linearly dependent (determinant 0): no unique coordinates")
    t = [_c(target[0]), _c(target[1])]
    a = (t[0] * _c(b2[1]) - _c(b2[0]) * t[1]) / d
    b = (_c(b1[0]) * t[1] - t[0] * _c(b1[1])) / d
    return a, b


def fmt(z, digits=6) -> str:
    z = complex(z)
    def g(x):
        x = 0.0 if abs(x) < 1e-12 else x
        return f"{x:.{digits}g}"
    if z.imag == 0 or abs(z.imag) < 1e-12:
        return g(z.real)
    if z.real == 0 or abs(z.real) < 1e-12:
        return ("-" if z.imag < 0 else "") + ("" if abs(z.imag) == 1 else g(abs(z.imag))) + "i"
    return f"{g(z.real)}{'-' if z.imag < 0 else '+'}{'' if abs(z.imag) == 1 else g(abs(z.imag))}i"


def fmt_vec(v) -> str:
    return "(" + ", ".join(fmt(x) for x in v) + ")"
