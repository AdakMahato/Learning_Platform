"""Amplitude teaching model for QC0-M3 (pure Python, no Streamlit). One numerical model feeds the figures, the text twins and the gates.

Conventions: |z|^2 = z * conj(z) (real, nonnegative); phase is atan2(Im, Re) in (-pi, pi] and undefined for z = 0;
a normalized pair has |a|^2 + |b|^2 = 1 within TOL. Nothing here repairs or rounds a learner value; repair is a separate explicit function.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

TOL = 1e-9


def _finite(z: complex, name: str = "amplitude") -> complex:
    z = complex(z)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)):
        raise ValueError(f"{name} must be finite")
    return z


@dataclass(frozen=True)
class AmplitudeSummary:
    z: complex
    real: float
    imag: float
    modulus: float
    modulus_sq: float
    phase: float | None          # radians in (-pi, pi]; None for z = 0
    phase_deg: float | None

    @property
    def is_zero(self) -> bool:
        return self.modulus == 0.0


def summarise(z: complex) -> AmplitudeSummary:
    z = _finite(z)
    m = math.hypot(z.real, z.imag)
    msq = (z * z.conjugate()).real            # alpha * alpha-star, as taught
    ph = None if m == 0.0 else math.atan2(z.imag, z.real)
    return AmplitudeSummary(z, z.real, z.imag, m, msq, ph, None if ph is None else math.degrees(ph))


def format_complex(z: complex, digits: int = 6) -> str:
    """Readable form without hiding the value: 0.6, 0.8i, -0.8i, 0.6+0.8i, 0."""
    z = _finite(z)
    # float noise (4.33e-17 next to 0.5) is not a value: snap a component that is below 1e-12 of the other (or of 1) to 0
    re_, im_ = z.real, z.imag
    if abs(re_) < 1e-12 * max(abs(im_), 1.0) and re_ != 0 and im_ != 0:
        re_ = 0.0
    if abs(im_) < 1e-12 * max(abs(re_), 1.0) and im_ != 0 and re_ != 0:
        im_ = 0.0
    z = complex(re_, im_)
    def g(x):
        return f"{x:.{digits}g}"
    if z.imag == 0:
        return g(z.real) if z.real != 0 else "0"
    im = "" if abs(z.imag) == 1 else g(abs(z.imag))
    imag_part = f"{im}i"
    if z.real == 0:
        return ("-" if z.imag < 0 else "") + imag_part
    return f"{g(z.real)}{'-' if z.imag < 0 else '+'}{imag_part}"


def unit_phasor(degrees: float) -> complex:
    """e^{i theta} for the four taught angles, with exact axis values (no 6e-17 noise)."""
    exact = {0: 1 + 0j, 90: 1j, 180: -1 + 0j, 270: -1j}
    d = degrees % 360
    return exact[int(d)] if d in exact else complex(math.cos(math.radians(d)), math.sin(math.radians(d)))


def from_polar(r: float, phi: float) -> complex:
    if not (math.isfinite(r) and math.isfinite(phi)) or r < 0:
        raise ValueError("modulus must be a finite nonnegative number and phase finite")
    z = complex(r * math.cos(phi), r * math.sin(phi))
    # exact zeros on the axes so displayed real/imag parts are not polluted by 1e-17
    return complex(0.0 if abs(z.real) < 1e-15 else z.real, 0.0 if abs(z.imag) < 1e-15 else z.imag)


# ---------------------------------------------------------------- probability budget
@dataclass(frozen=True)
class Budget:
    contributions: tuple[float, ...]
    total: float
    status: str            # "under" | "normalized" | "over"
    delta: float           # total - 1 (negative = deficit, positive = excess)


def budget(amplitudes, tol: float = TOL) -> Budget:
    amps = [_finite(a) for a in amplitudes]
    if not amps:
        raise ValueError("need at least one amplitude")
    parts = tuple((a * a.conjugate()).real for a in amps)
    total = math.fsum(parts)
    delta = total - 1.0
    status = "normalized" if abs(delta) <= tol else ("under" if delta < 0 else "over")
    return Budget(parts, total, status, delta)


@dataclass(frozen=True)
class Repair:
    before: tuple[complex, ...]
    factor: float
    after: tuple[complex, ...]
    before_budget: Budget
    after_budget: Budget
    operation: str


def repair(amplitudes) -> Repair:
    """Explicit repair: multiply EVERY component by the same positive factor 1/sqrt(sum |a_i|^2). Only called when the learner asks.
    Zero vector -> ValueError (no direction to scale). The relative phase and the ratio of magnitudes are preserved."""
    amps = tuple(_finite(a) for a in amplitudes)
    b = budget(amps)
    if b.total == 0.0:
        raise ValueError("the zero vector cannot be normalized: there is no direction to scale")
    f = 1.0 / math.sqrt(b.total)
    after = tuple(a * f for a in amps)
    return Repair(amps, f, after, b, budget(after),
                  f"Multiplied every amplitude by the single factor 1/sqrt({b.total:.12g}) = {f:.12g}")


def pair_from_magnitudes(a: float, b: float) -> tuple[complex, complex]:
    if min(a, b) < 0:
        raise ValueError("magnitudes are nonnegative")
    return complex(a, 0), complex(b, 0)
