"""Mission 0.2 "Who Understands the Program?": the Compile vs Interpret
Simulator (Part 14 visual system #2).

Modes via config["mode"]:
    "two_systems"       - Stage 0.2.1: two unlabeled conceptual systems.
    "step_through"      - Stage 0.2.2: deterministic step-through of both
                           systems processing the same tiny program.
    "modify_program"    - Stage 0.2.4: swap the operator and observe what
                           each strategy must redo.
    "myth_investigation" - Stage 0.2.5: predict/explain on false claims.
    "scenario_lab"       - Stage 0.2.6: reason about practical scenarios.
    "hybrid"             - Stage 0.2.7: source -> IR/bytecode -> runtime.
    "comparison_assessment" - Stage 0.2.8: classify process diagrams.
    "artifact_update"    - Stage 0.2.9: record conceptual models learned.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction import cc_forge_state as forge
from components.compiler_construction import cc_model as m

_NAMESPACE = "cc_compile_interpret"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "two_systems": _render_two_systems,
        "step_through": _render_step_through,
        "modify_program": _render_modify_program,
        "myth_investigation": _render_myth_investigation,
        "scenario_lab": _render_scenario_lab,
        "hybrid": _render_hybrid,
        "comparison_assessment": _render_comparison_assessment,
        "artifact_update": _render_artifact_update,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown cc_compile_interpret mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- Stage 0.2.1: Two Mystery Systems ---------------------------------------


def _render_two_systems(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ❓ Two Mystery Systems")
    st.markdown("Both systems will process the exact same ForgeLang program. Their internal shape differs:")
    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.markdown("**System A**")
            st.markdown("source\n→ translation\n→ target form\n→ execution")
    with c2:
        with st.container(border=True):
            st.markdown("**System B**")
            st.markdown("source\n→ processing/execution mechanism\n→ output")
    st.markdown("**Which system do you think produces output first, and why?**")
    guess = st.radio("Your prediction", ["System A", "System B", "Not sure yet"],
                      key=f"{instance_id}_guess", index=None)
    if guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.info("Keep this prediction in mind - the next stage steps through both systems on the same program.")
    if is_complete(instance_id):
        st.caption("✓ Made a prediction about the two systems.")


# --- Stage 0.2.2: Step Through Same Program ---------------------------------


def _step_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_step_instances", {}).setdefault(instance_id, {"a": 0, "b": 0})


def _render_step_through(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = _step_state(instance_id)
    trace_a = m.compiled_trace("+")
    trace_b = m.interpreted_trace("+")

    st.markdown("#### ▶️ Step Through the Same Program")
    st.code("int x = 5;\nint y = 7;\nprint(x + y);", language="c")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**System A (compile-then-execute)**")
        i = min(state["a"], len(trace_a) - 1)
        step = trace_a[i]
        st.markdown(f"Mode: `{step['mode']}`")
        st.markdown(f"Line: `{step['source_line']}`")
        st.caption(step["detail"])
        st.markdown(f"Output so far: `{step['output'] if step['output'] is not None else '(nothing yet)'}`")
        b1, b2 = st.columns(2)
        if b1.button("Next A", key=f"{instance_id}_a_next", disabled=i == len(trace_a) - 1):
            state["a"] = i + 1
            st.rerun()
        if b2.button("Reset A", key=f"{instance_id}_a_reset"):
            state["a"] = 0
            st.rerun()
    with c2:
        st.markdown("**System B (process-and-execute)**")
        j = min(state["b"], len(trace_b) - 1)
        step_b = trace_b[j]
        st.markdown(f"Mode: `{step_b['mode']}`")
        st.markdown(f"Line: `{step_b['source_line']}`")
        st.caption(step_b["detail"])
        st.markdown(f"Output so far: `{step_b['output']}`")
        b3, b4 = st.columns(2)
        if b3.button("Next B", key=f"{instance_id}_b_next", disabled=j == len(trace_b) - 1):
            state["b"] = j + 1
            st.rerun()
        if b4.button("Reset B", key=f"{instance_id}_b_reset"):
            state["b"] = 0
            st.rerun()

    if state["a"] == len(trace_a) - 1 and state["b"] == len(trace_b) - 1:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success(
            "Notice: System A had a whole 'translate' block BEFORE any output appeared. System B produced "
            "output as soon as it processed the print line - there was never a separate finished translated form."
        )
    if is_complete(instance_id):
        st.caption("✓ Stepped through both systems to completion.")


# --- Stage 0.2.4: Modify the Program ----------------------------------------


def _render_modify_program(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✏️ Modify the Program")
    st.markdown("Change `print(x + y);` to `print(x * y);`, then predict what each system must redo.")
    changed = st.checkbox("Apply the change (+ → *)", key=f"{instance_id}_apply")
    op = "*" if changed else "+"
    st.code(f"int x = 5;\nint y = 7;\nprint(x {op} y);", language="c")

    if changed:
        prediction = st.radio(
            "Which system must redo MORE work as a result of this change?",
            ["System A (compile-then-execute)", "System B (process-and-execute)", "Both do the same amount of extra work"],
            key=f"{instance_id}_predict", index=None,
        )
        if prediction is not None:
            result = m.rework_needed_after_modification("+", "*")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.info(
                f"**System A must redo:** {result['compiled_must_redo']}\n\n"
                f"**System B must redo:** {result['interpreted_must_redo']}"
            )
    if is_complete(instance_id):
        st.caption("✓ Observed what each strategy must redo after a change.")


# --- Stage 0.2.5: Myth Investigation -----------------------------------------


def _render_myth_investigation(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🕵️ Myth Investigation")
    answered = 0
    for myth in m.MYTH_CLAIMS:
        st.markdown(f"**Claim:** {myth['claim']}")
        key = f"{instance_id}_{myth['id']}"
        pred = st.radio("Your prediction", ["True", "False"], key=key, index=None, label_visibility="collapsed")
        if pred is not None:
            answered += 1
            correct = (pred == "True") == myth["is_true"]
            if correct:
                st.success(myth["explanation"])
            else:
                st.warning(f"Actually false — {myth['explanation']}" if not myth["is_true"] else myth["explanation"])
        st.divider()
    if answered == len(m.MYTH_CLAIMS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Investigated every myth claim.")


# --- Stage 0.2.6: Scenario Lab -----------------------------------------------


def _render_scenario_lab(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧪 Scenario Lab")
    st.caption("There is no single universally-best strategy - reason about what fits each situation.")
    revealed = st.session_state.setdefault(f"{_NAMESPACE}_scenario_instances", {}).setdefault(instance_id, set())
    for sc in m.SCENARIO_LAB:
        with st.container(border=True):
            st.markdown(f"**Situation:** {sc['situation']}")
            if st.button("Reveal reasoning", key=f"{instance_id}_{sc['id']}"):
                revealed.add(sc["id"])
            if sc["id"] in revealed:
                st.info(sc["reasoning"])
    if len(revealed) == len(m.SCENARIO_LAB):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Reasoned through every scenario.")


# --- Stage 0.2.7: Hybrid System ----------------------------------------------


def _render_hybrid(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔀 A Conceptual Hybrid")
    st.code(m.HYBRID_DESCRIPTION, language=None)
    st.markdown(
        "- Translation can happen **before** final execution.\n"
        "- Runtime interpretation/JIT-style techniques can coexist with a translation step.\n"
        "- Real systems use many implementation strategies - this is not a third rigid category, "
        "just a reminder that compilation and interpretation aren't mutually exclusive."
    )
    if st.button("I understand this is one of several real strategies", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Acknowledged the hybrid model.")


# --- Stage 0.2.8: Comparison Assessment --------------------------------------


def _render_comparison_assessment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    state = st.session_state.setdefault(f"{_NAMESPACE}_cmp_instances", {}).setdefault(instance_id, {})
    st.markdown("#### 🗂️ Comparison Assessment")
    options = ["compilation-oriented", "interpretation-oriented", "hybrid"]
    correct_count = 0
    for d in m.COMPARISON_DIAGRAMS:
        with st.container(border=True):
            st.code(" → ".join(d["steps"]), language=None)
            key = f"{instance_id}_{d['id']}"
            choice = st.selectbox("Classify this diagram", ["— choose —"] + options, key=key)
            if choice != "— choose —":
                state[d["id"]] = choice
                if choice == d["classification"]:
                    correct_count += 1
                    st.success(f"Correct — {d['why']}")
                else:
                    st.warning(f"Not quite — this is **{d['classification']}**. {d['why']}")
    if len(state) == len(m.COMPARISON_DIAGRAMS):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption(f"✓ Classified all {len(m.COMPARISON_DIAGRAMS)} diagrams.")


# --- Stage 0.2.9: Artifact Update ---------------------------------------------


def _render_artifact_update(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📁 Compiler Forge Project — Updated")
    forge.record_checkpoint("compile_interpret_models", "Built conceptual models of compilation, interpretation, and hybrid implementation.")
    for c in ("interpretation", "hybrid_implementation"):
        forge.record_discovered_concept(c)
    st.success("Recorded: conceptual compilation model, conceptual interpretation model, hybrid model awareness.")
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Forge Project updated.")
