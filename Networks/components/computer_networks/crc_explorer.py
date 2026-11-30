"""CRC: XOR refresher, motivation, full step-by-step modulo-2 division, and error detection.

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
from components.computer_networks.datalink_model import crc_check, crc_remainder


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "xor_refresher")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown crc_explorer section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("crc_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("crc_instances", {})[instance_id] = True


_DATA = "1101011011"
_GENERATOR = "10011"

# A smaller, independent pair for the hand-work gate below - short enough to
# genuinely divide by hand, and different from _DATA/_GENERATOR so the
# student can't just copy the interactive walkthrough's answer.
_HANDWORK_DATA = "1010"
_HANDWORK_GENERATOR = "1011"


# --- Section 1: XOR Refresher ------------------------------------------


def _render_xor_refresher(instance_id: str) -> None:
    st.markdown("#### ⊕ XOR Refresher")
    guidance_panel.render_task_intro(
        "Review the XOR truth table before anything else.",
        why="CRC's entire division process is built on XOR - understanding it fluently makes every subsequent step make sense.",
    )
    _mark_interacted(instance_id)

    st.table({"A": [0, 0, 1, 1], "B": [0, 1, 0, 1], "A XOR B": [0, 1, 1, 0]})
    st.info("**Modulo-2 addition IS XOR** - no carries, no borrows. This single fact is what makes CRC's binary division different from ordinary long division.")

    guidance_panel.render_next_step("See why we need something stronger than parity or checksum in the first place.")


# --- Section 2: CRC Motivation --------------------------------------------


def _render_crc_motivation(instance_id: str) -> None:
    st.markdown("#### 💪 Why CRC?")
    guidance_panel.render_task_intro(
        "Think about wanting something much stronger than a single parity bit.",
        why="CRC catches far more error patterns than parity or simple checksums, using structured binary division.",
    )
    _mark_interacted(instance_id)

    st.markdown("**CRC (Cyclic Redundancy Check)** is based on binary polynomial arithmetic modulo 2 - in practice, that means dividing the data by a fixed \"generator\" bit pattern using XOR instead of ordinary subtraction.")
    st.caption("We won't start with a large generator polynomial - just enough structure to see exactly how the division works.")

    guidance_panel.render_next_step("Work through a complete, real CRC calculation, one step at a time.")


# --- Section 3: CRC Worked Example (full step-by-step division) ----------


def _render_crc_worked_example(instance_id: str) -> None:
    st.markdown("#### 🧮 CRC Worked Example")
    key = f"crc_{instance_id}_worked"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Perform a complete modulo-2 division by hand first, then step through a second, larger example interactively.",
            why="This is a real division, genuinely computed - not a black box that just produces an answer.",
            look_for="That XOR only happens at positions where the current bit is 1 - a 0 bit means 'skip this position.'",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    st.markdown("**Do it by hand first**")
    hw_data, hw_gen = _HANDWORK_DATA, _HANDWORK_GENERATOR
    hw_result = crc_remainder(hw_data, hw_gen)
    hw_degree = hw_result["degree"]
    hw_step_lines = []
    for i, step in enumerate(hw_result["steps"]):
        action = f"bit is 1 → XOR with generator {hw_gen}" if step["acted"] else "bit is 0 → skip (no XOR)"
        hw_step_lines.append(f"Step {i + 1} (position {step['position']}): {action}\n{step['state']}")
    predict_key = f"{key}_predict"
    submitted = numeric_predict.render_predict_first(
        key=predict_key,
        given=[("Data bits", hw_data), ("Generator", f"{hw_gen} (degree {hw_degree})")],
        ask=f"Append {hw_degree} zeros to the data, then divide by the generator using XOR (modulo-2 division, no borrows). What is the remainder? What is the full transmitted codeword (data + remainder)?",
        fields=[
            {"label": "Remainder", "field_key": "remainder", "correct": hw_result["remainder"], "kind": "text"},
            {"label": "Transmitted codeword (data + remainder)", "field_key": "codeword", "correct": hw_result["codeword"], "kind": "text"},
        ],
        hints=[
            f"Start with {hw_data}{'0' * hw_degree} (data with {hw_degree} zeros appended).",
            "At each position, if the current bit is 1, XOR the generator into that position and the ones after it. If it's 0, leave that position alone and move on.",
            "The remainder is whatever is left in the last few positions once you've stepped past every original data bit.",
        ],
        formula="XOR replaces subtraction in modulo-2 division: 1⊕1=0, 1⊕0=1, 0⊕1=1, 0⊕0=0 - never borrow, never carry.",
        derivation=[f"Dividend: {hw_data}{'0' * hw_degree}", *hw_step_lines, f"Remainder = {hw_result['remainder']}", f"Codeword = {hw_data} + {hw_result['remainder']} = {hw_result['codeword']}"],
        result_line=f"Remainder = {hw_result['remainder']}, Codeword = {hw_result['codeword']}",
        interpretation="XOR replaces ordinary subtraction here because CRC division works over GF(2) (binary polynomial arithmetic) - there's no concept of 'borrowing' a bit, only whether a bit matches or not.",
    )
    if not submitted:
        return

    st.markdown("**▶ Explore a second example interactively**")
    result = crc_remainder(_DATA, _GENERATOR)
    st.markdown(f"**Data:** `{_DATA}`  •  **Generator:** `{_GENERATOR}` (degree {result['degree']})")
    st.code(f"Append {result['degree']} zeros to data: {_DATA}{'0' * result['degree']}", language=None)

    step_index = st.session_state.get(f"{key}_step", 0)
    col1, col2, col3 = st.columns(3)
    if col1.button("▶ Next XOR step", key=f"{key}_next", disabled=step_index >= len(result["steps"])):
        st.session_state[f"{key}_step"] = step_index + 1
        st.rerun()
    if col2.button("↺ Restart", key=f"{key}_restart"):
        st.session_state[f"{key}_step"] = 0
        st.rerun()
    if col3.button("⏭ Show all steps", key=f"{key}_all"):
        st.session_state[f"{key}_step"] = len(result["steps"])
        st.rerun()

    for i, step in enumerate(result["steps"][:step_index]):
        action = f"XOR with generator at position {step['position']}" if step["acted"] else f"Bit is 0 at position {step['position']} - skip"
        st.code(f"Step {i + 1}: {action}\n{step['state']}", language=None)

    if step_index >= len(result["steps"]):
        st.success(f"**Remainder (CRC bits): {result['remainder']}**")
        st.info(f"**Transmitted codeword = data + remainder = {result['codeword']}**")

    guidance_panel.render_next_step("Use this exact codeword to see CRC detect an error at the receiver.")


# --- Section 4: CRC Error Detection ---------------------------------------


def _render_crc_error_detection(instance_id: str) -> None:
    st.markdown("#### 🔍 CRC Error Detection")
    key = f"crc_{instance_id}_detect"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Divide the received codeword by the same generator - first clean, then corrupted.",
            why="This is the actual check a receiver performs - genuinely computed here, not narrated.",
            look_for="The remainder itself: zero means no detected error.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    encoded = crc_remainder(_DATA, _GENERATOR)
    codeword = encoded["codeword"]

    st.markdown("**Scenario A: No error**")
    clean_check = crc_check(codeword, _GENERATOR)
    st.success(f"Remainder = {clean_check['remainder']} → error detected: {clean_check['error_detected']}")

    st.markdown("**Scenario B: One bit changed**")
    corrupted = list(codeword)
    corrupted[3] = "0" if corrupted[3] == "1" else "1"
    corrupted = "".join(corrupted)
    corrupt_check = crc_check(corrupted, _GENERATOR)
    st.error(f"Received: {corrupted}\nRemainder = {corrupt_check['remainder']} → error detected: {corrupt_check['error_detected']}")

    st.warning("**CRC does not promise to detect every possible error pattern** - a very specific error pattern that happens to be a multiple of the generator can escape detection. In practice, well-chosen generators make this extremely unlikely for the error patterns that matter most, but it's not an absolute guarantee.")

    with st.expander("🔵 Optional: the polynomial view"):
        st.caption("Bits can be interpreted as polynomial coefficients - for example, 1101 corresponds conceptually to x³ + x² + 1. This connects CRC's bit operations to formal polynomial arithmetic, but isn't required to perform the calculation itself.")

    guidance_panel.render_next_step("Now that you've seen two detection mechanisms, learn the crucial distinction between detecting an error and actually correcting it.")


_SECTION_RENDERERS = {
    "xor_refresher": _render_xor_refresher,
    "crc_motivation": _render_crc_motivation,
    "crc_worked_example": _render_crc_worked_example,
    "crc_error_detection": _render_crc_error_detection,
}