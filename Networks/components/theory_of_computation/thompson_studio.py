"""Arc 6, Mission 6.2 ("Build the ε-NFA from a Regex") - Thompson
construction, dispatched by `config["mode"]`.

Every stage here operates on `toc_thompson_model.thompson()`'s REAL output
- the same recursive-over-the-AST construction, never a lesson-specific
hand-authored fragment. The resulting NFA is rendered with the exact same
`nfa_graph.render_figure` every other ε-NFA in this course uses.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_regex_model as rx
from components.theory_of_computation import toc_nfa_model as nm
from components.theory_of_computation import nfa_graph
from components.theory_of_computation import regex_tree_graph as rtg
from components.theory_of_computation.toc_thompson_model import (
    thompson, break_missing_epsilon, break_disconnected_union_branch,
    break_star_cannot_repeat, break_star_cannot_skip,
)

_NAMESPACE = "thompson_studio"

# Deliberately NOT f"{_NAMESPACE}_instances" - that exact format is
# components.interaction_tracking's own key, and this module also passes
# _NAMESPACE to mark_interacted() below. Reusing that format causes
# mark_interacted's bool write to silently clobber this component's own
# state dict for the same instance_id (see specimen_tray.py's own note).
_STATE_KEY = f"{_NAMESPACE}_local_state"


def _state(instance_id: str) -> dict[str, Any]:
    store = st.session_state.setdefault(_STATE_KEY, {})
    return store.setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "blueprint")
    dispatch = {
        "blueprint": _render_blueprint,
        "fragment_interface": _render_fragment_interface,
        "literal_fragment": _render_literal_fragment,
        "epsilon_fragment": _render_epsilon_fragment,
        "empty_fragment": _render_empty_fragment,
        "concat_fragment": lambda c: _render_operator_fragment(c, "ab", "concat", recursive=True),
        "union_fragment": lambda c: _render_operator_fragment(c, "a|b", "union"),
        "star_fragment": lambda c: _render_operator_fragment(c, "a*", "star"),
        "recursive_construction": lambda c: _render_operator_fragment(c, "ab", "concat", recursive=True),
        "predict_sequence": _render_predict_sequence,
        "watch_full_build": _render_watch_full_build,
        "debugger": _render_debugger,
        "verify": _render_verify,
        "independent_construction": _render_independent_construction,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown thompson_studio mode: '{mode}'")
        return
    renderer(config)


# --- 6.2.1 Regex Tree as Construction Blueprint ---------------------------


def _render_blueprint(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "blueprint")
    text = config.get("regex", "(a|b)c")
    node = rx.parse(text)
    tree = rtg.ast_to_tree(node)
    st.markdown(
        "**Recall from Arc 5:** a regex's syntax tree captures its structure - literal, union, concatenation, "
        "star, nested inside each other. **Thompson construction** is the algorithm that builds an actual "
        "machine directly from that tree: small fragments for small pieces, connected according to the tree's "
        "own shape."
    )
    st.markdown(f"Expression: `{text}`")
    st.plotly_chart(rtg.render_regex_tree_figure(tree), use_container_width=True, key=f"{instance_id}_tree")
    leaves_first = st.radio(
        "Thompson construction must process which nodes FIRST?",
        ["The leaves (literals/ε/∅) - children before parents", "The root operator first, then its children"],
        index=None, key=f"{instance_id}_order",
    )
    if st.button("Check", key=f"{instance_id}_check") and leaves_first is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if leaves_first.startswith("The leaves"):
            st.success("Correct - a parent fragment (concat/union/star) can only be built once its children's fragments already exist.")
        else:
            st.warning("A parent operator needs its children's finished fragments first - construction is bottom-up.")
    if is_complete(instance_id):
        st.caption("✓ Identified the regex tree as Thompson's construction blueprint.")


# --- 6.2.2 Fragment Interface ----------------------------------------------


def _render_fragment_interface(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "interface")
    st.markdown(
        "Every Thompson fragment - no matter which regex piece built it - exposes exactly the same two-part "
        "interface:"
    )
    st.markdown("- **`fragment.start`** - the one state execution enters through\n"
                "- **`fragment.accept`** - the one state that means 'this fragment just finished matching'")
    st.info(
        "Fragments compose because this interface never varies: concatenation only ever needs to connect "
        "`A.accept` to `B.start`; it never needs to know whether A itself came from a literal, a union, or a "
        "nested star."
    )
    node = rx.parse("a")
    result = thompson(node)
    st.plotly_chart(nfa_graph.render_figure(result.nfa, active_states={result.fragment.start}),
                     use_container_width=True, key=f"{instance_id}_g")
    st.caption(f"start = {result.fragment.start}, accept = {result.fragment.accept}")
    if st.checkbox("I understand every fragment exposes exactly one start and one accept state.",
                    key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Understood the fragment interface.")


# --- 6.2.3 / 6.2.4 / 6.2.5 Literal / Epsilon / Empty fragments ------------


def _render_literal_fragment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "literal")
    symbol = st.text_input("Pick a single symbol to build a literal fragment for:", value="a",
                            max_chars=1, key=f"{instance_id}_sym")
    if symbol.strip():
        node = rx.Literal(symbol.strip())
        result = thompson(node)
        st.plotly_chart(nfa_graph.render_figure(result.nfa), use_container_width=True, key=f"{instance_id}_g")
        st.caption(f"s --{symbol}--> f : this fragment accepts exactly the string '{symbol}'.")
        test = st.text_input("Test a string against this fragment:", value=symbol, key=f"{instance_id}_test")
        if st.button("Run", key=f"{instance_id}_run"):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            accepted = nm.accepts(result.nfa, test)
            st.markdown(f"`{test or 'ε'}` → **{'accept' if accepted else 'reject'}**")
    if is_complete(instance_id):
        st.success("✓ Built and tested a literal fragment.")


def _render_epsilon_fragment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "epsilon")
    node = rx.Epsilon()
    result = thompson(node)
    st.plotly_chart(nfa_graph.render_figure(result.nfa), use_container_width=True, key=f"{instance_id}_g")
    st.markdown("`s --ε--> f`: this is a REAL transition - it consumes no input, but it is still an actual edge.")
    test = st.text_input("Test a string against this fragment:", value="", key=f"{instance_id}_test")
    if st.button("Run", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        accepted = nm.accepts(result.nfa, test)
        st.markdown(f"`{test or 'ε'}` → **{'accept' if accepted else 'reject'}**")
        if test == "":
            st.caption("The empty string is accepted - the ε-edge alone connects start to accept with no input needed.")
    if is_complete(instance_id):
        st.success("✓ Confirmed the ε fragment accepts only the empty string.")


def _render_empty_fragment(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "empty")
    st.markdown("Compare the **ε** fragment and the **∅** fragment side by side.")
    col1, col2 = st.columns(2)
    eps_result = thompson(rx.Epsilon())
    empty_result = thompson(rx.EmptyLanguage())
    with col1:
        st.markdown("**ε fragment**")
        st.plotly_chart(nfa_graph.render_figure(eps_result.nfa), use_container_width=True, key=f"{instance_id}_eps")
    with col2:
        st.markdown("**∅ fragment**")
        st.plotly_chart(nfa_graph.render_figure(empty_result.nfa), use_container_width=True, key=f"{instance_id}_empty")
    st.caption("Notice: the ∅ fragment has NO edge at all between its start and accept states.")
    test = st.text_input("Test the empty string against BOTH:", value="", key=f"{instance_id}_test")
    if st.button("Run on both", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        eps_acc = nm.accepts(eps_result.nfa, test)
        empty_acc = nm.accepts(empty_result.nfa, test)
        st.markdown(f"ε fragment on `{test or 'ε'}` → **{'accept' if eps_acc else 'reject'}**")
        st.markdown(f"∅ fragment on `{test or 'ε'}` → **{'accept' if empty_acc else 'reject'}**")
        st.info("ε means: exactly the empty string is accepted. ∅ means: NOTHING is accepted, not even the empty string.")
    if is_complete(instance_id):
        st.success("✓ Demonstrated, by execution, that ε ≠ ∅.")


# --- 6.2.6 / 6.2.7 / 6.2.8 / 6.2.9 concat/union/star fragments -------------


def _render_operator_fragment(config: dict[str, Any], example_text: str, kind: str, recursive: bool = False) -> None:
    instance_id = config.get("instance_id", kind)
    text = config.get("regex", example_text)
    node = rx.parse(text)
    result = thompson(node)
    st.markdown(f"Expression: `{text}`")
    labels = {"concat": "Concatenation: A.accept --ε--> B.start",
              "union": "Union: new start/accept, ε-branches into A and B, ε-branches back out",
              "star": "Star: new start/accept - skip (0 reps), enter (≥1 rep), and repeat"}
    st.markdown(f"**{labels[kind]}**")
    if recursive:
        st.info(
            "This is genuine RECURSIVE construction: each child (here, the fragments for the two literals) was "
            "already fully built before this step ever ran - the parent fragment above is built purely from "
            "the children's own `start`/`accept` interfaces, exactly the same way for any composed expression."
        )
    st.plotly_chart(nfa_graph.render_figure(result.nfa, active_states={result.fragment.start, result.fragment.accept}),
                     use_container_width=True, key=f"{instance_id}_g")
    if kind == "star":
        st.markdown("Reason about repetitions before testing:")
        preds = {}
        for reps, w in [("zero repetitions", ""), ("one repetition", text.rstrip("*")), ("multiple repetitions", text.rstrip("*") * 3)]:
            preds[w] = st.radio(f"Does the fragment accept {reps} (`{w or 'ε'}`)?", ["accept", "reject"],
                                 index=None, key=f"{instance_id}_pred_{reps}")
    if st.button("Verify by execution", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if kind == "star":
            for reps, w in [("zero repetitions", ""), ("one repetition", text.rstrip("*")), ("multiple repetitions", text.rstrip("*") * 3)]:
                actual = nm.accepts(result.nfa, w)
                st.markdown(f"{reps} (`{w or 'ε'}`) → **{'accept' if actual else 'reject'}**")
        else:
            test = rx.bounded_samples(node, sorted({c for c in text if c.isalpha()}), max_length=4, max_count=4)
            for w in test:
                st.markdown(f"`{w or 'ε'}` → **{'accept' if nm.accepts(result.nfa, w) else 'reject'}**")
    if is_complete(instance_id):
        st.success(f"✓ Built and verified the {kind} fragment.")


# --- 6.2.10 Predict the construction sequence ------------------------------


def _render_predict_sequence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "predict")
    text = config.get("regex", "(a|b)c")
    node = rx.parse(text)
    tree = rtg.ast_to_tree(node)
    st.markdown(f"Expression: `{text}`")
    st.plotly_chart(rtg.render_regex_tree_figure(tree), use_container_width=True, key=f"{instance_id}_tree")
    result = thompson(node)
    kinds_in_order = [s.node_kind for s in result.steps]
    st.markdown("Predict the ORDER Thompson construction will process these node kinds in (bottom-up, left to right):")
    guess = st.text_input("List the node kinds in order, comma-separated (e.g. literal,literal,union,literal,concat):",
                           key=f"{instance_id}_guess")
    if st.button("Reveal the real construction order", key=f"{instance_id}_reveal"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.markdown(f"**Actual order:** {' → '.join(kinds_in_order)}")
        guessed = [g.strip() for g in guess.split(",")] if guess.strip() else []
        if guessed == kinds_in_order:
            st.success("Your prediction matched exactly.")
        else:
            st.info("Compare your guess above to the real order - notice every operator waits for its children.")
    if is_complete(instance_id):
        st.caption("✓ Predicted and checked a construction sequence.")


# --- 6.2.11 Watch a Full Thompson Build ------------------------------------


def _render_watch_full_build(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "watch")
    text = config.get("regex", "(a|b)c")
    node = rx.parse(text)
    result = thompson(node)
    step_idx_key = f"{instance_id}_step"
    step_idx = st.session_state.get(step_idx_key, 0)
    step_idx = max(0, min(step_idx, len(result.steps) - 1))
    step = result.steps[step_idx]

    st.markdown(f"Expression: `{text}` — step {step_idx + 1} of {len(result.steps)}")
    st.markdown(f"**Processing AST node:** `{step.node_text}` (a `{step.node_kind}`)")
    st.markdown(f"**New states introduced:** {step.new_states or 'none (reuses children states)'}")
    st.markdown(f"**New edges:** {[(u, a or 'ε', v) for u, a, v in step.new_edges] or 'none yet'}")
    st.markdown(f"**This fragment's interface:** start=`{step.fragment_start}`, accept=`{step.fragment_accept}`")

    # Build a partial NFA containing only states/edges introduced up to and including this step.
    partial_states: list[str] = []
    partial_trans: dict[tuple[str, str], set[str]] = {}
    partial_eps: dict[str, set[str]] = {}
    for s in result.steps[: step_idx + 1]:
        partial_states.extend(s.new_states)
        for u, a, v in s.new_edges:
            if a is None:
                partial_eps.setdefault(u, set()).add(v)
            else:
                partial_trans.setdefault((u, a), set()).add(v)
    partial_nfa = nm.NFA(states=partial_states, alphabet=sorted({a for (_, a) in partial_trans}),
                          transitions=partial_trans, epsilon_transitions=partial_eps,
                          start=step.fragment_start, accept={step.fragment_accept})
    st.plotly_chart(nfa_graph.render_figure(partial_nfa, active_states={step.fragment_start, step.fragment_accept}),
                     use_container_width=True, key=f"{instance_id}_g_{step_idx}")

    col1, col2 = st.columns(2)
    if col1.button("← Previous step", key=f"{instance_id}_prev", disabled=step_idx == 0):
        st.session_state[step_idx_key] = step_idx - 1
        st.rerun()
    if col2.button("Next construction step →", key=f"{instance_id}_next", disabled=step_idx >= len(result.steps) - 1):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.session_state[step_idx_key] = step_idx + 1
        st.rerun()
    if step_idx == len(result.steps) - 1:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Watched the full discrete Thompson build.")


# --- 6.2.12 Thompson Debugger ----------------------------------------------


def _render_debugger(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "debugger")
    text = config.get("regex", "a*")
    node = rx.parse(text)
    result = thompson(node)

    defect_key = f"{instance_id}_defect"
    if defect_key not in st.session_state:
        import random
        star_step = next((s for s in result.steps if s.node_kind == "star"), None)
        options = ["missing_epsilon"]
        if star_step is not None:
            options += ["star_cannot_repeat", "star_cannot_skip"]
        st.session_state[defect_key] = random.choice(options)
    defect = st.session_state[defect_key]

    if defect == "missing_epsilon":
        broken = break_missing_epsilon(result)
        defect_name = "missing ε edge"
    elif defect == "star_cannot_repeat":
        star_step = next(s for s in result.steps if s.node_kind == "star")
        # new_edges = [(s,None,inner.start), (s,None,f), (inner.accept,None,inner.start), (inner.accept,None,f)]
        inner_accept_state = star_step.new_edges[2][0]
        inner_start_state = star_step.new_edges[0][2]
        broken = break_star_cannot_repeat(result, inner_accept_state, inner_start_state)
        defect_name = "star cannot repeat"
    else:
        star_step = next(s for s in result.steps if s.node_kind == "star")
        broken = break_star_cannot_skip(result, star_step.fragment_start, star_step.fragment_accept)
        defect_name = "star cannot accept zero repetitions"

    st.markdown(f"Expression: `{text}` — this machine has ONE deliberate structural defect.")
    st.plotly_chart(nfa_graph.render_figure(broken), use_container_width=True, key=f"{instance_id}_g")
    guess = st.radio("What is broken?", [
        "missing ε edge", "union branch disconnected", "concatenation connected incorrectly",
        "star cannot repeat", "star cannot accept zero repetitions",
    ], index=None, key=f"{instance_id}_guess")
    if st.button("Check my diagnosis", key=f"{instance_id}_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if guess == defect_name:
            st.success("Correct diagnosis.")
        else:
            st.warning(f"Not quite - the actual defect is: {defect_name}.")
    if is_complete(instance_id):
        st.success("✓ Diagnosed a broken Thompson construction.")


# --- 6.2.13 Verify Against Regex -------------------------------------------


def _render_verify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "verify")
    text = config.get("regex", "(a|b)c")
    node = rx.parse(text)
    result = thompson(node)
    alphabet = sorted({c for c in text if c.isalpha()})
    samples = rx.bounded_samples(node, alphabet, max_length=4, max_count=6)
    rejections = rx.bounded_rejections(node, alphabet, max_length=4, max_count=4)
    rows = []
    for w in samples + rejections:
        regex_verdict = rx.matches(node, w)
        nfa_verdict = nm.accepts(result.nfa, w)
        rows.append({"input": w or "ε", "regex says": "match" if regex_verdict else "no match",
                      "ε-NFA says": "accept" if nfa_verdict else "reject",
                      "agree?": "✓" if regex_verdict == nfa_verdict else "✗ MISMATCH"})
    if st.button("Run the comparison", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.table(rows)
        st.info("Agreement on this bounded specimen set is evidence the construction is faithful - not a proof for every possible string.")
    if is_complete(instance_id):
        st.success("✓ Verified the ε-NFA against the original regex.")


# --- 6.2.14 Full Independent Construction ----------------------------------


def _render_independent_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "independent")
    text = config.get("regex", "a(b|c)*")
    node = rx.parse(text)
    result = thompson(node)
    st.markdown(f"**Unfamiliar expression:** `{text}` — construct, execute, and defend this ε-NFA.")
    st.plotly_chart(nfa_graph.render_figure(result.nfa), use_container_width=True, key=f"{instance_id}_g")
    test = st.text_input("Test any string against the constructed machine:", key=f"{instance_id}_test")
    if st.button("Run", key=f"{instance_id}_test_run") and test is not None:
        nfa_verdict = nm.accepts(result.nfa, test)
        regex_verdict = rx.matches(node, test)
        st.markdown(f"`{test or 'ε'}` → ε-NFA: **{'accept' if nfa_verdict else 'reject'}**, "
                    f"regex: **{'match' if regex_verdict else 'no match'}** "
                    f"({'agree' if nfa_verdict == regex_verdict else 'MISMATCH'})")
    explanation = st.text_area(
        "Explain one construction decision you'd make for this expression (e.g. how the star and the union combine):",
        key=f"{instance_id}_explain",
    )
    if st.button("Submit construction defense", key=f"{instance_id}_submit") and explanation.strip():
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Recorded.")
    if is_complete(instance_id):
        st.success("✓ Completed an independent Thompson construction.")
