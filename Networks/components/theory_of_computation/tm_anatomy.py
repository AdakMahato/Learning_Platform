"""Arc 14, Mission 14.2 ("The Machine Anatomy") - dispatched by
config["mode"]. ALSO the "toc_tm_tape_lab" Sandbox signature system (mode
"sandbox_explore"). Builds each formal component of a Turing machine from
observed behavior first, formal notation last (spec S51's required
rhythm: experience -> name -> representation -> formal notation).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, tm_graph, toc_tape_view
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref

_NAMESPACE = "tm_anatomy"
_CASE_PRESSURE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_DEMO = ref.ALL_REFERENCE_MACHINES["zero_n_one_n"]


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "tape")
    dispatch = {
        "tape": _render_tape,
        "input_alphabet": _render_input_alphabet,
        "tape_alphabet": _render_tape_alphabet,
        "blank_symbol": _render_blank_symbol,
        "head": _render_head,
        "read_write_move": _render_read_write_move,
        "state": _render_state,
        "transition": _render_transition,
        "configuration": _render_configuration,
        "accept_reject_continue": _render_accept_reject_continue,
        "formal_tuple": _render_formal_tuple,
        "sandbox_explore": _render_sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_anatomy mode: '{mode}'")
        return
    case_file.ensure_case(_CASE_PRESSURE, arc_label="Arc 14")
    renderer(config)


def _demo_config(w: str = "0011", head: int = 2) -> tm.Configuration:
    return tm.Configuration("q_find1", tm.tape_from_string(w), head, 3)


def _render_tape(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📏 The Tape")
    st.markdown("An unbounded, two-way sequence of cells - never allocated all at once, just extended as needed.")
    cfg = _demo_config()
    toc_tape_view.render_tape(cfg)
    st.caption(f"The head marker sits over position {cfg.head}.")
    guess = st.selectbox("What symbol is the head currently reading?", ["", "0", "1", "_", "X", "Y"],
                          key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess:
        if guess == cfg.read_symbol():
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - the head reads {cfg.read_symbol()!r} at this position.")
        else:
            st.warning(f"Not quite - recount from position 0 including every written cell.")
    if is_complete(instance_id):
        st.caption("✓ Identified the tape and read the head's current cell.")


def _render_input_alphabet(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔤 Input Alphabet (Σ)")
    st.caption("Working symbols the machine writes later are never part of Σ - only symbols the ORIGINAL string may contain.")
    candidates = sorted(set(_DEMO.tape_alphabet) | set(_DEMO.input_alphabet))
    picks = st.multiselect("Which symbols belong to Σ (the input alphabet), not just Γ (the tape alphabet)?",
                            candidates, key=f"{instance_id}_picks")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(picks) == set(_DEMO.input_alphabet):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - Σ = {{{', '.join(_DEMO.input_alphabet)}}}.")
        else:
            st.warning("Reconsider - Σ is only the symbols the ORIGINAL string is made of, before any writing happens.")
    if is_complete(instance_id):
        st.caption("✓ Identified the input alphabet.")


def _render_tape_alphabet(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔡 Tape Alphabet (Γ)")
    st.markdown(f"Every symbol that can EVER appear on the tape, including working symbols: `Γ = {{{', '.join(_DEMO.tape_alphabet)}}}`")
    choice = st.radio("Is Σ always a subset of Γ?", ["No, they're unrelated", "Yes - Γ must be at least as rich as Σ, plus blank, plus any markers"],
                       key=f"{instance_id}_check", index=None)
    if st.button("Check", key=f"{instance_id}_btn") and choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if choice.startswith("Yes"):
            st.success("Correct.")
        else:
            st.warning("Every input symbol must also be writable on the tape - so Σ ⊆ Γ always.")
    if is_complete(instance_id):
        st.caption("✓ Related the tape alphabet to the input alphabet.")


def _render_blank_symbol(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⬜ Blank Symbol")
    cfg = _demo_config()
    toc_tape_view.render_tape(tm.Configuration(cfg.state, cfg.tape, 7, cfg.step))
    st.caption(f"The head now sits far past the written cells, at position 7.")
    guess = st.selectbox("What does this never-visited cell read as?", ["", "0", "1", "_", "X"],
                          key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess:
        if guess == _DEMO.blank:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - {_DEMO.blank!r} is a member of Γ but never of Σ, which is exactly why input "
                       f"can never legally contain the blank symbol itself.")
        else:
            st.warning("Reconsider - every never-visited cell reads as the same fixed symbol.")
    if is_complete(instance_id):
        st.caption("✓ Identified the blank symbol's role.")


def _render_head(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 👆 The Head")
    st.markdown("Exactly ONE read/write head, at exactly one position at a time - never the whole tape at once.")
    state_key = f"{instance_id}_pos"
    if state_key not in st.session_state:
        st.session_state[state_key] = 2
    cfg = _demo_config()
    live = tm.Configuration(cfg.state, cfg.tape, st.session_state[state_key], cfg.step)
    toc_tape_view.render_tape(live)
    st.markdown(f"Head reads: `{live.read_symbol()}` at position {live.head}")
    col1, col2 = st.columns(2)
    if col1.button("◀ Move head left", key=f"{instance_id}_left") and st.session_state[state_key] > 0:
        st.session_state[state_key] -= 1
    if col2.button("Move head right ▶", key=f"{instance_id}_right"):
        st.session_state[state_key] += 1
    if st.session_state[state_key] != 2 and st.button("I've moved the head myself - continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Moved the real head and watched exactly one cell change at a time.")


_RWM_OPTIONS = {
    "Write Y, stay": tm.TMTransition("q_find1", "1", "Y", tm.STAY, "q_return"),
    "Write X, move right": tm.TMTransition("q_find1", "1", "X", tm.RIGHT, "q_find1"),
    "Write 0, move left": tm.TMTransition("q_find1", "1", "0", tm.LEFT, "q_find1"),
}


def _render_read_write_move(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔄 Read / Write / Move")
    st.caption("Every step is exactly these three actions together, never separately: read the current cell, "
               "write a symbol (possibly the same one), then move the head one cell.")
    cfg = _demo_config()
    toc_tape_view.render_tape(cfg)
    choice = st.selectbox("Choose a transition to apply to this configuration:", list(_RWM_OPTIONS),
                           key=f"{instance_id}_choice")
    if st.button("Apply it", key=f"{instance_id}_apply"):
        t = _RWM_OPTIONS[choice]
        after = tm.apply_transition(cfg, t)
        st.markdown(f"Result of `{toc_tape_view.transition_text(t)}`:")
        toc_tape_view.render_tape(after)
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Applied a real read-write-move cycle and watched the tape change.")


def _render_state(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 State")
    st.markdown("Finite control - always exactly one of finitely many states, same discipline as every earlier machine model in this course.")
    real_states = set(_DEMO.states)
    decoys = {"q_write0", "q_backtrack", "q_verify_final"} - real_states
    pool = sorted(real_states | decoys)
    picks = st.multiselect("Which of these are ACTUAL states of this real machine (some are decoys)?",
                            pool, key=f"{instance_id}_picks")
    if st.button("Check", key=f"{instance_id}_check"):
        if set(picks) == real_states:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success(f"Correct - the real state set is finite: {_DEMO.states}.")
        else:
            st.warning("Reconsider - check each candidate against the machine's own real transition table.")
    if is_complete(instance_id):
        st.caption("✓ Identified state as finite control.")


def _render_transition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ➡️ Transition")
    st.markdown("δ(state, read) = (next_state, write, direction) - one structured rule, never free text.")
    cfg = _demo_config()
    t = tm.TMTransition("q_find1", "1", "Y", tm.STAY, "q_return")
    st.code(f"δ({t.from_state}, {t.read_symbol!r}) = ?", language=None)
    toc_tape_view.render_tape(cfg)
    pred_write = st.selectbox("Predicted symbol written:", ["", "0", "1", "Y", "_"], key=f"{instance_id}_write")
    pred_state = st.selectbox("Predicted next state:", ["", "q_find1", "q_return", "q_accept"], key=f"{instance_id}_state")
    if st.button("Reveal the real result", key=f"{instance_id}_reveal") and pred_write and pred_state:
        after = tm.apply_transition(cfg, t)
        correct = pred_write == t.write_symbol and pred_state == t.to_state
        st.code(f"real rule: {toc_tape_view.transition_text(t)}", language=None)
        toc_tape_view.render_tape(after)
        if correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Your prediction matched the real transition.")
        else:
            st.warning("Your prediction didn't match - compare it against the real rule above.")
    if is_complete(instance_id):
        st.caption("✓ Predicted and verified a real read-write-move transition.")


def _render_configuration(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📸 Configuration")
    st.markdown("(state, tape, head, step) together - the complete snapshot of a computation at one moment.")
    cfg = _demo_config()
    toc_tape_view.render_tape(cfg)
    st.code(f"Configuration(state={cfg.state!r}, head={cfg.head}, step={cfg.step})", language=None)
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Identified a configuration as a complete snapshot.")


def _render_accept_reject_continue(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🚦 Accept / Reject / Continue")
    w = st.selectbox("Test a string on the demo machine", ["0011", "01", "0"], key=f"{instance_id}_w")
    result = tm.run_deterministic(_DEMO, w, max_steps=500)
    st.markdown(f"Real status: **{toc_tape_view.status_label(result.status)}**")
    if st.button("Continue", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Observed the three real halting/continuing statuses.")


def _render_formal_tuple(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 Assemble the Formal Tuple")
    st.markdown("M = (Q, Σ, Γ, δ, q₀, q_accept, q_reject)")
    labels = {
        "Q": "the finite set of states", "Σ": "the input alphabet", "Γ": "the tape alphabet",
        "δ": "the transition function", "q0": "the start state", "qa": "the accept state", "qr": "the reject state",
    }
    order = []
    remaining = list(labels)
    for i in range(len(labels)):
        pick = st.selectbox(f"Position {i + 1}", [""] + [labels[k] for k in remaining], key=f"{instance_id}_pos{i}")
        if pick:
            picked = next(k for k, v in labels.items() if v == pick)
            order.append(picked)
            remaining = [k for k in remaining if k != picked]
    correct_order = ["Q", "Σ", "Γ", "δ", "q0", "qa", "qr"]
    if st.button("Check order", key=f"{instance_id}_check") and len(order) == len(labels):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if order == correct_order:
            st.success("Correct - the full formal tuple, in order.")
        else:
            st.warning("Not quite the standard order - try again.")
    if is_complete(instance_id):
        st.caption("✓ Assembled the formal 7-tuple.")


def _render_sandbox_explore(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔮 Tape Machine Lab")
    st.caption("Pick a reference machine, step through it, and inspect its full anatomy freely.")
    from components.theory_of_computation import toc_tm_reference as ref_mod
    name = st.selectbox("Machine", list(ref_mod.ALL_REFERENCE_MACHINES), key=f"{instance_id}_machine")
    machine = ref_mod.ALL_REFERENCE_MACHINES[name]
    w = st.text_input("Input", value="0011" if "zero" in name else ("1" if name == "unary_increment" else "01"), key=f"{instance_id}_w")
    st.plotly_chart(tm_graph.render_figure(machine), use_container_width=True, key=f"{instance_id}_g")
    max_steps = st.slider("Steps to run", 0, 60, 0, key=f"{instance_id}_steps")
    result = tm.run_deterministic(machine, w, max_steps=max(max_steps, 1))
    idx = min(max_steps, len(result.configurations) - 1)
    toc_tape_view.render_tape(result.configurations[idx])
    if idx == len(result.configurations) - 1 and result.status != tm.STATUS_TRUNCATED:
        st.markdown(f"Final status: **{toc_tape_view.status_label(result.status)}**")
    if st.button("Mark explored", key=f"{instance_id}_mark"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Explored a machine's full anatomy freely.")
