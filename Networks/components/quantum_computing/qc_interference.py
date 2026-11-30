"""Two-path interference model for QC0-M4 (pure Python). Coherent: add AMPLITUDES first, then |A|^2. Incoherent (mutually exclusive
classical alternatives): add PROBABILITIES. The two are different physical questions and are never swapped."""

from __future__ import annotations

import math

from components.quantum_computing import qc_amplitudes as qa


def interfere(a1: complex, a2: complex) -> dict:
    a1, a2 = complex(a1), complex(a2)
    for z in (a1, a2):
        if not (math.isfinite(z.real) and math.isfinite(z.imag)):
            raise ValueError("amplitudes must be finite")
    A = a1 + a2
    return {"a1": a1, "a2": a2, "A": A, "p_coherent": (A * A.conjugate()).real,
            "p_path1": (a1 * a1.conjugate()).real, "p_path2": (a2 * a2.conjugate()).real,
            "p_incoherent": (a1 * a1.conjugate()).real + (a2 * a2.conjugate()).real}


def diagnose(a1: complex, a2: complex, tol: float = 1e-9) -> str:
    """'constructive' | 'destructive' | 'partial' by comparing |A| with |a1|+|a2| and ||a1|-|a2||. Zero paths -> 'none'."""
    m1, m2 = abs(complex(a1)), abs(complex(a2))
    if m1 < tol or m2 < tol:
        return "none"
    mA = abs(complex(a1) + complex(a2))
    if abs(mA - (m1 + m2)) <= tol:
        return "constructive"
    if abs(mA - abs(m1 - m2)) <= tol:
        return "destructive" if abs(m1 - m2) <= tol else "partial_antiparallel"
    return "partial"


def relative_phase(a1: complex, a2: complex) -> float | None:
    """arg(a2) - arg(a1) wrapped to (-pi, pi]; None if either path amplitude is zero."""
    s1, s2 = qa.summarise(a1), qa.summarise(a2)
    if s1.phase is None or s2.phase is None:
        return None
    d = s2.phase - s1.phase
    while d <= -math.pi:
        d += 2 * math.pi
    while d > math.pi:
        d -= 2 * math.pi
    return d
