"""Pure representation logic for the Computer Architecture course, Arc 1.

No Streamlit here - every function is a plain, independently testable
calculation, exactly the pattern components.computer_networks.subnet_calculator
and components.computer_networks.transport_model already establish for this
platform. The six Arc 1 visualization engines (bit_playground.py,
hex_binary_lens.py, twos_complement_builder.py, overflow_explorer.py,
ieee754_encoder_decoder.py, precision_explorer.py) all import from here and
own no arithmetic of their own.
"""

from __future__ import annotations

import struct
from typing import Any

# --- Binary / hex / positional notation --------------------------------


def to_binary(value: int, width: int) -> str:
    """Unsigned binary representation of `value`, zero-padded to `width` bits."""
    return format(value & ((1 << width) - 1), f"0{width}b")


def binary_to_decimal(bits: str) -> int:
    """Plain positional-notation value of a binary string (unsigned)."""
    return int(bits, 2)


def to_hex(bits: str) -> str:
    """Hex digits for a binary string, grouped in fours from the right,
    matching how a real byte is actually grouped."""
    return format(int(bits, 2), f"0{(len(bits) + 3) // 4}X")


def hex_to_binary(hex_digits: str, width: int) -> str:
    return format(int(hex_digits, 16), f"0{width}b")


def nibble_groups(bits: str) -> list[str]:
    """Split a bit string into 4-bit groups from the right, left-padding
    the leftmost group if the width isn't a multiple of 4 - the real
    grouping rule a hex digit is read by."""
    pad = (-len(bits)) % 4
    padded = "0" * pad + bits
    return [padded[i:i + 4] for i in range(0, len(padded), 4)]


# --- Fixed width / unsigned range ---------------------------------------


def unsigned_range(width: int) -> tuple[int, int]:
    """0 to 2^width - 1."""
    return 0, (1 << width) - 1


def signed_range(width: int) -> tuple[int, int]:
    """-2^(width-1) to 2^(width-1) - 1 (two's complement)."""
    return -(1 << (width - 1)), (1 << (width - 1)) - 1


# --- Sign-magnitude (Experience 4's deliberately-flawed first attempt) ---


def sign_magnitude_encode(value: int, width: int) -> str:
    """Sign bit + magnitude in the remaining (width-1) bits. Exists only to
    let the learner build it and watch it fail - never used elsewhere."""
    magnitude_bits = width - 1
    sign = "1" if value < 0 else "0"
    magnitude = format(abs(value), f"0{magnitude_bits}b")
    return sign + magnitude


def sign_magnitude_naive_add(a_bits: str, b_bits: str) -> str:
    """Ordinary unsigned binary addition applied directly to two
    sign-magnitude patterns, exactly as naive hardware with no special
    case would do it - this is deliberately "wrong" for demonstration."""
    width = len(a_bits)
    total = (int(a_bits, 2) + int(b_bits, 2)) & ((1 << width) - 1)
    return format(total, f"0{width}b")


# --- Two's complement -----------------------------------------------------


def twos_complement_of_positive(value: int, width: int) -> dict[str, str]:
    """Full invert-and-add-one derivation of -value from +value, every
    intermediate state exposed."""
    original = to_binary(value, width)
    inverted = "".join("1" if b == "0" else "0" for b in original)
    incremented = to_binary((int(inverted, 2) + 1) & ((1 << width) - 1), width)
    return {"original": original, "inverted": inverted, "result": incremented}


def twos_complement_to_signed_int(bits: str) -> int:
    """Interpret a two's-complement bit string as its signed integer value."""
    width = len(bits)
    unsigned = int(bits, 2)
    if bits[0] == "1":
        return unsigned - (1 << width)
    return unsigned


def signed_int_to_twos_complement(value: int, width: int) -> str:
    return format(value & ((1 << width) - 1), f"0{width}b")


def twos_complement_add(a_bits: str, b_bits: str) -> dict[str, Any]:
    """Ordinary binary addition of two same-width two's-complement
    patterns, keeping the carry-out visible and separate from the
    truncated n-bit result - carry-out is NOT the overflow test (Exp. 6
    teaches the real one)."""
    width = len(a_bits)
    raw_sum = int(a_bits, 2) + int(b_bits, 2)
    truncated = raw_sum & ((1 << width) - 1)
    carry_out = raw_sum >> width
    return {
        "raw_sum_bits": format(raw_sum, f"0{width + 1}b"),
        "carry_out": carry_out,
        "result_bits": format(truncated, f"0{width}b"),
        "result_value": twos_complement_to_signed_int(format(truncated, f"0{width}b")),
    }


def sign_extend(bits: str, new_width: int) -> str:
    """Replicate the sign bit into every new upper position - zero-fill
    would silently change a negative value's sign."""
    sign = bits[0]
    return sign * (new_width - len(bits)) + bits


# --- Overflow ---------------------------------------------------------


def signed_overflow(a_bits: str, b_bits: str) -> dict[str, Any]:
    """The real signed-overflow test: same-sign operands producing an
    opposite-sign result. Deliberately independent of carry-out."""
    add = twos_complement_add(a_bits, b_bits)
    a_sign, b_sign, result_sign = a_bits[0], b_bits[0], add["result_bits"][0]
    overflow = (a_sign == b_sign) and (result_sign != a_sign)
    true_result = twos_complement_to_signed_int(a_bits) + twos_complement_to_signed_int(b_bits)
    return {**add, "overflow": overflow, "true_mathematical_result": true_result}


def truncate(bits: str, new_width: int) -> str:
    """Deliberately narrow a bit pattern by discarding high bits - no
    arithmetic involved, and a genuinely different phenomenon from overflow."""
    return bits[-new_width:]


# --- Binary fractions ---------------------------------------------------


def binary_fraction_to_decimal(fraction_bits: str) -> float:
    """Sum of bit * 2^-position for a fractional bit string (no leading '0.')."""
    return sum(int(b) * (2 ** -(i + 1)) for i, b in enumerate(fraction_bits))


def terminates_in_binary(numerator: int, denominator: int) -> bool:
    """A reduced fraction terminates in binary iff its denominator's only
    prime factor is 2."""
    from math import gcd
    g = gcd(numerator, denominator)
    d = denominator // g
    while d % 2 == 0:
        d //= 2
    return d == 1


# --- Binary scientific notation / normalization -------------------------


def normalize_binary(int_part_bits: str, frac_part_bits: str) -> dict[str, Any]:
    """Normalize `int_part.frac_part` (both already binary strings) into
    1.significand x 2^exponent form, counting the actual point shift."""
    combined = int_part_bits + frac_part_bits
    point_pos = len(int_part_bits)  # position of the point in `combined`
    first_one = combined.find("1")
    if first_one == -1:
        return {"significand": "0", "exponent": 0}
    exponent = point_pos - first_one - 1
    significand_bits = combined[first_one + 1:]
    return {"exponent": exponent, "significand": significand_bits or "0"}


# --- IEEE 754 single precision ------------------------------------------

EXPONENT_BIAS = 127
EXPONENT_BITS = 8
FRACTION_BITS = 23


def ieee754_encode(value: float) -> dict[str, Any]:
    """Full field-by-field single-precision encode, every intermediate
    value exposed.

    The illustrative repeated-multiply-by-2 fraction expansion
    (`frac_bits`, explicitly labeled "before rounding") is shown in full
    to teach the actual algorithm - but the FINAL stored fields (exponent,
    significand, fraction field, hex) are derived from the real, correctly
    *rounded* 32-bit pattern (round-to-nearest-even, exactly what IEEE 754
    and every real system actually do), not from hand-truncating the
    illustrative expansion. Simple truncation silently disagrees with real
    hardware for any value whose binary expansion doesn't terminate within
    23 bits (e.g. 0.1) - correctness here matters directly for Experience
    1.10's own claim that these numbers are real, not fabricated.
    """
    sign = 1 if value < 0 else 0
    magnitude = abs(value)
    int_part = int(magnitude)
    frac_part = magnitude - int_part
    int_bits = to_binary(int_part, max(1, int_part.bit_length())) if int_part else "0"

    frac_bits = ""
    remaining = frac_part
    for _ in range(FRACTION_BITS + 8):  # extra bits, purely illustrative of the method
        remaining *= 2
        bit = int(remaining)
        frac_bits += str(bit)
        remaining -= bit
        if remaining == 0:
            break

    # Authoritative fields: the real, correctly-rounded 32-bit pattern.
    real_bits = format(struct.unpack(">I", struct.pack(">f", value))[0], "032b")
    exponent_field = real_bits[1:9]
    fraction_field = real_bits[9:32]
    stored_exponent = int(exponent_field, 2)
    true_exponent = stored_exponent - EXPONENT_BIAS
    significand_bits = fraction_field.rstrip("0") or "0"

    full_bits = real_bits
    hex_value = format(int(full_bits, 2), "08X")

    return {
        "sign": sign,
        "int_bits": int_bits,
        "frac_bits": frac_bits,
        "true_exponent": true_exponent,
        "stored_exponent": stored_exponent,
        "exponent_field": exponent_field,
        "significand_bits": significand_bits,
        "fraction_field": fraction_field,
        "full_bits": full_bits,
        "nibbles": nibble_groups(full_bits),
        "hex": f"0x{hex_value}",
    }


def ieee754_decode(bits: str) -> dict[str, Any]:
    """Full field-by-field single-precision decode of a 32-bit string."""
    sign_bit = bits[0]
    exponent_field = bits[1:9]
    fraction_field = bits[9:32]
    stored_exponent = int(exponent_field, 2)
    true_exponent = stored_exponent - EXPONENT_BIAS
    significand = 1 + binary_fraction_to_decimal(fraction_field)
    value = significand * (2 ** true_exponent)
    if sign_bit == "1":
        value = -value
    return {
        "sign_bit": sign_bit,
        "exponent_field": exponent_field,
        "fraction_field": fraction_field,
        "stored_exponent": stored_exponent,
        "true_exponent": true_exponent,
        "significand": significand,
        "value": value,
    }


def ieee754_hex_to_bits(hex_str: str) -> str:
    return format(int(hex_str, 16), "032b")


def ieee754_struct_hex(value: float) -> str:
    """Confirmatory-only: what a real system's struct module produces -
    used to verify the by-hand derivation, never to replace it."""
    return "0x" + struct.pack(">f", value).hex().upper()


# --- 32 vs 64 bit ---------------------------------------------------------


def integer_range_for_width(width: int) -> tuple[int, int]:
    return signed_range(width)


DOUBLE_FRACTION_BITS = 52
DOUBLE_EXPONENT_BITS = 11
DOUBLE_EXPONENT_BIAS = 1023


def ieee754_encode_double(value: float) -> dict[str, Any]:
    """Full field-by-field double-precision (64-bit) encode, same method as
    `ieee754_encode` - only the field widths and bias differ (11 exponent
    bits, bias 1023, 52 fraction bits instead of 8/127/23). Used by
    Experience 1.11 for one genuine double-precision worked calculation,
    so the wider fields are computed, not merely asserted."""
    sign = 1 if value < 0 else 0
    magnitude = abs(value)
    int_part = int(magnitude)
    frac_part = magnitude - int_part
    int_bits = to_binary(int_part, max(1, int_part.bit_length())) if int_part else "0"

    frac_bits = ""
    remaining = frac_part
    for _ in range(DOUBLE_FRACTION_BITS + 8):
        remaining *= 2
        bit = int(remaining)
        frac_bits += str(bit)
        remaining -= bit
        if remaining == 0:
            break

    real_bits = format(struct.unpack(">Q", struct.pack(">d", value))[0], "064b")
    exponent_field = real_bits[1:12]
    fraction_field = real_bits[12:64]
    stored_exponent = int(exponent_field, 2)
    true_exponent = stored_exponent - DOUBLE_EXPONENT_BIAS
    significand_bits = fraction_field.rstrip("0") or "0"

    full_bits = real_bits
    hex_value = format(int(full_bits, 2), "016X")

    return {
        "sign": sign,
        "int_bits": int_bits,
        "frac_bits": frac_bits,
        "true_exponent": true_exponent,
        "stored_exponent": stored_exponent,
        "exponent_field": exponent_field,
        "significand_bits": significand_bits,
        "fraction_field": fraction_field,
        "full_bits": full_bits,
        "nibbles": nibble_groups(full_bits),
        "hex": f"0x{hex_value}",
    }


def ieee754_decode_double(bits: str) -> dict[str, Any]:
    """Full field-by-field double-precision decode of a 64-bit string."""
    sign_bit = bits[0]
    exponent_field = bits[1:12]
    fraction_field = bits[12:64]
    stored_exponent = int(exponent_field, 2)
    true_exponent = stored_exponent - DOUBLE_EXPONENT_BIAS
    significand = 1 + binary_fraction_to_decimal(fraction_field)
    value = significand * (2 ** true_exponent)
    if sign_bit == "1":
        value = -value
    return {
        "sign_bit": sign_bit,
        "exponent_field": exponent_field,
        "fraction_field": fraction_field,
        "stored_exponent": stored_exponent,
        "true_exponent": true_exponent,
        "significand": significand,
        "value": value,
    }


def ieee754_hex_to_bits_double(hex_str: str) -> str:
    return format(int(hex_str, 16), "064b")


def ieee754_struct_hex_double(value: float) -> str:
    """Confirmatory-only, mirrors `ieee754_struct_hex` at double precision."""
    return "0x" + struct.pack(">d", value).hex().upper()


def ieee754_magnitude_compare(hex_a: str, hex_b: str) -> dict[str, Any]:
    """Compares two IEEE 754 single-precision-encoded, non-negative bit
    patterns two ways: as a plain unsigned integer comparison of the raw
    32-bit pattern, and by decoding both to their real values. Used by
    Experience 1.9's bias bonus step to show these always agree - the
    entire reason the exponent field is stored biased rather than in
    two's complement is so this unsigned-bit-pattern comparison works
    without first extracting sign/exponent/significand."""
    bits_a = ieee754_hex_to_bits(hex_a.strip().lstrip("0x").lstrip("0X"))
    bits_b = ieee754_hex_to_bits(hex_b.strip().lstrip("0x").lstrip("0X"))
    raw_a, raw_b = int(bits_a, 2), int(bits_b, 2)
    dec_a, dec_b = ieee754_decode(bits_a), ieee754_decode(bits_b)
    raw_says_a_bigger = raw_a > raw_b
    real_says_a_bigger = dec_a["value"] > dec_b["value"]
    return {
        "bits_a": bits_a, "bits_b": bits_b, "raw_a": raw_a, "raw_b": raw_b,
        "value_a": dec_a["value"], "value_b": dec_b["value"],
        "raw_says_a_bigger": raw_says_a_bigger, "real_says_a_bigger": real_says_a_bigger,
        "agree": raw_says_a_bigger == real_says_a_bigger,
    }
