"""Arc 14, Mission 14.1 ("Why Give a Machine a Tape?") - dispatched by
config["mode"]. Motivates the Turing machine through the Arc 13 boundary
(0^n1^n2^n, proved non-context-free) rather than starting from a formal
7-tuple. Every tape write/rewrite/move shown here is real engine behavior
(toc_tm_model), never a decorative diagram.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, pda_graph, toc_tape_view, toc_tokens
from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_tm_model as tm

_NAMESPACE = "tm_motivation_lab"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_PDA_ANBN = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "retrieve_boundary")
    dispatch = {
        "retrieve_boundary": _render_retrieve_boundary,
        "retrieve_pda": _render_retrieve_pda,
        "compare_memory_access": _render_compare_memory_access,
        "write_something": _render_write_something,
        "leave_and_return": _render_leave_and_return,
        "rewrite": _render_rewrite,
        "move_both_directions": _render_move_both_directions,
        "working_memory": _render_working_memory,
        "revisit_pattern": _render_revisit_pattern,
        "formal_bridge": _render_formal_bridge,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_motivation_lab mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 14")
    renderer(config)


def _render_retrieve_boundary(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔍 Retrieve the Boundary")
    st.markdown("Arc 13's conclusion about **L = {0ⁿ1ⁿ2ⁿ : n ≥ 0}**, formally proved via the CFL Pumping Lemma:")
    toc_tokens.render_token_strip("001122")
    st.success("0ⁿ1ⁿ2ⁿ is **not context-free** - no PDA, and no CFG, can recognize it.")
    choice = st.radio("What exactly did Arc 13 prove ran out?",
                       ["The stack ran out of room to hold information", "A single stack could not coordinate two independent counts at once"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "coordinate" in choice:
            st.success("Correct - the stack's unbounded depth was never the problem; LIFO retrieval was.")
        else:
            st.warning("The stack is unbounded in depth - the issue was never running out of space, but what could be retrieved and when.")
    if is_complete(instance_id):
        st.caption("✓ Retrieved the exact Arc 13 boundary.")


def _render_retrieve_pda(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ▶️ Replay a Representative PDA")
    st.markdown("The best a stack could do: recognize 0ⁿ1ⁿ cleanly (one obligation family).")
    st.plotly_chart(pda_graph.render_figure(_PDA_ANBN), use_container_width=True, key=f"{instance_id}_g")
    w = st.selectbox("Test a string", ["0011", "000111"], key=f"{instance_id}_w")
    result = pm.run_deterministic(_PDA_ANBN, w, pm.ACCEPT_EMPTY_STACK)
    toc_tokens.render_token_strip(w)
    st.markdown(f"Accepted: **{result.status == 'accepted'}**")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Replayed the strongest working PDA strategy as a baseline.")


def _render_compare_memory_access(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🆚 Compare Memory Access")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**STACK**")
        st.code("top ->  D\n        C\n        B\n        A", language=None)
        st.caption("Only the TOP is ever directly reachable. To reach B, C and D must first be removed.")
    with col2:
        st.markdown("**TAPE**")
        st.code("... [_][A][B][C][D][_] ...\n            ^head", language=None)
        st.caption("The head can move to ANY previously-visited cell and land on it directly - nothing needs to be removed first.")
    choice = st.radio("What is the load-bearing difference?",
                       ["The tape just has more total memory", "The tape allows direct, freely-ordered access to any visited cell; the stack does not"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "freely-ordered" in choice:
            st.success("Correct - access pattern, not raw capacity, is the real difference.")
        else:
            st.warning("Both are already unbounded in principle - the difference this arc cares about is HOW each structure can be accessed.")
    if is_complete(instance_id):
        st.caption("✓ Compared stack access against tape access directly.")


def _build_demo_tm() -> tm.TM:
    return tm.TM(
        states=["q0", "qa", "qr"], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "M", "_"], blank="_",
        start="q0", accept_state="qa", reject_state="qr",
        transitions=[
            tm.TMTransition("q0", "0", "M", tm.RIGHT, "q0"),
            tm.TMTransition("q0", "1", "1", tm.RIGHT, "q0"),
            tm.TMTransition("q0", "_", "_", tm.STAY, "qa"),
        ],
    )


def _render_write_something(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✍️ Write Something")
    st.markdown("This machine's only rule so far: reading a `0`, it writes `M` in its place. Step it once.")
    machine = _build_demo_tm()
    cfg = tm.start_configuration(machine, "011")
    toc_tape_view.render_tape(cfg)
    if st.button("Step once", key=f"{instance_id}_step"):
        result = tm.step_once(machine, cfg)
        st.session_state[f"{instance_id}_after"] = result.configuration
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    after = st.session_state.get(f"{instance_id}_after")
    if after is not None:
        st.markdown("**After the step:**")
        toc_tape_view.render_tape(after)
        st.success("The `0` under the head became `M` - a real write, not a picture of one.")
    if is_complete(instance_id):
        st.caption("✓ Performed a real tape write via the execution engine.")


def _render_leave_and_return(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔙 Leave and Return")
    st.markdown("Write a marker, move far away, then come back. Does the marker survive?")
    tape = tm.Tape({}, "_")
    if "tape" not in st.session_state.get(f"{instance_id}_state", {}):
        st.session_state.setdefault(f"{instance_id}_state", {})["tape"] = tape
        st.session_state[f"{instance_id}_state"]["head"] = 0
    state = st.session_state[f"{instance_id}_state"]
    col1, col2, col3 = st.columns(3)
    with col1:
        if st.button("Write 'K' here", key=f"{instance_id}_write"):
            state["tape"] = state["tape"].write(state["head"], "K")
    with col2:
        if st.button("Move away (+5)", key=f"{instance_id}_away"):
            state["head"] += 5
    with col3:
        if st.button("Return (-5)", key=f"{instance_id}_return"):
            state["head"] -= 5
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    cfg = tm.Configuration("q0", state["tape"], state["head"], 0)
    toc_tape_view.render_tape(cfg)
    if state["tape"].read(0) == "K" and state["head"] == 0:
        st.success("The marker is still there - the tape held onto it the whole time you were gone.")
    if is_complete(instance_id):
        st.caption("✓ Confirmed a written marker survives being left and revisited.")


def _render_rewrite(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ♻️ Rewrite")
    st.markdown("Change a symbol that was already written - real mutability, not append-only memory.")
    tape = tm.Tape({0: "A"}, "_")
    cfg = tm.Configuration("q0", tape, 0, 0)
    toc_tape_view.render_tape(cfg)
    if st.button("Overwrite with 'B'", key=f"{instance_id}_overwrite"):
        new_tape = tape.write(0, "B")
        st.session_state[f"{instance_id}_result"] = new_tape
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    result_tape = st.session_state.get(f"{instance_id}_result")
    if result_tape is not None:
        toc_tape_view.render_tape(tm.Configuration("q0", result_tape, 0, 1))
        st.success("The old symbol is gone - overwritten, not stacked underneath anything.")
    if is_complete(instance_id):
        st.caption("✓ Rewrote an already-written cell.")


def _render_move_both_directions(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ↔️ Move Both Directions")
    tape = tm.tape_from_string("abc")
    head = st.session_state.get(f"{instance_id}_head", 1)
    cfg = tm.Configuration("q0", tape, head, 0)
    toc_tape_view.render_tape(cfg)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("← Move Left", key=f"{instance_id}_left"):
            st.session_state[f"{instance_id}_head"] = head - 1
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    with col2:
        if st.button("Move Right →", key=f"{instance_id}_right"):
            st.session_state[f"{instance_id}_head"] = head + 1
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Manually executed both head movements.")


def _render_working_memory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗂️ Working Memory")
    st.markdown("The input itself can become annotated scratch space - not a separate area, the SAME cells.")
    tape = tm.tape_from_string("0011")
    annotated = tape.write(0, "X").write(2, "Y")
    toc_tape_view.render_tape(tm.Configuration("q0", tape, 0, 0))
    st.markdown("↓ after marking positions 0 and 2 ↓")
    toc_tape_view.render_tape(tm.Configuration("q0", annotated, 0, 1))
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Saw the input tape double as working memory.")


def _render_revisit_pattern(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🤔 Revisit 0ⁿ1ⁿ2ⁿ")
    st.markdown("Could repeated marking - visiting the SAME region more than once, mutating it each time - "
                "solve the problem that defeated every one-stack strategy?")
    choice = st.radio("Your prediction:",
                       ["No - more memory access still can't help with counting", "Plausible - a machine that can revisit and cross off matched symbols might coordinate all three counts"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if "Plausible" in choice:
            st.success("Correct instinct - Mission 14.4 builds exactly this machine, for real.")
        else:
            st.warning("Consider: what specifically blocked the stack was RETRIEVAL order, not raw memory - a revisitable tape changes exactly that.")
    if is_complete(instance_id):
        st.caption("✓ Formed a real prediction before building the machine.")


def _render_formal_bridge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌉 Formal Bridge")
    st.info(
        "A **Turing machine** adds an unbounded, writable tape whose cells can be revisited and modified, "
        "read and written by a single head that can move in either direction. This is a difference in "
        "MEMORY ACCESS AND WORKSPACE ORGANIZATION, not merely memory size."
    )
    st.caption("What a Turing machine actually computes, and what stays out of scope for now, is Mission 14.2 onward.")
    if st.button("Continue to Mission 14.2", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Arrived at the formal motivation for the Turing machine.")
