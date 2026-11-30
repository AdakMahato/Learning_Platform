"""Parity and checksum: the simplest redundancy schemes, worked and practiced.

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
from components.computer_networks.datalink_model import even_parity_bit, ones_complement_checksum, parity_check, verify_checksum


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    section = config.get("section", "parity_intro")
    renderer = _SECTION_RENDERERS.get(section)
    if renderer is None:
        st.error(f"Unknown parity_checksum section: '{section}'")
        return
    renderer(instance_id)


def is_complete(instance_id: str) -> bool:
    return instance_id in st.session_state.get("parity_instances", {})


def _mark_interacted(instance_id: str) -> None:
    st.session_state.setdefault("parity_instances", {})[instance_id] = True


# --- Section 1: Parity Bit ---------------------------------------------


def _render_parity_intro(instance_id: str) -> None:
    st.markdown("#### ✔️ The Parity Bit")
    guidance_panel.render_task_intro(
        "Watch the even-parity bit derived for 1011001, then see what happens when a bit gets flipped.",
        why="This is the simplest possible redundancy scheme - one extra bit, genuinely computed.",
    )
    _mark_interacted(instance_id)

    data = "1011001"
    parity = even_parity_bit(data)
    ones = " + ".join(data)
    st.code(f"Data: {data}\nCount the 1s: {ones} = {data.count('1')}\nNumber of 1s: {data.count('1')} ({'even' if data.count('1') % 2 == 0 else 'odd'})\nEven parity bit: {parity}\n\nCodeword: {data}{parity}", language=None)

    codeword = data + parity
    corrupted = "0" + codeword[1:]
    result_clean = parity_check(codeword)
    result_corrupted = parity_check(corrupted)
    st.success(f"Clean codeword {codeword}: error detected = {result_clean['error_detected']}")
    st.error(f"One bit flipped {corrupted}: error detected = {result_corrupted['error_detected']}")

    st.warning("**Even parity does NOT detect every possible error.** A two-bit error can flip the count back to even, escaping detection entirely - this is a real, demonstrable limitation, not a rare edge case.")

    guidance_panel.render_next_step("Practice this calculation yourself.")


# --- Section 2: Parity Practice ------------------------------------------

_PARITY_PRACTICE = ["1101100", "1110010", "0001111"]


def _render_parity_practice(instance_id: str) -> None:
    st.markdown("#### ✍️ Parity Practice")
    key = f"parity_{instance_id}_practice"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Calculate the even-parity bit for each data string yourself before checking.",
            why="Repetition across genuinely different bit patterns builds real fluency.",
        )
    st.session_state[key] = True
    _mark_interacted(instance_id)

    for i, data in enumerate(_PARITY_PRACTICE):
        st.markdown(f"**Data:** `{data}`")
        answer = st.text_input("Even parity bit", key=f"{key}_{i}", max_chars=1)
        if st.button("Check", key=f"{key}_check_{i}"):
            correct = even_parity_bit(data)
            if answer.strip() == correct:
                st.success(f"Correct - {correct} ({data.count('1')} ones)")
            else:
                st.error(f"Not quite. {data} has {data.count('1')} ones ({'even' if data.count('1') % 2 == 0 else 'odd'}) - correct parity bit is {correct}.")
        st.divider()

    guidance_panel.render_next_step("See a two-dimensional extension that can localize, not just detect, an error.")


# --- Section 3: Two-Dimensional Parity (brief) --------------------------


def _render_2d_parity(instance_id: str) -> None:
    st.markdown("#### 🔲 Two-Dimensional Parity")
    guidance_panel.render_task_intro(
        "Look at parity computed across both rows and columns of a bit grid.",
        why="This shows how a single-bit error can actually be localized, not just detected - a genuine step up from simple parity, at the cost of more redundancy.",
    )
    _mark_interacted(instance_id)

    grid = ["1011", "0010", "1100", "0111"]
    row_parities = [even_parity_bit(row) for row in grid]
    col_parities = [even_parity_bit("".join(row[c] for row in grid)) for c in range(4)]

    st.code(
        "      c1 c2 c3 c4  | row parity\n" +
        "\n".join(f"row{i+1}  " + "  ".join(row) + f"   |     {rp}" for i, (row, rp) in enumerate(zip(grid, row_parities))) +
        "\n      " + "  ".join(col_parities) + "   <- column parities",
        language=None,
    )
    st.caption("A single flipped bit changes exactly one row parity AND one column parity - their intersection identifies precisely which bit is wrong.")

    guidance_panel.render_next_step("Learn a stronger single-value scheme: the checksum.")


# --- Section 4: Checksum --------------------------------------------------


def _render_checksum(instance_id: str) -> None:
    st.markdown("#### 🧾 Checksum")
    guidance_panel.render_task_intro(
        "Watch a one's-complement checksum computed step by step across three data blocks.",
        why="Parity is limited to a single bit's worth of information - a checksum spreads redundancy across an entire value, catching more error patterns.",
        look_for="The carry wraparound step - it's easy to miss if you're not looking for it.",
    )
    _mark_interacted(instance_id)

    blocks = ["0101", "1010", "0011"]
    result = ones_complement_checksum(blocks)
    st.code(
        f"Block 1: {blocks[0]}\nBlock 2: {blocks[1]}\nBlock 3: {blocks[2]}\n\n"
        f"Block 1 + Block 2 (with end-around carry) = {result['steps'][1]:04b}\n"
        f"+ Block 3 (with end-around carry) = {result['sum_before_complement_bin']}\n\n"
        f"Complement (flip every bit): {result['checksum_bin']}\n\n"
        f"Transmitted checksum: {result['checksum_bin']}",
        language=None,
    )

    full = blocks + [result["checksum_bin"]]
    st.success(f"Receiver repeats the process on all blocks + checksum: valid = {verify_checksum(full)}")

    guidance_panel.render_next_step("Meet a substantially stronger detection mechanism: CRC.")


_SECTION_RENDERERS = {
    "parity_intro": _render_parity_intro,
    "parity_practice": _render_parity_practice,
    "2d_parity": _render_2d_parity,
    "checksum": _render_checksum,
}