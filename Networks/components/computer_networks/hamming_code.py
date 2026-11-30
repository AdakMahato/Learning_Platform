"""Hamming code: detection vs. correction, Hamming distance, encode, syndrome, and correction.

    Lab / Sandbox
          v
    components.computer_networks.datalink_model - the shared engine
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel
from components import numeric_predict
from components.computer_networks.datalink_model import (
    hamming_detection_correction_capability, hamming_distance, hamming_encode,
    hamming_parity_bit_count, hamming_syndrome,
)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "detection_vs_correction")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown hamming_code section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("hamming_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("hamming_instances", {})[instance_id] = True


# --- Section 1: Detection vs. Correction --------------------------------


def _render_detection_vs_correction(instance_id: str) -> None:
    st.markdown("#### 🎯 Error Detection vs. Error Correction")
    guidance_panel.render_task_intro(
        "Read through this distinction carefully before Hamming codes make sense.",
        why="Parity and CRC, which you just learned, are both detection-only - Hamming is the first mechanism in this Lab that can actually correct.",
    )
    _mark_interacted(instance_id)

    st.markdown("**Error detection:** *\"I know something is wrong.\"*")
    st.markdown("**Error correction:** *\"I can determine enough information to recover the correct data - without asking for a retransmission.\"*")
    st.table({"Mechanism": ["Parity", "CRC", "Hamming"], "Capability": ["Detection", "Detection", "Detection + correction for defined error patterns"]})

    guidance_panel.render_next_step("Learn the actual measurement Hamming's capability is built on: Hamming distance.")


# --- Section 2: Hamming Distance ------------------------------------------


def _render_hamming_distance(instance_id: str) -> None:
    st.markdown("#### 📏 Hamming Distance")
    key = f"hamming_{instance_id}_distance"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Compare two codewords position by position, genuinely computed.",
            why="Hamming distance measures the number of bit positions that differ - the exact concept every detection/correction capability formula is built on.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    a, b = "101101", "100001"
    result = hamming_distance(a, b)
    st.code(f"{a}\n{b}", language=None)
    for p in result["positions"]:
        st.markdown(f"Position {p['index']}: {'same' if p['same'] else 'different'}")
    st.success(f"**Hamming distance: {result['distance']}**")

    guidance_panel.render_next_step("See what this distance actually determines about detection and correction capability.")


# --- Section 3: Detection / Correction Capability -------------------------


def _render_detection_correction_capability(instance_id: str) -> None:
    st.markdown("#### 🧮 Detection and Correction Capability")
    key = f"hamming_{instance_id}_capability"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Try different minimum Hamming distances and watch detection/correction capability calculated live.",
            why="These aren't arbitrary rules - they're a direct mathematical consequence of the minimum distance between valid codewords.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    d_min = st.slider("Minimum Hamming distance (d_min)", 1, 7, 3, key=f"{key}_dmin")
    result = hamming_detection_correction_capability(d_min)
    st.code(
        f"Detection = d_min - 1 = {d_min} - 1 = {result['detection']} errors\n"
        f"Correction = floor((d_min - 1) / 2) = floor({d_min - 1} / 2) = {result['correction']} error(s)",
        language=None,
    )
    st.caption("These formulas assume the standard bounded-distance decoding model - the exact assumptions behind them matter, not just the numbers.")

    guidance_panel.render_next_step("Build a real Hamming code and see exactly how many parity bits it needs.")


# --- Section 4: Hamming Parity-Bit Count + Encode -------------------------


def _render_hamming_encode(instance_id: str) -> None:
    st.markdown("#### 🏗️ Building a Hamming Code")
    key = f"hamming_{instance_id}_encode"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Watch the real trial process that determines how many parity bits 4 data bits actually need.",
            why="This is a genuine calculation - 2^r must be large enough to cover m data bits, r parity bits, and the 'no error' case itself.",
            look_for="Why r=2 isn't enough, but r=3 is.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    data = "1011"
    info = hamming_parity_bit_count(len(data))
    for t in info["trials"]:
        marker = "✅" if t["sufficient"] else "❌"
        st.code(f"Try r = {t['r']}: 2^{t['r']} = {t['capacity']}\nm + r + 1 = {len(data)} + {t['r']} + 1 = {t['required']}\n{t['capacity']} {'>=' if t['sufficient'] else '<'} {t['required']} {marker}", language=None)
    st.success(f"**r = {info['r']}, total bits = {info['total_bits']}**")

    st.markdown("**Parity positions are powers of two:** 1, 2, 4. **Data positions fill everything else:** 3, 5, 6, 7.")

    encoded = hamming_encode(data)
    st.markdown(f"**Encoding data `{data}` into a {encoded['r']}-parity-bit codeword:**")
    for name, group in encoded["parity_groups"].items():
        st.code(f"{name} covers positions {group['covers']}\nOnes among covered positions: {group['ones_in_covered']}\n{name} = {group['value']}", language=None)
    st.success(f"**Complete codeword: {encoded['codeword']}**")

    guidance_panel.render_next_step("Introduce an error into this exact codeword and watch Hamming actually locate and fix it.")


# --- Section 5: Syndrome and Correction -----------------------------------


def _render_syndrome_correction(instance_id: str) -> None:
    st.markdown("#### 🔧 Syndrome Calculation and Correction")
    key = f"hamming_{instance_id}_syndrome"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Corrupt one bit of a known-good codeword, then watch Hamming find and fix it.",
            why="This is the actual 'aha' moment of Hamming codes - detection AND correction, without retransmission.",
            look_for="How the syndrome bits combine into exactly the erroneous position number.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    encoded = hamming_encode("1011")
    codeword = encoded["codeword"]
    error_pos = st.select_slider("Position to corrupt", options=list(range(1, len(codeword) + 1)), value=5, key=f"{key}_pos")

    corrupted = list(codeword)
    corrupted[error_pos - 1] = "1" if corrupted[error_pos - 1] == "0" else "0"
    corrupted = "".join(corrupted)
    st.code(f"Transmitted: {codeword}\nReceived:    {corrupted}\n              {'^' * (error_pos - 1)}^ (position {error_pos})".replace("^" * (error_pos - 1) + "^", " " * (error_pos - 1) + "^"), language=None)

    result = hamming_syndrome(corrupted)
    for s in result["syndrome_bits"]:
        st.code(f"{s['check']} (checks positions where bit {s['position_value']} is set): ones = {s['ones']} → {'FAIL' if s['fails'] else 'pass'}", language=None)

    st.error(f"**Syndrome identifies position {result['error_position']} as erroneous.**")
    st.success(f"Flip that bit → corrected codeword: {result['corrected']}")
    st.caption(f"Matches the original transmitted codeword: {result['corrected'] == codeword}")

    guidance_panel.render_next_step("Practice this complete process yourself, hand-work style.")


# --- Section 6: Hand-Work Practice -----------------------------------------
#
# A complete, independent walk of the full Hamming pipeline on data the
# student hasn't seen encoded elsewhere in this Lab ("1101" here, vs. "1011"
# used by the earlier worked-example sections) - r -> parity positions ->
# full encoded codeword -> syndrome on a corrupted codeword -> error
# position + correction -> recovered original data. Every step requires a
# submitted answer before its own derivation appears; a later step only
# renders once the step before it has been submitted (right or wrong -
# consistent with subnet_boundaries.py/handwork_practice.py's convention
# that the point is doing the calculation, not gating on getting it right).

_HANDWORK_DATA = "1101"


def _render_handwork(instance_id: str) -> None:
    st.markdown("#### ✍️ Do It By Hand: The Complete Pipeline")
    key = f"hamming_{instance_id}_handwork"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Take data bits `1101` through the entire Hamming pipeline yourself: parity-bit count, "
            "full encoding, corrupting a bit, computing the syndrome, locating and fixing the error, "
            "and verifying the recovered data - one gated step at a time.",
            why="Watching this process once isn't the same as being able to produce every step of it yourself, on data you haven't seen encoded before.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    data = _HANDWORK_DATA
    m = len(data)
    r_info = hamming_parity_bit_count(m)
    r, total_bits = r_info["r"], r_info["total_bits"]
    encoded = hamming_encode(data)
    codeword = encoded["codeword"]
    error_pos = 5
    corrupted = list(codeword)
    corrupted[error_pos - 1] = "1" if corrupted[error_pos - 1] == "0" else "0"
    corrupted = "".join(corrupted)
    syndrome = hamming_syndrome(corrupted)

    st.info(f"**Data to encode: `{data}`** ({m} bits) - keep this value in mind for every step below.")

    # Step 1: parity-bit count -------------------------------------------------
    st.markdown("**Step 1 - How many parity bits does this data need?**")
    step1 = numeric_predict.render_predict_first(
        key=f"{key}_s1",
        given=[("Data bits (m)", str(m))],
        ask="What is the minimum r such that 2^r ≥ m + r + 1?",
        fields=[{"label": "r", "field_key": "r", "correct": r, "kind": "text"}],
        hints=["Try r = 1, then r = 2, then r = 3... and stop at the first r where the inequality holds.", "For m = 4: is 2^2 ≥ 4 + 2 + 1 = 7? Is 2^3 ≥ 4 + 3 + 1 = 8?"],
        formula="2^r ≥ m + r + 1",
        derivation=[f"Try r = {t['r']}: 2^{t['r']} = {t['capacity']}\nm + r + 1 = {m} + {t['r']} + 1 = {t['required']}\n{t['capacity']} {'≥' if t['sufficient'] else '<'} {t['required']} → {'True' if t['sufficient'] else 'False'}" for t in r_info["trials"]],
        result_line=f"r = {r} (total codeword length = {total_bits})",
        interpretation="This trial process - not a shortcut formula - is exactly how the required number of parity bits is actually determined.",
    )
    if not step1:
        return

    # Step 2: parity-bit positions ----------------------------------------------
    st.markdown("**Step 2 - Which positions in the codeword are parity bits?**")
    parity_positions = sorted(1 << i for i in range(r))
    step2 = numeric_predict.render_predict_first(
        key=f"{key}_s2",
        given=[("Codeword length", str(total_bits)), ("r", str(r))],
        ask="List the parity-bit positions, in ascending order, separated by commas (1-indexed).",
        fields=[{"label": "Parity positions", "field_key": "positions", "correct": ", ".join(str(p) for p in parity_positions), "kind": "text"}],
        hints=["Parity bits sit at every power of two: 1, 2, 4, 8...", f"With r = {r}, that's {r} positions."],
        formula="Parity positions = 2^0, 2^1, ..., 2^(r-1)",
        derivation=[f"Positions: {', '.join(str(p) for p in parity_positions)}", f"Every other position (1..{total_bits}, excluding these) holds a data bit, in order."],
        result_line=", ".join(str(p) for p in parity_positions),
        interpretation="Every position that isn't a power of two will hold one of your data bits, in order, once you build the full codeword next.",
    )
    if not step2:
        return

    # Step 3: construct the full encoded codeword --------------------------------
    st.markdown("**Step 3 - Construct the complete encoded codeword.**")
    data_positions = [p for p in range(1, total_bits + 1) if p not in parity_positions]
    placement = ", ".join(f"position {p} = {b}" for p, b in zip(data_positions, data))
    group_hints = [f"{name} covers positions {g['covers']} - count the 1s among the *data* bits already placed there, and choose {name} so the total (including {name} itself) is even." for name, g in encoded["parity_groups"].items()]
    step3 = numeric_predict.render_predict_first(
        key=f"{key}_s3",
        given=[("Data positions (non-powers-of-two)", ", ".join(str(p) for p in data_positions)), ("Data bits, in order", data)],
        ask=f"Place `{data}` into the data positions ({placement}), compute each parity bit by even parity over its covered positions, and write out the complete {total_bits}-bit codeword.",
        fields=[{"label": f"Full {total_bits}-bit codeword", "field_key": "codeword", "correct": codeword, "kind": "text"}],
        hints=[placement, *group_hints],
        formula="Each parity bit = 0 or 1, chosen so the number of 1s among its covered positions (including itself) is even.",
        derivation=[f"Data placed: {placement}", *[f"{name}: covers {g['covers']}, ones among covered data bits = {g['ones_in_covered']} → {name} = {g['value']}" for name, g in encoded["parity_groups"].items()], f"Complete codeword: {codeword}"],
        result_line=codeword,
        interpretation="This is the exact codeword that would actually be transmitted - every bit accounted for, not just the data.",
    )
    if not step3:
        return

    # Step 4: syndrome on a corrupted codeword -----------------------------------
    st.markdown("**Step 4 - A corrupted codeword arrives. Compute the syndrome.**")
    check_hints = [f"{s['check']} checks every position with bit {s['position_value']} set - count the 1s among those positions in the *received* codeword." for s in syndrome["syndrome_bits"]]
    step4 = numeric_predict.render_predict_first(
        key=f"{key}_s4",
        given=[("Transmitted codeword", codeword), ("Received (corrupted) codeword", corrupted)],
        ask="For each parity check, does it pass or fail? Enter each result as 0 (pass) or 1 (fail), in check order.",
        fields=[{"label": f"{s['check']} result (0=pass, 1=fail)", "field_key": f"check_{s['check']}", "correct": "1" if s["fails"] else "0", "kind": "text"} for s in syndrome["syndrome_bits"]],
        hints=check_hints,
        formula="Recompute each parity check on the received bits - a check fails if its covered positions now have an odd number of 1s.",
        derivation=[f"{s['check']}: ones among covered positions = {s['ones']} → {'FAIL (1)' if s['fails'] else 'pass (0)'}" for s in syndrome["syndrome_bits"]],
        result_line=", ".join(f"{s['check']}={'1' if s['fails'] else '0'}" for s in syndrome["syndrome_bits"]),
        interpretation="These pass/fail results, read together, form the syndrome - and the syndrome directly identifies the erroneous position, computed next.",
    )
    if not step4:
        return

    # Step 5: error position + correction -----------------------------------------
    st.markdown("**Step 5 - Which position is wrong, and what's the corrected codeword?**")
    failing_checks = ", ".join(s["check"] for s in syndrome["syndrome_bits"] if s["fails"]) or "none"
    step5 = numeric_predict.render_predict_first(
        key=f"{key}_s5",
        given=[("Failing checks (from Step 4)", failing_checks)],
        ask="Add up the position-values of every *failing* check. That sum is the erroneous position. Then flip that bit to correct the codeword.",
        fields=[
            {"label": "Erroneous position", "field_key": "pos", "correct": syndrome["error_position"]},
            {"label": "Corrected codeword", "field_key": "corrected", "correct": syndrome["corrected"], "kind": "text"},
        ],
        hints=["Sum only the position-values (1, 2, 4, ...) of checks that FAILED.", "Flip the bit at that position in the received codeword - 0 becomes 1, or 1 becomes 0."],
        formula="Error position = sum of position-values of failing checks",
        derivation=[
            f"Failing checks: {', '.join(s['check'] for s in syndrome['syndrome_bits'] if s['fails']) or 'none'}",
            f"Error position = {' + '.join(str(s['position_value']) for s in syndrome['syndrome_bits'] if s['fails']) or '0'} = {syndrome['error_position']}",
            f"Flip bit {syndrome['error_position']} in `{corrupted}` → `{syndrome['corrected']}`",
        ],
        result_line=f"Position {syndrome['error_position']}, corrected codeword `{syndrome['corrected']}`",
        interpretation=f"The corrected codeword matches the original transmitted codeword (`{codeword}`) exactly - this is Hamming actually recovering from an error, not merely detecting one.",
    )
    if not step5:
        return

    # Step 6: recover the original data bits ---------------------------------------
    st.markdown("**Step 6 - Extract the original data bits from the corrected codeword.**")
    step6 = numeric_predict.render_predict_first(
        key=f"{key}_s6",
        given=[("Corrected codeword", syndrome["corrected"]), ("Data positions", ", ".join(str(p) for p in data_positions))],
        ask="Read off the bits at the data positions, in order, to recover the original data.",
        fields=[{"label": "Recovered data", "field_key": "data", "correct": data, "kind": "text"}],
        hints=["The data positions are the same ones you identified in Step 2 - everything that isn't a power of two.", f"Positions {', '.join(str(p) for p in data_positions)}, read in order."],
        formula="Recovered data = codeword bits at the non-power-of-two positions, in ascending order",
        derivation=[f"Position {p} → `{syndrome['corrected'][p-1]}`" for p in data_positions],
        result_line=data,
        interpretation="The recovered data matches what you started with - the full pipeline (encode, corrupt, detect, locate, correct, recover) is now complete, entirely by your own hand.",
    )
    if step6:
        st.success("✅ **Full Hamming pipeline complete** - encode, corrupt, detect, locate, correct, and recover, all by hand.")
        guidance_panel.render_next_step("With error detection and correction fully covered, learn what happens when correcting locally isn't the chosen strategy: retransmission.")


_SECTION_RENDERERS = {
    "detection_vs_correction": _render_detection_vs_correction,
    "hamming_distance": _render_hamming_distance,
    "detection_correction_capability": _render_detection_correction_capability,
    "hamming_encode": _render_hamming_encode,
    "syndrome_correction": _render_syndrome_correction,
    "handwork": _render_handwork,
}