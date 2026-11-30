"""UCS619 Quantum Computing: course-owned deterministic math engine (no Streamlit, no Qiskit, no network).

Conventions (Batch 1 consistency audit):
  * inner product <u|v> = sum(conj(u_i) v_i)  (conjugate-first)
  * kets are column vectors; bras are conjugate-transpose rows
  * tensor order |q_(n-1)...q_0>, q0 rightmost; two-qubit order 00, 01, 10, 11
  * basis change c_new = U^dagger v_old (a change of description, not physical evolution)
Invalid input raises QCMathError; nothing is silently normalised or truncated.
"""

from __future__ import annotations

import ast
import math
from typing import Sequence

TOL = 1e-9
_MASK = (1 << 64) - 1


class QCMathError(ValueError):
    """Raised for any invalid quantum-math input."""


# ---------------------------------------------------------------- scalars
def parse_complex(re_part, im_part=0.0) -> complex:
    """Complex scalar from separate real and imaginary numerics (never from free text)."""
    for name, v in (("real", re_part), ("imaginary", im_part)):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise QCMathError(f"{name} part must be a number, got {v!r}")
        if not math.isfinite(v):
            raise QCMathError(f"{name} part must be finite, got {v!r}")
    return complex(float(re_part), float(im_part))


def parse_complex_text(text: str) -> complex:
    """Parse text such as '0.5', '-i', '1+2i', '3-0.5i' (a single i or j unit); no eval."""
    if not isinstance(text, str) or not text.strip():
        raise QCMathError("complex text must be a non-empty string")
    s = text.replace(" ", "").replace("j", "i")
    if s.count("i") > 1:
        raise QCMathError(f"cannot parse complex number {text!r}")
    try:
        if "i" not in s:
            return parse_complex(float(s))
        if not s.endswith("i"):
            raise QCMathError(f"imaginary unit must be last in {text!r}")
        body = s[:-1]
        cut = max(body.rfind("+"), body.rfind("-"))
        while cut > 0 and body[cut - 1] in "eE":
            cut = max(body.rfind("+", 0, cut - 1), body.rfind("-", 0, cut - 1))
        head, tail = (body[:cut], body[cut:]) if cut > 0 else ("", body)
        if tail in ("", "+"):
            tail = "+1"
        elif tail == "-":
            tail = "-1"
        return parse_complex(float(head) if head else 0.0, float(tail))
    except ValueError as exc:
        raise QCMathError(f"cannot parse complex number {text!r}") from exc


def conj(z: complex) -> complex:
    return complex(z).conjugate()


def modulus(z: complex) -> float:
    return abs(complex(z))


def phase(z: complex) -> float:
    if abs(z) < TOL:
        raise QCMathError("phase of zero is undefined")
    return math.atan2(z.imag, z.real)


def polar(r: float, theta: float) -> complex:
    if r < 0:
        raise QCMathError("modulus must be non-negative")
    return complex(r * math.cos(theta), r * math.sin(theta))


# ---------------------------------------------------------------- vectors
def _vec(v: Sequence) -> list[complex]:
    out = [complex(x) for x in v]
    if not out:
        raise QCMathError("vector must be non-empty")
    return out


def inner(u: Sequence, v: Sequence) -> complex:
    u, v = _vec(u), _vec(v)
    if len(u) != len(v):
        raise QCMathError(f"dimension mismatch: {len(u)} vs {len(v)}")
    return sum(a.conjugate() * b for a, b in zip(u, v))


def norm(v: Sequence) -> float:
    return math.sqrt(inner(v, v).real)


def normalise(v: Sequence) -> list[complex]:
    n = norm(v)
    if n < TOL:
        raise QCMathError("cannot normalise the zero vector")
    return [x / n for x in _vec(v)]


def is_normalised(v: Sequence, tol: float = TOL) -> bool:
    return abs(norm(v) - 1.0) <= tol


def require_normalised(v: Sequence, tol: float = 1e-9) -> list[complex]:
    if not is_normalised(v, tol):
        raise QCMathError(f"state is not normalised: norm {norm(v):.12g}")
    return _vec(v)


def real_dimension(complex_dim: int) -> int:
    """C^n has real dimension 2n (C^2 -> 4)."""
    if complex_dim < 1:
        raise QCMathError("dimension must be positive")
    return 2 * complex_dim


# ---------------------------------------------------------------- matrices
Matrix = list[list[complex]]


def mat(rows: Sequence[Sequence]) -> Matrix:
    m = [[complex(x) for x in r] for r in rows]
    if not m or not m[0] or any(len(r) != len(m[0]) for r in m):
        raise QCMathError("matrix must be non-empty and rectangular")
    return m


def shape(m: Matrix) -> tuple[int, int]:
    return len(m), len(m[0])


def dagger(m: Sequence[Sequence]) -> Matrix:
    m = mat(m)
    return [[m[i][j].conjugate() for i in range(len(m))] for j in range(len(m[0]))]


def matmul(a: Sequence[Sequence], b: Sequence[Sequence]) -> Matrix:
    a, b = mat(a), mat(b)
    if len(a[0]) != len(b):
        raise QCMathError(f"incompatible shapes {shape(a)} x {shape(b)}")
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]


def matvec(a: Sequence[Sequence], v: Sequence) -> list[complex]:
    a, v = mat(a), _vec(v)
    if len(a[0]) != len(v):
        raise QCMathError(f"incompatible shapes {shape(a)} x ({len(v)},)")
    return [sum(a[i][k] * v[k] for k in range(len(v))) for i in range(len(a))]


def identity(n: int) -> Matrix:
    if n < 1:
        raise QCMathError("size must be positive")
    return [[1.0 + 0j if i == j else 0j for j in range(n)] for i in range(n)]


def outer(u: Sequence, v: Sequence) -> Matrix:
    """|u><v|: entry (i, j) = u_i conj(v_j). Not automatically a projector."""
    u, v = _vec(u), _vec(v)
    return [[a * b.conjugate() for b in v] for a in u]


def trace(m: Sequence[Sequence]) -> complex:
    m = mat(m)
    if len(m) != len(m[0]):
        raise QCMathError("trace requires a square matrix")
    return sum(m[i][i] for i in range(len(m)))


def allclose(a: Sequence[Sequence], b: Sequence[Sequence], tol: float = 1e-9) -> bool:
    a, b = mat(a), mat(b)
    return shape(a) == shape(b) and all(abs(x - y) <= tol for ra, rb in zip(a, b) for x, y in zip(ra, rb))


def is_hermitian(m, tol: float = 1e-9) -> bool:
    m = mat(m)
    return len(m) == len(m[0]) and allclose(m, dagger(m), tol)


def is_unitary(m, tol: float = 1e-9) -> bool:
    m = mat(m)
    return len(m) == len(m[0]) and allclose(matmul(dagger(m), m), identity(len(m)), tol)


def require_unitary(m, tol: float = 1e-9) -> Matrix:
    if not is_unitary(m, tol):
        raise QCMathError("matrix is not unitary (U†U ≠ I)")
    return mat(m)


def is_projector(m, tol: float = 1e-9) -> bool:
    m = mat(m)
    return is_hermitian(m, tol) and allclose(matmul(m, m), m, tol)


def kron(a: Sequence[Sequence], b: Sequence[Sequence]) -> Matrix:
    a, b = mat(a), mat(b)
    rb, cb = shape(b)
    return [[a[i // rb][j // cb] * b[i % rb][j % cb] for j in range(len(a[0]) * cb)] for i in range(len(a) * rb)]


def kron_vec(u: Sequence, v: Sequence) -> list[complex]:
    """u ⊗ v with u the more significant (left) factor: index = i*len(v) + j."""
    u, v = _vec(u), _vec(v)
    return [a * b for a in u for b in v]


def kron_index(i: int, j: int, dim_right: int) -> int:
    return i * dim_right + j


def basis_label(index: int, n_qubits: int) -> str:
    """Bit string of |q_(n-1)...q_0>; q0 is the rightmost bit."""
    if n_qubits < 1 or not 0 <= index < 2 ** n_qubits:
        raise QCMathError("index out of range for this many qubits")
    return format(index, f"0{n_qubits}b")


def to_basis(u_cols: Sequence[Sequence], v_old: Sequence) -> list[complex]:
    """Coordinates of v in the orthonormal basis whose columns are U's columns: c_new = U† v_old."""
    require_unitary(u_cols)
    return matvec(dagger(u_cols), v_old)


# ---------------------------------------------------------------- Born rule
def born_probabilities(state: Sequence, basis: Sequence[Sequence] | None = None) -> list[float]:
    """P_k = |<b_k|psi>|^2 for orthonormal basis vectors b_k (default: computational)."""
    psi = require_normalised(state)
    if basis is None:
        return [abs(x) ** 2 for x in psi]
    for k, b in enumerate(basis):
        if not is_normalised(b):
            raise QCMathError(f"basis vector {k} is not normalised")
    for i in range(len(basis)):
        for j in range(i + 1, len(basis)):
            if abs(inner(basis[i], basis[j])) > 1e-9:
                raise QCMathError(f"basis vectors {i} and {j} are not orthogonal")
    return [abs(inner(b, psi)) ** 2 for b in basis]


def projector_onto(b: Sequence) -> Matrix:
    return outer(require_normalised(b), b)


def post_measurement_state(state: Sequence, b: Sequence) -> tuple[float, list[complex]]:
    """(probability, normalised post-measurement state) for outcome |b>; zero-probability outcomes raise."""
    psi = require_normalised(state)
    p = abs(inner(b, psi)) ** 2
    if p < TOL:
        raise QCMathError("outcome has zero probability; post-measurement state undefined")
    projected = matvec(projector_onto(b), psi)
    return p, [x / math.sqrt(p) for x in projected]


# ---------------------------------------------------------------- standard objects
_S = 1 / math.sqrt(2)
KET0 = [1 + 0j, 0j]
KET1 = [0j, 1 + 0j]
KET_PLUS = [_S + 0j, _S + 0j]
KET_MINUS = [_S + 0j, -_S + 0j]
H = [[_S + 0j, _S + 0j], [_S + 0j, -_S + 0j]]
Z = [[1 + 0j, 0j], [0j, -1 + 0j]]


def rotated_basis(theta: float) -> list[list[complex]]:
    """Real rotated basis {cos(t/2)|0>+sin(t/2)|1>, -sin(t/2)|0>+cos(t/2)|1>}; theta=pi/2 gives (|0>±|1>)-type bases."""
    c, s = math.cos(theta / 2), math.sin(theta / 2)
    return [[c + 0j, s + 0j], [-s + 0j, c + 0j]]


# ---------------------------------------------------------------- sampling and intervals
def splitmix64_uniforms(seed: int, n: int) -> list[float]:
    """SplitMix64-v1 (explicitly non-cryptographic): u = (r >> 11) / 2^53 for each shot."""
    if not isinstance(seed, int) or isinstance(seed, bool) or seed < 0 or seed > _MASK:
        raise QCMathError("seed must be an unsigned 64-bit integer")
    if not isinstance(n, int) or isinstance(n, bool) or n < 0:
        raise QCMathError("shot count must be a non-negative integer")
    state, out = seed, []
    for _ in range(n):
        state = (state + 0x9E3779B97F4A7C15) & _MASK
        z = state
        z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK
        z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK
        r = z ^ (z >> 31)
        out.append((r >> 11) / 2 ** 53)
    return out


def sample_binary(p0: float, shots: int, seed: int) -> tuple[int, int]:
    """(zeros, ones): outcome 0 when u < p0."""
    if not (0.0 <= p0 <= 1.0):
        raise QCMathError("p0 must lie in [0, 1]")
    zeros = sum(1 for u in splitmix64_uniforms(seed, shots) if u < p0)
    return zeros, shots - zeros


def expected_count(p: float, n: int) -> float:
    return p * n


def count_sd(p: float, n: int) -> float:
    return math.sqrt(n * p * (1 - p))


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Two-sided Wilson score interval for a Bernoulli probability (not for the exact Born probability)."""
    if n <= 0 or not 0 <= k <= n:
        raise QCMathError("need N > 0 and 0 <= k <= N")
    ph = k / n
    d = 1 + z * z / n
    centre = (ph + z * z / (2 * n)) / d
    half = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def safe_literal_number(text: str) -> float:
    """Numeric literal only (no evaluation of expressions)."""
    try:
        v = ast.literal_eval(text.strip())
    except (ValueError, SyntaxError) as exc:
        raise QCMathError(f"not a numeric literal: {text!r}") from exc
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise QCMathError(f"not a finite number: {text!r}")
    return float(v)
