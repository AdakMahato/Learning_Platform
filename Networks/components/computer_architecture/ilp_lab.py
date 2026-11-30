"""ILP Lab: the Arc 9 engine for Experience 9.5 (and the "ILP Explorer"
Sandbox tool).

    sequence_predict   - two real instruction sequences (one a dependency
                          chain, one fully independent); predict which
                          gives the machine more independent work BEFORE
                          the real schedule is computed.
    dependency_graph    - the real, computed RAW-dependency edges for a
                           sequence (never hardcoded arrows) shown as a
                           compact text graph, with a genuine
                           independent-vs-dependent classification task.
    multiple_issue_predict - a 2-issue machine given a dependency-limited
                          sequence; predict WHICH cycle has an unused
                          issue slot before the real schedule reveals it.
    issue_width_experiment - Sandbox-style: configurable sequence and
                          issue width, comparing achieved vs. theoretical
                          issue rate.

    Arc 9 experience 9.5 (+ Sandbox "ILP Explorer")
          v
    components.computer_architecture.performance_model.analyze_ilp
          v
    Streamlit rendering
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import guidance_panel, interaction_tracking
from components.computer_architecture.performance_model import analyze_ilp

_NAMESPACE = "ilp"

_SEQ_A = [
    {"text": "ADD R1, R2, R3", "dest": "R1", "srcs": ["R2", "R3"]},
    {"text": "SUB R4, R1, R5", "dest": "R4", "srcs": ["R1", "R5"]},
    {"text": "ADD R6, R4, R7", "dest": "R6", "srcs": ["R4", "R7"]},
]
_SEQ_B = [
    {"text": "ADD R1, R2, R3", "dest": "R1", "srcs": ["R2", "R3"]},
    {"text": "ADD R4, R5, R6", "dest": "R4", "srcs": ["R5", "R6"]},
    {"text": "XOR R7, R8, R9", "dest": "R7", "srcs": ["R8", "R9"]},
]


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    mode = config.get("mode", "sequence_predict")
    renderer = {
        "sequence_predict": _render_sequence_predict,
        "dependency_graph": _render_dependency_graph,
        "multiple_issue_predict": _render_multiple_issue,
        "issue_width_experiment": _render_experiment,
    }.get(mode)
    if renderer is None:
        st.error(f"Unknown ilp_lab mode: '{mode}'")
        return
    renderer(instance_id, config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _fmt_instrs(instrs: list[dict[str, Any]]) -> str:
    return "\n".join(f"I{i + 1}: {ins['text']}" for i, ins in enumerate(instrs))


def _render_sequence_predict(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧵 Which Sequence Gives the Machine More Independent Work?")
    key = f"{_NAMESPACE}_{instance_id}_seqpred"
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            "Two 3-instruction sequences, same hardware. Predict which one gives a 2-issue machine more independent "
            "work to overlap, before the real schedule is computed.",
            why="Independent work is a property of the PROGRAM's own data dependencies - not of the hardware alone.",
        )
    st.session_state[key] = True

    c1, c2 = st.columns(2)
    c1.code(f"Sequence A:\n{_fmt_instrs(_SEQ_A)}", language=None)
    c2.code(f"Sequence B:\n{_fmt_instrs(_SEQ_B)}", language=None)

    guess = st.radio("Which sequence has more independent instructions available to overlap?", ["Sequence A", "Sequence B", "Equal"], index=None, key=f"{key}_guess")
    if guess is not None and st.button("Reveal the real schedule", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        ra = analyze_ilp(_SEQ_A, issue_width=2)
        rb = analyze_ilp(_SEQ_B, issue_width=2)
        st.code(f"Sequence A (2-issue): {ra['cycles']} cycles, achieved rate = {ra['achieved_issue_rate']:.2f} instr/cycle", language=None)
        st.code(f"Sequence B (2-issue): {rb['cycles']} cycles, achieved rate = {rb['achieved_issue_rate']:.2f} instr/cycle", language=None)
        actual = "Sequence B" if rb["achieved_issue_rate"] > ra["achieved_issue_rate"] else "Sequence A"
        if guess == actual:
            guidance_panel.render_success(f"Correct - {actual} achieves the higher issue rate.")
        else:
            guidance_panel.render_think_again(f"{actual} actually achieves the higher issue rate here.")
        guidance_panel.render_explanation(
            "Sequence A is a genuine dependency CHAIN - each instruction needs the previous one's result, so even a "
            "2-issue machine can only ever issue one instruction per cycle here. Sequence B has zero data dependencies "
            "at all, so both issue slots stay busy. Same hardware, same instruction count, very different achieved "
            "parallelism - because 'available ILP' is a property of the program, not the hardware."
        )
        st.divider()
        guidance_panel.render_observation(
            "Notice: 'available ILP' (how much independent work exists) and 'achieved performance' (what the hardware "
            "actually manages to overlap) are NOT the same thing - Sequence A had zero available ILP to exploit no "
            "matter how wide the machine's issue width was."
        )


def _render_dependency_graph(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🕸️ The Real Dependency Graph")
    key = f"{_NAMESPACE}_{instance_id}_graph"
    instrs = config.get("instructions", _SEQ_A)
    result = analyze_ilp(instrs, issue_width=len(instrs))
    producers = result["producers"]

    st.code(_fmt_instrs(instrs), language=None)
    st.markdown("**For each instruction, classify it - dependent on an earlier one, or independent of all of them?**")
    all_correct = True
    for i, instr in enumerate(instrs):
        real_deps = producers[i]
        label = "Independent (no true dependency on any earlier instruction)" if not real_deps else \
            f"Dependent on I{min(real_deps) + 1}" if len(real_deps) == 1 else \
            "Dependent on " + ", ".join(f"I{p + 1}" for p in sorted(real_deps))
        options = ["Independent (no true dependency on any earlier instruction)"] + [f"Dependent on I{j + 1}" for j in range(i)]
        guess = st.radio(f"I{i + 1}: `{instr['text']}`", options, index=None, key=f"{key}_{i}_guess")
        if guess is not None:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            correct = (guess == label) or (guess.startswith("Dependent") and label.startswith("Dependent") and guess == label)
            if correct:
                st.success(f"✓ Correct: {label}")
            else:
                st.warning(f"✗ Actually: {label}")
                all_correct = False
    if all_correct and all(st.session_state.get(f"{key}_{i}_guess") for i in range(len(instrs))):
        guidance_panel.render_explanation(
            "Every one of these edges came from a real rule: instruction J depends on instruction I only if I is the "
            "NEAREST earlier instruction that writes a register J reads. Nothing here was guessed from reading the "
            "instructions loosely - it's the same true-dependency computation the scheduler itself uses."
        )


def _render_multiple_issue(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🈳 Why Is One Issue Slot Empty?")
    key = f"{_NAMESPACE}_{instance_id}_multi"
    instrs = config.get("instructions", _SEQ_A)
    issue_width = config.get("issue_width", 2)
    if key not in st.session_state:
        guidance_panel.render_task_intro(
            f"This machine can issue up to {issue_width} instructions per cycle. Predict which cycle first has an "
            "unused issue slot, before the real schedule reveals it.",
            why="Hardware capacity alone doesn't guarantee full slots - the PROGRAM has to supply enough independent work, too.",
        )
    st.session_state[key] = True
    st.code(_fmt_instrs(instrs), language=None)

    guess = st.number_input("First cycle (0-indexed) with fewer instructions issued than the machine could handle:", min_value=0, step=1, key=f"{key}_guess")
    if st.button("Reveal the real schedule", key=f"{key}_reveal"):
        st.session_state[f"{key}_revealed"] = True
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.rerun()

    if st.session_state.get(f"{key}_revealed"):
        result = analyze_ilp(instrs, issue_width=issue_width)
        first_empty = next((g["cycle"] for g in result["schedule"] if len(g["issued"]) < issue_width), None)
        for g in result["schedule"]:
            names = ", ".join(f"I{i + 1}" for i in g["issued"])
            empty_slots = issue_width - len(g["issued"])
            marker = f"  <- {empty_slots} slot(s) unused" if empty_slots else ""
            st.code(f"Cycle {g['cycle']}: issues [{names}]{marker}", language=None)
        if first_empty is not None and int(guess) == first_empty:
            guidance_panel.render_success(f"Correct - cycle {first_empty} has an unused slot.")
        elif first_empty is None:
            st.info("Every cycle in this schedule used every issue slot - no unused slot exists here.")
        else:
            guidance_panel.render_think_again(f"The first cycle with an unused slot is actually cycle {first_empty}.")
        guidance_panel.render_explanation(
            "The empty slot isn't a hardware limitation - the machine COULD issue another instruction that cycle. It's "
            "empty because the next instruction in program order isn't ready yet (its producer hasn't completed), and "
            "this simplified in-order machine can't skip ahead to a later, ready instruction to fill the gap."
        )


def _render_experiment(instance_id: str, config: dict[str, Any]) -> None:
    st.markdown("#### 🧪 ILP Explorer")
    preset = st.selectbox("Instruction sequence", ["Dependency chain (A)", "Fully independent (B)"], key=f"{instance_id}_preset")
    instrs = _SEQ_A if preset.startswith("Dependency") else _SEQ_B
    issue_width = st.slider("Issue width", 1, 4, config.get("issue_width", 2), key=f"{instance_id}_width")
    if issue_width != config.get("issue_width", 2) or preset != "Dependency chain (A)":
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)

    result = analyze_ilp(instrs, issue_width=issue_width)
    st.code(_fmt_instrs(instrs), language=None)
    c1, c2, c3 = st.columns(3)
    c1.metric("Cycles taken", result["cycles"])
    c2.metric("Achieved issue rate", f"{result['achieved_issue_rate']:.2f} instr/cycle")
    c3.metric("Theoretical max (if independent)", f"{result['theoretical_max_issue_rate']} instr/cycle")
    st.caption(f"Best possible with zero dependencies at this issue width: {result['ideal_cycles']} cycles.")
    for g in result["schedule"]:
        st.code(f"Cycle {g['cycle']}: issues " + ", ".join(f"I{i + 1}" for i in g["issued"]), language=None)
