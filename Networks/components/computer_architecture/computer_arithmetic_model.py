"""The authoritative Arc 8 computer-arithmetic model.

Every Arc 8 visualization, every worked numerical example, every Sandbox
tool, and every test derives its multiplication/division state trace,
result, and correctness check from THIS module - never re-derived
independently in a mission or a component file. This mirrors exactly how
Arc 7's cache_model.py is the single source of truth for every cache
visualization.

============================================================
ARITHMETIC CONVENTION (documented once, referenced everywhere)
============================================================

OPERAND WIDTH: n = 8 bits by default (the same register/ALU width Arc 3
established - `datapath_model.py`'s registers and `logic_model.py`'s ALU
are 8 bits wide). A narrower width (e.g. 4 bits) is used only for the one
deliberately small worked example that makes product-width truncation
vivid (see Experience 8.2's "Product Width" stage) - never as a silent
inconsistency.

UNSIGNED REPRESENTATION: plain binary, range 0..2^n-1.

SIGNED REPRESENTATION: two's complement, range -2^(n-1)..2^(n-1)-1 -
Arc 1's (CAX-1.4) convention, reused verbatim, never redefined.

MULTIPLICATION:
  - UNSIGNED shift-and-add multiplies two n-bit unsigned operands and
    produces a 2n-bit unsigned product - always exact, no overflow is
    possible at the full 2n-bit width (that's the whole point of
    Experience 8.2's product-width lesson: the full result needs 2n
    bits, and only a DELIBERATE later truncation into an n-bit
    destination can lose information).
  - SIGNED (Booth) multiplies two n-bit two's-complement operands and
    produces a 2n-bit two's-complement product - also always exact at
    full width, by the same reasoning.

DIVISION (UNSIGNED ONLY - a deliberate, disclosed scope decision, not an
oversight): this arc's restoring/non-restoring division hardware divides
an n-bit UNSIGNED dividend by an n-bit UNSIGNED divisor, producing an
n-bit quotient and an n-bit remainder. Signed division needs an
additional, separately-taught convention (which quadrant rounds toward
zero, what a negative remainder even means) that real textbooks usually
introduce as a distinct topic layered on top of unsigned division
hardware - Arc 8 intentionally stops at the unsigned hardware itself
(see CAX-8.4's own text), so a learner is never asked to guess what a
negative remainder means: in this arc, there isn't one. The invariant
taught and enforced everywhere:

    dividend == divisor * quotient + remainder
    0 <= remainder < divisor   (whenever divisor > 0)

DIVIDE-BY-ZERO is a real, detected control-level condition (`error:
"divide_by_zero"` on the returned trace), never a silent wraparound or a
Python exception - the caller always gets a well-formed trace it can
render.

FAULT INJECTION lives in the LAB COMPONENT files that consume this
model, never here - this module contains ONLY correct reference
implementations, exactly like Arc 7's cache_model.py, so a "faulty"
trace can always be compared against a genuinely correct one computed by
the exact same functions.
"""

from __future__ import annotations

from typing import Any


# --- Bit-level helpers ---------------------------------------------------


def mask(width: int) -> int:
    return (1 << width) - 1


def to_unsigned(value: int, width: int) -> int:
    return value & mask(width)


def to_signed(value: int, width: int) -> int:
    value = value & mask(width)
    if value >= (1 << (width - 1)):
        value -= 1 << width
    return value


def bits(value: int, width: int) -> str:
    """Zero-padded binary string of `value` (already reduced to `width` bits)."""
    return format(to_unsigned(value, width), f"0{width}b")


# --- Multiplication: unsigned shift-and-add ------------------------------


def simulate_shift_add(multiplicand: int, multiplier: int, width: int = 8) -> dict[str, Any]:
    """Unsigned shift-and-add multiplication ("Multiplication Hardware
    Version 1"): a 2*width-bit Multiplicand register that shifts LEFT
    each cycle, a width-bit Multiplier register that shifts RIGHT each
    cycle (equivalently: inspect its bit 0 before shifting), and a
    2*width-bit accumulator (Product) that adds in the (shifted)
    multiplicand whenever the multiplier's current low bit is 1.
    """
    n = width
    if not (0 <= multiplicand < (1 << n)) or not (0 <= multiplier < (1 << n)):
        raise ValueError(f"operands must be {n}-bit unsigned values (0..{(1 << n) - 1})")

    m_reg = to_unsigned(multiplicand, 2 * n)
    q_reg = multiplier
    acc = 0
    states: list[dict[str, Any]] = []

    for i in range(n):
        current_bit = q_reg & 1
        acc_before = acc
        added = current_bit == 1
        if added:
            acc = to_unsigned(acc + m_reg, 2 * n)
        states.append({
            "iteration": i + 1,
            "multiplicand_shifted": m_reg,
            "multiplicand_shifted_bits": bits(m_reg, 2 * n),
            "multiplier_bit": current_bit,
            "added": added,
            "accumulator_before": acc_before,
            "accumulator_before_bits": bits(acc_before, 2 * n),
            "accumulator_after": acc,
            "accumulator_after_bits": bits(acc, 2 * n),
            "description": (
                f"Bit {i}: multiplier bit = {current_bit} -> "
                + ("add the shifted multiplicand" if added else "no addition")
            ),
        })
        m_reg = to_unsigned(m_reg << 1, 2 * n)
        q_reg = q_reg >> 1

    product = acc
    reference = multiplicand * multiplier
    return {
        "algorithm": "shift_add",
        "width": n,
        "signed": False,
        "inputs": {"multiplicand": multiplicand, "multiplier": multiplier},
        "states": states,
        "result": {"product": product, "product_bits": bits(product, 2 * n)},
        "reference_result": reference,
        "verified": product == reference,
        "cycle_count": n,
        "error": None,
    }


# --- Multiplication: signed Booth recoding -------------------------------


def simulate_booth(multiplicand: int, multiplier: int, width: int = 8) -> dict[str, Any]:
    """Signed (two's-complement) Booth multiplication using the classic
    A/Q/Q-1 registers: at each step, the pair (Q0, Q-1) selects add-M,
    subtract-M, or no-operation; then (A, Q, Q-1) is shifted right
    together as one arithmetic-shifted unit (sign bit of A preserved and
    carried into Q, old Q0 becomes the new Q-1).

    The A register is kept at width+1 bits internally (one guard bit
    beyond the operand width) - genuinely necessary, not decorative: at
    the extreme multiplicand M = -2^(width-1) (the one n-bit two's-
    complement value with no positive counterpart), the very first
    "subtract M" step produces a true intermediate value of +2^(width-1),
    which does not fit in a plain width-bit signed register at all. A
    width-bit A would silently misinterpret that bit pattern as negative
    and corrupt the sign for the rest of the algorithm; a (width+1)-bit A
    represents it exactly, and the final product is still recovered
    correctly. This is verified by the exhaustive width=4 property test
    covering every representable multiplicand, including this one.
    """
    n = width
    lo, hi = -(1 << (n - 1)), (1 << (n - 1)) - 1
    if not (lo <= multiplicand <= hi) or not (lo <= multiplier <= hi):
        raise ValueError(f"operands must fit in {n}-bit signed range ({lo}..{hi})")

    m_ext = to_unsigned(multiplicand, n + 1)  # sign-extended into the guard-bit width
    a = 0  # (n+1)-bit accumulator
    q = to_unsigned(multiplier, n)
    q_minus_1 = 0
    states: list[dict[str, Any]] = []

    for i in range(n):
        q0 = q & 1
        pair = (q0, q_minus_1)
        if pair == (0, 1):
            action = "add M"
            a = to_unsigned(a + m_ext, n + 1)
        elif pair == (1, 0):
            action = "subtract M"
            a = to_unsigned(a - m_ext, n + 1)
        else:
            action = "no operation"
        a_before_shift = a
        # Arithmetic-shift the combined (A, Q, Q-1) register right by one bit.
        new_q_minus_1 = q & 1
        new_q = to_unsigned((q >> 1) | ((a & 1) << (n - 1)), n)
        new_a = to_unsigned(to_signed(a, n + 1) >> 1, n + 1)
        states.append({
            "iteration": i + 1,
            "q0": q0,
            "q_minus_1": q_minus_1,
            "action": action,
            "a_before": to_unsigned(a_before_shift, n),  # low n bits, for a display consistent with the other n-bit registers
            "a_before_bits": bits(a_before_shift, n + 1),
            "a_after_shift": to_unsigned(new_a, n),
            "a_after_shift_bits": bits(new_a, n + 1),
            "q_after_shift_bits": bits(new_q, n),
            "next_q_minus_1": new_q_minus_1,
            "description": f"Q0Q-1={q0}{q_minus_1} -> {action}, then arithmetic-shift (A,Q,Q-1) right",
        })
        a, q, q_minus_1 = new_a, new_q, new_q_minus_1

    product_bits = to_unsigned((a << n) | q, 2 * n)
    product = to_signed(product_bits, 2 * n)
    reference = multiplicand * multiplier
    return {
        "algorithm": "booth",
        "width": n,
        "signed": True,
        "inputs": {"multiplicand": multiplicand, "multiplier": multiplier},
        "states": states,
        "result": {"product": product, "product_bits": bits(product_bits, 2 * n)},
        "reference_result": reference,
        "verified": product == reference,
        "cycle_count": n,
        "error": None,
    }


# --- Division: restoring --------------------------------------------------


def simulate_restoring_division(dividend: int, divisor: int, width: int = 8) -> dict[str, Any]:
    """Unsigned restoring division. Each cycle: shift the next dividend
    bit into the remainder, unconditionally try `remainder - divisor`;
    if the trial is non-negative it's kept (quotient bit 1); if it went
    negative, the trial is discarded and the remainder RESTORED to its
    pre-trial value (quotient bit 0) - the trial subtraction is always
    genuinely performed and genuinely shown, never skipped.
    """
    n = width
    if divisor == 0:
        return {
            "algorithm": "restoring_division", "width": n, "signed": False,
            "inputs": {"dividend": dividend, "divisor": divisor},
            "states": [], "result": None, "reference_result": None,
            "verified": False, "cycle_count": 0, "error": "divide_by_zero",
        }
    if not (0 <= dividend < (1 << n)) or not (0 <= divisor < (1 << n)):
        raise ValueError(f"operands must be {n}-bit unsigned values (0..{(1 << n) - 1})")

    remainder = 0
    quotient_bits: list[int] = []
    states: list[dict[str, Any]] = []

    for i in range(n):
        next_bit = (dividend >> (n - 1 - i)) & 1
        remainder_before_trial = remainder * 2 + next_bit
        trial = remainder_before_trial - divisor
        valid = trial >= 0
        if valid:
            remainder = trial
            qbit = 1
        else:
            remainder = remainder_before_trial  # restore: revert to the pre-trial value
            qbit = 0
        quotient_bits.append(qbit)
        states.append({
            "iteration": i + 1,
            "partial_remainder_before_trial": remainder_before_trial,
            "partial_remainder_before_trial_bits": bits(remainder_before_trial, n + 1),
            "divisor_bits": bits(divisor, n + 1),
            "trial_result": trial,
            "valid": valid,
            "restored": not valid,
            "remainder_after": remainder,
            "quotient_bit": qbit,
            "description": (
                f"Trial {remainder_before_trial} - {divisor} = {trial}: "
                + (f"valid (>=0) -> quotient bit 1" if valid else "negative -> RESTORE, quotient bit 0")
            ),
        })

    quotient = int("".join(str(b) for b in quotient_bits), 2) if quotient_bits else 0
    verified = dividend == divisor * quotient + remainder and 0 <= remainder < divisor
    return {
        "algorithm": "restoring_division", "width": n, "signed": False,
        "inputs": {"dividend": dividend, "divisor": divisor},
        "states": states,
        "result": {"quotient": quotient, "remainder": remainder},
        "reference_result": {"quotient": dividend // divisor, "remainder": dividend % divisor},
        "verified": verified,
        "cycle_count": n,
        "error": None,
    }


# --- Division: non-restoring ----------------------------------------------


def simulate_non_restoring_division(dividend: int, divisor: int, width: int = 8) -> dict[str, Any]:
    """Unsigned non-restoring division. Each cycle: shift the next
    dividend bit in, then - based on the CURRENT sign of the running
    remainder - either subtract or add the divisor (never both, and
    never a discarded/undone trial): if the remainder was non-negative,
    subtract; if it was negative, add. The quotient bit is 1 whenever
    the remainder ends that step non-negative, 0 otherwise. After the
    last cycle, if the remainder is still negative, ONE final correction
    (add the divisor back) restores it to the valid 0 <= r < divisor
    range - this is the "work that disappeared" relative to restoring
    division: no per-iteration restore, just one possible correction at
    the very end.
    """
    n = width
    if divisor == 0:
        return {
            "algorithm": "non_restoring_division", "width": n, "signed": False,
            "inputs": {"dividend": dividend, "divisor": divisor},
            "states": [], "result": None, "reference_result": None,
            "verified": False, "cycle_count": 0, "error": "divide_by_zero",
        }
    if not (0 <= dividend < (1 << n)) or not (0 <= divisor < (1 << n)):
        raise ValueError(f"operands must be {n}-bit unsigned values (0..{(1 << n) - 1})")

    remainder = 0
    quotient_bits: list[int] = []
    states: list[dict[str, Any]] = []

    for i in range(n):
        next_bit = (dividend >> (n - 1 - i)) & 1
        remainder = remainder * 2 + next_bit
        if remainder >= 0:
            operation = "subtract"
            remainder = remainder - divisor
        else:
            operation = "add"
            remainder = remainder + divisor
        qbit = 1 if remainder >= 0 else 0
        quotient_bits.append(qbit)
        states.append({
            "iteration": i + 1,
            "operation": operation,
            "remainder_after": remainder,
            "quotient_bit": qbit,
            "description": (
                f"Previous remainder was {'non-negative' if operation == 'subtract' else 'negative'} "
                f"-> {operation} the divisor -> remainder = {remainder} -> quotient bit {qbit}"
            ),
        })

    final_correction_applied = remainder < 0
    if final_correction_applied:
        remainder += divisor

    quotient = int("".join(str(b) for b in quotient_bits), 2) if quotient_bits else 0
    verified = dividend == divisor * quotient + remainder and 0 <= remainder < divisor
    return {
        "algorithm": "non_restoring_division", "width": n, "signed": False,
        "inputs": {"dividend": dividend, "divisor": divisor},
        "states": states,
        "final_correction_applied": final_correction_applied,
        "result": {"quotient": quotient, "remainder": remainder},
        "reference_result": {"quotient": dividend // divisor, "remainder": dividend % divisor},
        "verified": verified,
        "cycle_count": n,
        "error": None,
    }


# --- Shared verification helpers ------------------------------------------


def verify_multiplication(multiplicand: int, multiplier: int, product: int) -> bool:
    return product == multiplicand * multiplier


def verify_division(dividend: int, divisor: int, quotient: int, remainder: int) -> bool:
    if divisor == 0:
        return False
    return dividend == divisor * quotient + remainder and 0 <= remainder < divisor
