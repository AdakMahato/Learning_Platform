"""Arc 14, Mission 14.3 ("Make the Tape Work") - dispatched by
config["mode"]. ALSO the "toc_tm_tape_lab" Sandbox surface shares this
file's engine calls conceptually, but its own dedicated Sandbox entry is
tm_anatomy.py's "sandbox_explore" (the Tape Machine Lab) per the arc's
registry plan - this file's own "sandbox_explore" is the Tape Workshop,
a distinct free-form scan/mark/return playground.

Teaches the tape as mutable WORKING MEMORY via the MARK -> MOVE -> SEARCH
-> RETURN -> REWRITE -> REPEAT pattern, made visible through actual
execution (never taught only as a list) - a hand-built two-symbol scanner
that finds and marks the first non-matching pair.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, toc_tape_view
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref

_NAMESPACE = "tm_tape_workshop"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "mark_a_symbol")
    dispatch = {
        "mark_a_symbol": _render_mark_a_symbol,
        "scan_right": _render_scan_right,
        "detect_condition": _render_detect_condition,
        "scan_left": _render_scan_left,
        "return_to_remembered_position": _render_return_to_remembered,
        "introduce_work_symbols": _render_introduce_work_symbols,
        "modify_original_input": _render_modify_original_input,
        "preserve_vs_destroy": _render_preserve_vs_destroy,
        "build_repeated_scan_pattern": _render_build_repeated_scan_pattern,
        "track_head_position": _render_track_head_position,
        "inspect_one_transition_detail": _render_inspect_one_transition,
        "mini_open_ended_program": _render_mini_open_ended,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_tape_workshop mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 14")
    renderer(config)


def _render_mark_a_symbol(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏷️ Mark a Symbol")
    cfg = tm.Configuration("q0", tm.tape_from_string("0011"), 0, 0)
    toc_tape_view.render_tape(cfg)
    if st.button("Mark it (write X)", key=f"{instance_id}_mark_btn"):
        marked = cfg.tape.write(0, "X")
        st.session_state[f"{instance_id}_result"] = marked
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    result = st.session_state.get(f"{instance_id}_result")
    if result is not None:
        toc_tape_view.render_tape(tm.Configuration("q0", result, 0, 1))
    if is_complete(instance_id):
        st.caption("✓ Marked a symbol as processed.")


def _render_scan_right(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➡️ Scan Right")
    tape = tm.tape_from_string("XX11")
    head = st.session_state.get(f"{instance_id}_head", 0)
    cfg = tm.Configuration("q0", tape, head, head)
    toc_tape_view.render_tape(cfg)
    if cfg.read_symbol() == "X":
        st.caption("Still on a marked symbol - keep scanning.")
        if st.button("Scan one cell right", key=f"{instance_id}_scan"):
            st.session_state[f"{instance_id}_head"] = head + 1
    else:
        st.success(f"Found an unmarked symbol: {cfg.read_symbol()!r} - this is what scanning right is FOR.")
        if st.button("Continue", key=f"{instance_id}_mark_btn"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Scanned right past marked symbols to find real content.")


def _render_detect_condition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔎 Detect a Condition")
    st.markdown("Reading is also CHECKING - every read symbol is compared against what the algorithm expects next.")
    w = st.selectbox("Tape content at the head", ["0", "1", "_"], key=f"{instance_id}_sym")
    st.markdown(f"If the algorithm currently expects a `'1'`: condition holds = **{w == '1'}**")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Treated a read as a real condition check.")


def _render_scan_left(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⬅️ Scan Left")
    tape = tm.tape_from_string("X0Y1")
    head = st.session_state.get(f"{instance_id}_head", 3)
    cfg = tm.Configuration("q0", tape, head, 0)
    toc_tape_view.render_tape(cfg)
    if head > -1:
        if st.button("Scan one cell left", key=f"{instance_id}_scan"):
            st.session_state[f"{instance_id}_head"] = head - 1
            if head - 1 == -1:
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if head <= -1:
        st.success("Reached the left edge (a genuinely blank cell) - this is how 'return to the start' is detected.")
    if is_complete(instance_id):
        st.caption("✓ Scanned left until detecting the edge.")


def _render_return_to_remembered(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📍 Return to a Remembered Position")
    st.markdown("A machine has no separate 'bookmark' - it remembers a position only by walking back to a "
                 "recognizable FEATURE of the tape (like the left edge), never by storing a coordinate.")
    choice = st.radio("How does a TM 'remember' position 0?", ["It stores the number 0 somewhere", "It walks left until it detects the edge (a blank), then steps back onto the tape"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "walks left" in choice:
            st.success("Correct - positions are recognized structurally, never stored as numbers in the states.")
        else:
            st.warning("Finite control has no integer registers - 'remembering a position' must be done by recognizing tape structure.")
    if is_complete(instance_id):
        st.caption("✓ Understood how a TM 'remembers' a position without storing a number.")


def _render_introduce_work_symbols(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🆕 Introduce Work Symbols")
    st.markdown("`X`, `Y`, `Z` never appear in the input - they exist purely as markers the machine itself introduces.")
    st.code(f"tape_alphabet includes: {ref.ALL_REFERENCE_MACHINES['zero_n_one_n_two_n'].tape_alphabet}", language=None)
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Identified work symbols as machine-introduced, never learner-supplied input.")


def _render_modify_original_input(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✏️ Modify the Original Input")
    st.markdown("The input tape is not read-only - the SAME cells the input arrived in get overwritten during computation.")
    before = tm.tape_from_string("0011")
    after = before.write(0, "X").write(2, "Y")
    toc_tape_view.render_tape(tm.Configuration("q0", before, 0, 0))
    toc_tape_view.render_tape(tm.Configuration("q0", after, 0, 1))
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the original input itself get modified.")


def _render_preserve_vs_destroy(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚖️ Preserve vs. Destroy Information")
    st.markdown("Marking `0` as `X` still lets you tell it WAS a `0` (a preserving mark). Overwriting it with a "
                 "generic `#` would destroy which original symbol was there.")
    choice = st.radio("Why does the flagship machine use X/Y/Z instead of one generic mark?",
                       ["No real reason, just style", "So a later pass can still tell which original block (0, 1, or 2) each marked cell came from"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "which original block" in choice:
            st.success("Correct - preserving which block a mark came from is exactly why there are three distinct markers.")
        else:
            st.warning("Consider what information would be LOST with only one generic marker symbol.")
    if is_complete(instance_id):
        st.caption("✓ Distinguished a preserving mark from a destructive overwrite.")


def _render_build_repeated_scan_pattern(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔁 Build a Repeated Scan Pattern")
    st.markdown("MARK → MOVE → SEARCH → RETURN → REWRITE → REPEAT, run for real on 0ⁿ1ⁿ:")
    machine = ref.ALL_REFERENCE_MACHINES["zero_n_one_n"]
    result = tm.run_deterministic(machine, "0011", max_steps=100)
    step = st.slider("Step", 0, len(result.configurations) - 1, 0, key=f"{instance_id}_step")
    toc_tape_view.render_tape(result.configurations[step])
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Watched the real mark/scan/return pattern repeat across a full execution.")


def _render_track_head_position(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📈 Track Head Position")
    machine = ref.ALL_REFERENCE_MACHINES["zero_n_one_n"]
    result = tm.run_deterministic(machine, "0011", max_steps=100)
    positions = [c.head for c in result.configurations]
    st.line_chart(positions)
    st.caption("Real head position over real execution steps - notice it does not move only rightward.")
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Tracked head position across a full execution.")


def _render_inspect_one_transition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔬 Inspect One Transition in Detail")
    machine = ref.ALL_REFERENCE_MACHINES["zero_n_one_n"]
    t = machine.transitions[0]
    before = tm.Configuration(t.from_state, tm.tape_from_string("0011"), 0, 0)
    after = tm.apply_transition(before, t)
    toc_tape_view.render_before_after(before, t, after)
    if st.button("Continue", key=f"{instance_id}_mark_btn"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected one real transition's before/rule/after in full detail.")


def _render_mini_open_ended(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧪 Mini Open-Ended Tape Program")
    st.markdown("Using only what you've learned, predict: will marking every `0` as `X` while scanning right, "
                 "then checking that no `0` remains, correctly test 'does this string contain a 0'?")
    choice = st.radio("Your answer:", ["Yes", "No - it needs a separate check for what remains after scanning"], key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice == "Yes":
            st.success("Correct - a single marking pass followed by noticing whether ANY mark was made is enough here.")
        else:
            st.warning("A single pass marking every 0 does suffice for this specific question - reconsider what 'no 0 remains' actually tells you.")
    if is_complete(instance_id):
        st.caption("✓ Designed and reasoned about a mini tape program.")


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Tape Workshop")
    st.caption("Freely mark, scan, and rewrite a tape of your own.")
    raw = st.text_input("Starting tape content", value="0011", key=f"{instance_id}_raw")
    if "tape" not in st.session_state.get(f"{instance_id}_state", {}):
        st.session_state.setdefault(f"{instance_id}_state", {})["tape"] = tm.tape_from_string(raw)
        st.session_state[f"{instance_id}_state"]["head"] = 0
    state = st.session_state[f"{instance_id}_state"]
    if st.button("Reset to starting tape", key=f"{instance_id}_reset"):
        state["tape"] = tm.tape_from_string(raw)
        state["head"] = 0
    cfg = tm.Configuration("q0", state["tape"], state["head"], 0)
    toc_tape_view.render_tape(cfg)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        if st.button("← Left", key=f"{instance_id}_l"):
            state["head"] -= 1
    with col2:
        if st.button("Right →", key=f"{instance_id}_r"):
            state["head"] += 1
    with col3:
        write_sym = st.text_input("Write", value="X", key=f"{instance_id}_wsym", max_chars=1)
    with col4:
        if st.button("Write here", key=f"{instance_id}_w"):
            state["tape"] = state["tape"].write(state["head"], write_sym)
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored the tape freely.")
