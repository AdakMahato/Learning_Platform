"""IEEE 754 Encoder/Decoder: every field of a single-precision encode or
decode shown simultaneously, never collapsed behind a hidden "show details"
control - the derivation IS the content here.

    Arc 1 Experiences 8-9 / Sandbox
          v
    components.computer_architecture.bits_model - pure derivation
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking, numeric_predict
from components.computer_architecture.bits_model import (
    ieee754_decode, ieee754_encode, ieee754_encode_double, ieee754_hex_to_bits,
    ieee754_magnitude_compare, ieee754_struct_hex, ieee754_struct_hex_double, normalize_binary,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "encode")
    renderer = {
        "normalize": _render_normalize,
        "encode": _render_encode,
        "decode": _render_decode,
        "predict_encode": _render_predict_encode,
        "encode_double": _render_encode_double,
        "bias_compare": _render_bias_compare,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown ieee754_encoder_decoder mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, "ieee754")


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, "ieee754")


def _render_fields(enc: dict[str, Any], value: float) -> None:
    """One coherent, sequential derivation - given -> binary/normalize ->
    exponent/bias -> fraction field -> assembled result - broken into
    small labeled steps instead of one undifferentiated code block, so
    the learner can see which line answers which question at a glance.
    Nothing here is removed relative to the single-block version; it is
    the same content, given visual structure.
    """
    st.markdown("**Step 1 — Given, and sign**")
    st.code(f"Decimal: {value}\nSign: {enc['sign']}  ({'negative' if enc['sign'] else 'positive'})", language=None)

    st.markdown("**Step 2 — Binary form, then normalized**")
    st.code(
        f"Integer part (binary): {enc['int_bits']}\n"
        f"Fraction part (binary, before rounding): {enc['frac_bits']}\n"
        f"Normalized: 1.{enc['significand_bits']} x 2^{enc['true_exponent']}",
        language=None,
    )

    st.markdown("**Step 3 — Exponent, biased for storage**")
    st.code(
        f"True exponent: {enc['true_exponent']}\n"
        f"Stored (biased) exponent: {enc['true_exponent']} + 127 = {enc['stored_exponent']} = {enc['exponent_field']}",
        language=None,
    )

    st.markdown("**Step 4 — Fraction field (23 bits, padded)**")
    st.code(enc["fraction_field"], language=None)

    st.markdown("**Step 5 — Assembled**")
    st.code(f"Full 32 bits: {enc['sign']} {enc['exponent_field']} {enc['fraction_field']}\nGrouped in nibbles: {' '.join(enc['nibbles'])}", language=None)

    st.success(f"**Hexadecimal: {enc['hex']}**")


def _render_normalize(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 📐 Binary Scientific Notation")
    key = f"ieee754_{instance_id}_norm"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Normalize this binary number into 1.significand x 2^exponent form yourself, then check.",
            why="This is the exact same idea as decimal scientific notation (6.022 x 10^23) - just base two, and it's the direct ancestor of every field IEEE 754 will use.",
        )
    st.session_state[key] = True

    int_bits = config.get("int_bits", "1101")
    frac_bits = config.get("frac_bits", "011")
    st.markdown(f"**Value: `{int_bits}.{frac_bits}₂`**")

    norm = normalize_binary(int_bits, frac_bits)
    combined = int_bits + frac_bits
    point_pos = len(int_bits)
    first_one = combined.find("1")
    shift = point_pos - first_one - 1

    if st.button("Normalize it", key=f"{key}_go"):
        st.session_state[f"{key}_done"] = True

    if st.session_state.get(f"{key}_done"):
        # Clicking "Normalize it" is the required interaction - the raw
        # value rendering on its own is not.
        _mark(instance_id)

        st.code(
            f"Combined bits (no point): {combined}\n"
            f"Leading 1 found at position {first_one} (counting from the left, 0-indexed)\n"
            f"Point needs to move {shift} position(s) to sit right after that leading 1\n\n"
            f"Normalized: 1.{norm['significand']} x 2^{norm['exponent']}",
            language=None,
        )
        st.success(f"Exponent = {norm['exponent']}, significand (after the leading 1) = {norm['significand']}")


def _render_encode(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧮 IEEE 754 Encoder")
    key = f"ieee754_{instance_id}_enc"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Enter a decimal value and watch every field of its IEEE 754 single-precision encoding derived, in order.",
            why="Sign, exponent, and significand aren't a black box - each one comes directly from the normalized binary form you already built.",
        )
    st.session_state[key] = True

    default_value = float(config.get("value", 13.375))
    value = st.number_input(
        "Decimal value", value=default_value, step=0.125, format="%.6f", key=f"{key}_val",
        on_change=interaction_tracking.make_touch_callback(f"{key}_val"),
    )
    enc = ieee754_encode(value)
    _render_fields(enc, value)

    if config.get("show_struct_check", True):
        with st.expander("🔵 Confirm against a real system"):
            st.code(f"struct.pack('>f', {value}).hex()  ->  {ieee754_struct_hex(value)}", language="python")
            match = ieee754_struct_hex(value).upper() == enc["hex"].upper()
            st.success("Matches the hand derivation above.") if match else st.warning("Differs slightly - real hardware rounding can differ in the last bit for values that don't encode exactly.")

    # Changing the decimal value away from its starting default is the
    # required interaction - the default value's own derivation
    # rendering is not, by itself, evidence the learner tried anything.
    if interaction_tracking.was_touched(f"{key}_val"):
        _mark(instance_id)


def _render_decode(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🔎 IEEE 754 Decoder")
    key = f"ieee754_{instance_id}_dec"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Enter a 32-bit IEEE 754 hex value and watch it decoded back into a decimal number, field by field.",
            why="Decoding is encoding, run in reverse - every field means exactly what it meant going forward.",
        )
    st.session_state[key] = True

    default_hex = config.get("hex", "41560000")
    hex_input = st.text_input(
        "Hex value (8 digits)", value=default_hex, key=f"{key}_hex",
        on_change=interaction_tracking.make_touch_callback(f"{key}_hex"),
    )
    try:
        bits = ieee754_hex_to_bits(hex_input.strip().lstrip("0x").lstrip("0X") or "0")
        dec = ieee754_decode(bits)
        st.code(
            f"Bits: {dec['sign_bit']} {dec['exponent_field']} {dec['fraction_field']}\n"
            f"Sign: {dec['sign_bit']}  ({'negative' if dec['sign_bit'] == '1' else 'positive'})\n"
            f"Stored exponent: {dec['exponent_field']} = {dec['stored_exponent']}\n"
            f"Unbias: {dec['stored_exponent']} - 127 = {dec['true_exponent']}\n"
            f"Significand: 1.{dec['fraction_field']} = {dec['significand']}\n"
            f"Reconstruct: {dec['significand']} x 2^{dec['true_exponent']} = {dec['value']}",
            language=None,
        )
        st.success(f"**Decoded value: {dec['value']}**")
    except ValueError:
        st.error("Enter a valid hexadecimal value.")

    # Changing the hex value away from its starting default is the
    # required interaction here.
    if interaction_tracking.was_touched(f"{key}_hex"):
        _mark(instance_id)


def _render_predict_encode(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### ✍️ Try It Yourself")
    key = f"ieee754_{instance_id}_predict"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Work out this value's full IEEE 754 encoding yourself before checking.",
            why="Watching the encoder once isn't the same as producing every field yourself.",
        )
    st.session_state[key] = True

    value = config.get("value", -6.5)
    enc = ieee754_encode(value)
    submitted = numeric_predict.render_predict_first(
        key=f"{key}_np",
        given=[("Decimal value", str(value))],
        ask="What are the sign bit, the biased (stored) exponent, the 23-bit fraction field, and the final hex value?",
        fields=[
            {"label": "Sign bit", "field_key": "sign", "correct": str(enc["sign"]), "kind": "text"},
            {"label": "Stored (biased) exponent", "field_key": "exp", "correct": enc["stored_exponent"]},
            {"label": "Fraction field (23 bits)", "field_key": "frac", "correct": enc["fraction_field"], "kind": "text"},
            {"label": "Final hex value", "field_key": "hex", "correct": enc["hex"], "kind": "text"},
        ],
        hints=[
            f"First convert {value} to binary and normalize it into 1.significand x 2^exponent form.",
            "Stored exponent = true exponent + 127. The fraction field is the significand's bits after the leading 1, padded with zeros to 23 bits.",
        ],
        formula="sign(1) + (true_exponent + 127)(8) + fraction(23)",
        derivation=[f"{k}: {v}" for k, v in [
            ("Sign", enc["sign"]), ("Normalized", f"1.{enc['significand_bits']} x 2^{enc['true_exponent']}"),
            ("Stored exponent", f"{enc['true_exponent']} + 127 = {enc['stored_exponent']} = {enc['exponent_field']}"),
            ("Fraction field", enc["fraction_field"]), ("Full bits", f"{enc['sign']} {enc['exponent_field']} {enc['fraction_field']}"),
            ("Hex", enc["hex"]),
        ]],
        result_line=enc["hex"],
        interpretation="Every field here follows directly from the normalized binary form - nothing here is a memorized layout.",
    )
    if submitted:
        # A genuinely submitted (non-blank, checked) prediction is the
        # required interaction here.
        _mark(instance_id)
        guidance_panel.render_next_step("Try encoding one more value completely on your own, with no hints.")


def _render_encode_double(instance_id: str, config: dict[str, Any]) -> None:
    """Double-precision (64-bit) encode - same derivation as `_render_encode`,
    only the field widths and bias differ (11 exponent bits, bias 1023, 52
    fraction bits). Added for Experience 1.11 so "double precision widens
    the fields" is a genuine worked calculation, not an assertion."""
    st.markdown("#### 🧮 IEEE 754 Encoder — Double Precision (64-bit)")
    key = f"ieee754_{instance_id}_encd"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Encode this same kind of value again - but this time into the 64-bit double-precision layout - and watch every field derived, in order.",
            why="The mechanism is identical to single precision. Only three numbers change: 8 exponent bits become 11, bias 127 becomes 1023, and 23 fraction bits become 52.",
        )
    st.session_state[key] = True

    default_value = float(config.get("value", 13.375))
    value = st.number_input(
        "Decimal value", value=default_value, step=0.125, format="%.6f", key=f"{key}_val",
        on_change=interaction_tracking.make_touch_callback(f"{key}_val"),
    )
    enc = ieee754_encode_double(value)

    st.markdown("**Step 1 — Given, and sign**")
    st.code(f"Decimal: {value}\nSign: {enc['sign']}  ({'negative' if enc['sign'] else 'positive'})", language=None)

    st.markdown("**Step 2 — Binary form, then normalized**")
    st.code(
        f"Integer part (binary): {enc['int_bits']}\n"
        f"Fraction part (binary, before rounding): {enc['frac_bits']}\n"
        f"Normalized: 1.{enc['significand_bits']} x 2^{enc['true_exponent']}",
        language=None,
    )

    st.markdown("**Step 3 — Exponent, biased for storage (11 bits, bias 1023 - not 127)**")
    st.code(
        f"True exponent: {enc['true_exponent']}\n"
        f"Stored (biased) exponent: {enc['true_exponent']} + 1023 = {enc['stored_exponent']} = {enc['exponent_field']}",
        language=None,
    )

    st.markdown("**Step 4 — Fraction field (52 bits, padded - not 23)**")
    st.code(enc["fraction_field"], language=None)

    st.markdown("**Step 5 — Assembled (64 bits total, not 32)**")
    st.code(
        f"Full 64 bits: {enc['sign']} {enc['exponent_field']} {enc['fraction_field']}\n"
        f"Grouped in nibbles: {' '.join(enc['nibbles'])}",
        language=None,
    )
    st.success(f"**Hexadecimal (16 digits): {enc['hex']}**")

    with st.expander("🔵 Confirm against a real system"):
        st.code(f"struct.pack('>d', {value}).hex()  ->  {ieee754_struct_hex_double(value)}", language="python")
        match = ieee754_struct_hex_double(value).upper() == enc["hex"].upper()
        st.success("Matches the hand derivation above.") if match else st.warning("Differs slightly - real hardware rounding can differ in the last bit for values that don't encode exactly.")

    st.info(
        f"Compare field counts directly: single precision used {8} exponent bits and {23} fraction "
        f"bits in 32 total; this used {11} exponent bits and {52} fraction bits in 64 total. Wider "
        f"fields, same mechanism - roughly 16 decimal digits of precision instead of about 7."
    )

    if interaction_tracking.was_touched(f"{key}_val"):
        _mark(instance_id)


def _render_bias_compare(instance_id: str, config: dict[str, Any]) -> None:
    """Bonus step for Experience 1.9 (audited expansion): compares two
    IEEE-754-encoded, non-negative magnitudes two ways - a plain unsigned
    integer comparison of the raw bit pattern, and the real decoded
    values - and shows they always agree. This is the concrete payoff of
    the bias convention already introduced: it exists specifically so
    magnitude ordering works via unsigned comparison, without first
    extracting sign/exponent/significand."""
    st.markdown("#### ⚖️ Why Bias Was Worth It: Comparing Two Magnitudes")
    key = f"ieee754_{instance_id}_bias_cmp"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Two positive values are encoded below. Predict which one is larger using ONLY a plain unsigned "
            "comparison of their raw bit patterns - no decoding allowed - then check your prediction against "
            "what the values actually decode to.",
            why="This is the entire reason the exponent field is stored biased rather than in two's complement: "
                "a larger stored (biased) exponent field, read as a plain unsigned number, always means a larger "
                "magnitude - so whole-pattern unsigned comparison can be used directly on the raw bits.",
        )
    st.session_state[key] = True

    value_a = float(config.get("value_a", 12.5))
    value_b = float(config.get("value_b", 96.0))
    hex_a = ieee754_encode(value_a)["hex"]
    hex_b = ieee754_encode(value_b)["hex"]
    cmp = ieee754_magnitude_compare(hex_a, hex_b)

    st.code(f"A = {value_a}  ->  encoded as {hex_a}\nB = {value_b}  ->  encoded as {hex_b}", language=None)

    predict_key = f"{key}_predict"
    choice = st.radio(
        "Using ONLY an unsigned comparison of the raw 32-bit patterns above (not decoding), which is larger?",
        options=["A is larger", "B is larger"], index=None, key=predict_key,
    )

    if choice is not None:
        if st.button("Reveal", key=f"{key}_reveal"):
            st.session_state[f"{key}_revealed"] = True

    if st.session_state.get(f"{key}_revealed"):
        predicted_a_bigger = choice == "A is larger"
        st.code(
            f"Raw bits, read as plain unsigned integers:\n"
            f"  A: {cmp['bits_a']} = {cmp['raw_a']}\n"
            f"  B: {cmp['bits_b']} = {cmp['raw_b']}\n"
            f"  Unsigned comparison says: {'A is larger' if cmp['raw_says_a_bigger'] else 'B is larger'}\n\n"
            f"Decoded real values:\n"
            f"  A = {cmp['value_a']}\n"
            f"  B = {cmp['value_b']}\n"
            f"  Real comparison says: {'A is larger' if cmp['real_says_a_bigger'] else 'B is larger'}",
            language=None,
        )
        if cmp["agree"]:
            st.success(
                "They agree - the unsigned bit-pattern comparison gave the same answer as decoding both "
                "values in full. That agreement isn't a coincidence for this one pair; it's guaranteed by "
                "the biased-exponent layout for any two non-negative IEEE 754 values."
            )
        else:
            st.warning("These particular values didn't agree - try a different pair via the config to see the general case.")

        if predicted_a_bigger == cmp["raw_says_a_bigger"]:
            st.success("Your prediction matched the unsigned comparison.")
        else:
            st.info("Your prediction didn't match - re-read the raw bit patterns above; the comparison is on the whole pattern, left to right, exactly like comparing plain unsigned binary numbers.")

        _mark(instance_id)
