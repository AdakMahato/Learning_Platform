"""Arc 6, Mission 6.5 ("Turn a DFA Back into a Regex") - GNFA construction
and state elimination, dispatched by `config["mode"]`. The Arc's signature
experience: a real generalized-transition graph whose edges carry genuine
regex-AST expressions (toc_regex_model nodes), rendered through
gnfa_graph.py with truncated on-graph labels and a full-expression detail
panel (spec 16 - never a raw, unreadable giant label crammed onto an edge).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_regex_model as rx
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import dfa_graph, gnfa_graph
from components.theory_of_computation.toc_gnfa_model import (
    GNFA, GNFA_START, GNFA_FINAL, dfa_to_gnfa, eliminate_state, eliminate_all, simplify,
)

_NAMESPACE = "gnfa_workbench"

_DEFAULT_DFA = dm.DFA(
    states=["P", "Q", "R"],
    alphabet=["0", "1"],
    transitions={
        ("P", "0"): "P", ("P", "1"): "Q",
        ("Q", "0"): "R", ("Q", "1"): "Q",
        ("R", "0"): "R", ("R", "1"): "Q",
    },
    start="P", accept={"R"},
    meanings={
        "P": "No 1 seen yet.",
        "Q": "A 1 has been seen; waiting for the pattern to complete.",
        "R": "The pattern '10' has just completed.",
    },
)


def _dfa(config: dict[str, Any]) -> dm.DFA:
    ref = config.get("dfa_ref")
    if ref:
        return dm.ALL_REFERENCE_DFAS[ref]
    return _DEFAULT_DFA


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
    mode = config.get("mode", "why_gnfa")
    dispatch = {
        "why_gnfa": _render_why_gnfa,
        "gnfa_intro": _render_gnfa_intro,
        "normalize": _render_normalize,
        "edge_label_semantics": _render_edge_label_semantics,
        "eliminate_one": _render_eliminate_one,
        "loop_handling": _render_loop_handling,
        "direct_plus_indirect": _render_direct_plus_indirect,
        "parallel_paths": _render_parallel_paths,
        "elimination_order": _render_elimination_order,
        "complete_example": _render_complete_example,
        "verify_final_regex": _render_verify_final_regex,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown gnfa_workbench mode: '{mode}'")
        return
    renderer(config)


def _detail_panel(g: GNFA, i: str, j: str) -> None:
    node = g.label(i, j)
    st.markdown(f"**{i} → {j}:** `{rx.to_text(node)}`" if not isinstance(node, rx.EmptyLanguage) else f"**{i} → {j}:** ∅ (no path)")


# --- 6.5.1 Why Ordinary Edges Are Too Limited --------------------------------


def _render_why_gnfa(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "why")
    dfa = _dfa(config)
    st.markdown("A DFA edge carries a single SYMBOL. Once we start eliminating states, a single surviving edge "
                "must summarize potentially MANY paths at once - which a plain symbol label cannot express.")
    st.plotly_chart(dfa_graph.render_figure(dfa), use_container_width=True, key=f"{instance_id}_g")
    st.markdown(f"If state `{dfa.states[1] if len(dfa.states) > 1 else dfa.states[0]}` is removed, what must the "
                "edge that replaces its paths be able to describe?")
    guess = st.radio("What must a post-elimination edge be able to carry?",
                      ["A single input symbol, same as before", "A whole regular expression describing every summarized path"],
                      index=None, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if guess.startswith("A whole"):
            st.success("Correct - this is exactly why we need a GENERALIZED edge label: a full expression, not one symbol.")
        else:
            st.warning("A single symbol cannot describe 'through K, possibly looping, then out' - we need a full expression.")
    if is_complete(instance_id):
        st.caption("✓ Motivated the need for regex-labeled edges.")


# --- 6.5.2 GNFA -------------------------------------------------------------


def _render_gnfa_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "intro")
    st.markdown("A **GNFA** (Generalized NFA) allows any regular expression as an edge label:")
    for label in ["a", "a|b", "ab", "ab*", "ε", "∅"]:
        st.markdown(f"- `{label}`")
    st.markdown("Each label describes every path the edge now represents, using the exact same controlled "
                "regex language from Arc 5 - nothing new to learn about what a label MEANS, only where it's used.")
    if st.checkbox("I understand a GNFA edge label is a full regular expression.", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Understood the GNFA generalized edge concept.")


# --- 6.5.3 Normalize to GNFA -------------------------------------------------


def _render_normalize(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "normalize")
    dfa = _dfa(config)
    st.markdown("**Before — DFA:**")
    st.plotly_chart(dfa_graph.render_figure(dfa), use_container_width=True, key=f"{instance_id}_dfa")
    if st.button("Normalize into GNFA form", key=f"{instance_id}_normalize"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        g = dfa_to_gnfa(dfa)
        _state(instance_id)["g"] = g
    g = _state(instance_id).get("g")
    if g is not None:
        st.markdown("**After — GNFA** (new start with ε into the old start, new final with ε from every accepting state):")
        st.plotly_chart(gnfa_graph.render_figure(g), use_container_width=True, key=f"{instance_id}_gnfa")
        st.caption("Every ordered pair of states now carries exactly one regex label (∅ if no direct path exists).")
    if is_complete(instance_id):
        st.success("✓ Normalized a DFA into GNFA form.")


# --- 6.5.4 Edge Label Semantics -----------------------------------------------


def _render_edge_label_semantics(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "semantics")
    examples = {"a": "exactly the string 'a'", "a|b": "either 'a' or 'b'", "ab": "'a' followed by 'b'",
                "a*": "zero or more a's", "ε": "the empty string only", "∅": "no path exists at all"}
    label = st.selectbox("Inspect a label:", list(examples.keys()), key=f"{instance_id}_pick")
    st.markdown(f"`{label}` means: **{examples[label]}**")
    if st.button("Next label", key=f"{instance_id}_next"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Inspected GNFA edge label semantics.")


# --- 6.5.5 / 6.5.6 / 6.5.7 / 6.5.8 Eliminate one state ------------------------


def _render_eliminate_one(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "eliminate")
    dfa = _dfa(config)
    g = _state(instance_id).setdefault("g", dfa_to_gnfa(dfa))
    candidates = [s for s in g.states if s not in (GNFA_START, GNFA_FINAL)]
    k = st.selectbox("Select a state to eliminate:", candidates, key=f"{instance_id}_k")
    st.plotly_chart(gnfa_graph.render_figure(g, selected_state=k), use_container_width=True, key=f"{instance_id}_g_before")
    incoming = {i: g.label(i, k) for i in g.states if i != k and not isinstance(g.label(i, k), rx.EmptyLanguage)}
    outgoing = {j: g.label(k, j) for j in g.states if j != k and not isinstance(g.label(k, j), rx.EmptyLanguage)}
    loop = g.label(k, k)
    st.markdown(f"**Incoming to {k}:** " + ", ".join(f"{i}→{k}: `{rx.to_text(v)}`" for i, v in incoming.items()))
    st.markdown(f"**Outgoing from {k}:** " + ", ".join(f"{k}→{j}: `{rx.to_text(v)}`" for j, v in outgoing.items()))
    st.markdown(f"**Self-loop at {k}:** `{rx.to_text(loop)}`" if not isinstance(loop, rx.EmptyLanguage) else "**Self-loop:** none (∅)")

    if st.button(f"Eliminate {k}", key=f"{instance_id}_do"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        new_g, step = eliminate_state(g, k)
        _state(instance_id)["g"] = new_g
        _state(instance_id)["last_step"] = step
        st.rerun()

    step = _state(instance_id).get("last_step")
    if step is not None:
        st.markdown("**Newly combined pairs:**")
        for (i, j), (direct, via, combined) in step.updated_pairs.items():
            direct_text = rx.to_text(direct) if not isinstance(direct, rx.EmptyLanguage) else "∅"
            via_text = rx.to_text(via) if not isinstance(via, rx.EmptyLanguage) else "∅"
            st.markdown(f"`{i}→{j}`: existing direct path `{direct_text}`, path via {step.eliminated} `{via_text}` "
                        f"→ **combined: `{rx.to_text(combined)}`**")
    if is_complete(instance_id):
        st.success("✓ Eliminated one state and inspected the resulting combined labels.")


def _render_loop_handling(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "loop")
    dfa = _dfa(config)
    g = dfa_to_gnfa(dfa)
    candidates = [s for s in g.states if s not in (GNFA_START, GNFA_FINAL)]
    k = st.selectbox("State with a self-loop to eliminate:", candidates, key=f"{instance_id}_k")
    loop = g.label(k, k)
    loop_text = rx.to_text(loop) if not isinstance(loop, rx.EmptyLanguage) else "∅"
    st.markdown(f"Self-loop at {k}: `{loop_text}`")
    guess = st.radio(f"When eliminating {k}, why does the formula use `({loop_text})*` rather than just `{loop_text}`?",
                      ["Because a path through K might loop at K any number of times, including zero",
                       "Because star is required by convention, with no real meaning here"],
                      index=None, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        if guess.startswith("Because a path"):
            st.success("Correct - the star represents 'loop at K zero or more times' before continuing onward.")
        else:
            st.warning("The star is not decoration - it represents genuinely repeated visits to K.")
    if is_complete(instance_id):
        st.success("✓ Understood why the loop label is starred.")


def _render_direct_plus_indirect(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "directindirect")
    # A small hand-built GNFA guaranteed to have BOTH a direct edge and an
    # indirect path through the eliminated state between the same pair.
    g = GNFA(states=[GNFA_START, "X", "K", "Y", GNFA_FINAL], start=GNFA_START, final=GNFA_FINAL, labels={
        (GNFA_START, "X"): rx.Epsilon(),
        ("X", "Y"): rx.Literal("a"),          # existing DIRECT path X->Y
        ("X", "K"): rx.Literal("b"),
        ("K", "Y"): rx.Literal("c"),
        ("Y", GNFA_FINAL): rx.Epsilon(),
    })
    st.plotly_chart(gnfa_graph.render_figure(g, selected_state="K"), use_container_width=True, key=f"{instance_id}_g")
    st.markdown("X→Y already has a DIRECT edge `a`. Eliminating K adds an INDIRECT path X→K→Y = `bc`.")
    guess = st.radio("What should the new X→Y label be?",
                      ["Just 'bc' (the new path overwrites the old one)", "'a|bc' (union - both paths remain valid)"],
                      index=None, key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check") and guess is not None:
        new_g, step = eliminate_state(g, "K")
        actual = rx.to_text(new_g.label("X", "Y"))
        if guess.startswith("'a|bc'"):
            st.success(f"Correct - the real combined label is `{actual}`. A direct path is never overwritten, only unioned with new paths.")
        else:
            st.warning(f"The direct path must be UNIONED in, never overwritten. Real result: `{actual}`.")

    st.divider()
    st.markdown("**Now: what if TWO different intermediate states both offer a path from X to Y?**")
    g2 = GNFA(states=[GNFA_START, "X", "K1", "K2", "Y", GNFA_FINAL], start=GNFA_START, final=GNFA_FINAL, labels={
        (GNFA_START, "X"): rx.Epsilon(),
        ("X", "K1"): rx.Literal("a"), ("K1", "Y"): rx.Literal("b"),
        ("X", "K2"): rx.Literal("c"), ("K2", "Y"): rx.Literal("d"),
        ("Y", GNFA_FINAL): rx.Epsilon(),
    })
    st.plotly_chart(gnfa_graph.render_figure(g2), use_container_width=True, key=f"{instance_id}_g_parallel")
    if st.button("Eliminate K1, then K2", key=f"{instance_id}_run_parallel"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        g3, _ = eliminate_state(g2, "K1")
        g4, _ = eliminate_state(g3, "K2")
        final = rx.to_text(g4.label("X", "Y"))
        st.plotly_chart(gnfa_graph.render_figure(g4), use_container_width=True, key=f"{instance_id}_g_parallel_final")
        st.success(f"Two parallel graph paths (X→K1→Y and X→K2→Y) became one regex union: `{final}`")
    if is_complete(instance_id):
        st.success("✓ Confirmed direct/indirect paths are unioned, and watched parallel paths summarize into one union.")


def _render_parallel_paths(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "parallel")
    # Two intermediate states both leading X to Y - eliminating both should
    # union their contributions into one label.
    g = GNFA(states=[GNFA_START, "X", "K1", "K2", "Y", GNFA_FINAL], start=GNFA_START, final=GNFA_FINAL, labels={
        (GNFA_START, "X"): rx.Epsilon(),
        ("X", "K1"): rx.Literal("a"), ("K1", "Y"): rx.Literal("b"),
        ("X", "K2"): rx.Literal("c"), ("K2", "Y"): rx.Literal("d"),
        ("Y", GNFA_FINAL): rx.Epsilon(),
    })
    st.plotly_chart(gnfa_graph.render_figure(g), use_container_width=True, key=f"{instance_id}_g")
    if st.button("Eliminate K1, then K2", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        g2, _ = eliminate_state(g, "K1")
        g3, _ = eliminate_state(g2, "K2")
        final = rx.to_text(g3.label("X", "Y"))
        st.plotly_chart(gnfa_graph.render_figure(g3), use_container_width=True, key=f"{instance_id}_g_final")
        st.success(f"Two parallel graph paths (X→K1→Y and X→K2→Y) became one regex union: `{final}`")
    if is_complete(instance_id):
        st.success("✓ Watched parallel paths summarize into one union.")


# --- 6.5.9 Elimination Order --------------------------------------------------


def _render_elimination_order(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "order")
    dfa = _dfa(config)
    g = dfa_to_gnfa(dfa)
    order_forward = list(dfa.states)
    order_reverse = list(reversed(dfa.states))
    if st.button("Eliminate in both orders", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        elim1 = eliminate_all(g, order_forward)
        elim2 = eliminate_all(g, order_reverse)
        text1 = rx.to_text(elim1.final_regex)
        text2 = rx.to_text(elim2.final_regex)
        col1, col2 = st.columns(2)
        col1.markdown(f"**Order {order_forward}:**\n\n`{text1}`")
        col2.markdown(f"**Order {order_reverse}:**\n\n`{text2}`")
        specimens = ["", "0", "1", "00", "01", "10", "11", "010", "101"]
        mismatches = [w for w in specimens if rx.matches(elim1.final_regex, w) != dm.accepts(dfa, w)]
        if text1 != text2:
            st.info("Different text, but both should describe the SAME language - verified below.")
        rows = [{"input": w or "ε", "DFA": dm.accepts(dfa, w), "order1 regex": rx.matches(elim1.final_regex, w),
                 "order2 regex": rx.matches(elim2.final_regex, w)} for w in specimens]
        st.table(rows)
    if is_complete(instance_id):
        st.success("✓ Confirmed different elimination orders can change the expression, never the language.")


# --- 6.5.10 Complete Small Example ---------------------------------------------


def _render_complete_example(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "complete")
    dfa = _dfa(config)
    g = dfa_to_gnfa(dfa)
    order = list(dfa.states)
    if st.button("Run the complete elimination sequence", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        elim = eliminate_all(g, order)
        _state(instance_id)["elim"] = elim
    elim = _state(instance_id).get("elim")
    if elim is not None:
        step_idx = st.slider("Inspect intermediate GNFA after step:", 0, len(elim.gnfas) - 1,
                              len(elim.gnfas) - 1, key=f"{instance_id}_step")
        st.plotly_chart(gnfa_graph.render_figure(elim.gnfas[step_idx]), use_container_width=True,
                         key=f"{instance_id}_g_{step_idx}")
        if step_idx == len(elim.gnfas) - 1:
            st.success(f"**Final regex:** `{rx.to_text(elim.final_regex)}`")
    if is_complete(instance_id):
        st.success("✓ Completed a full state-elimination sequence with inspectable intermediate GNFAs.")


# --- 6.5.11 Verify the Final Regex ----------------------------------------------


def _render_verify_final_regex(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "verifyfinal")
    dfa = _dfa(config)
    g = dfa_to_gnfa(dfa)
    elim = eliminate_all(g, list(dfa.states))
    if st.button("Compare original DFA and generated regex", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        rows = []
        mismatch_found = None
        for w in ["", "0", "1", "00", "01", "10", "11", "010", "101", "1010"]:
            dfa_v = dm.accepts(dfa, w)
            regex_v = rx.matches(elim.final_regex, w)
            if dfa_v != regex_v and mismatch_found is None:
                mismatch_found = w
            rows.append({"input": w or "ε", "DFA": "accept" if dfa_v else "reject",
                         "generated regex": "match" if regex_v else "no match",
                         "agree?": "✓" if dfa_v == regex_v else "✗"})
        st.table(rows)
        st.markdown(f"**Generated regex:** `{rx.to_text(elim.final_regex)}`")
        if mismatch_found is not None:
            st.error(f"Counterexample found: `{mismatch_found}` - trace back through the elimination steps to find the error.")
        else:
            st.info("Agreement on this bounded specimen set - evidence, not a formal proof.")
    if is_complete(instance_id):
        st.success("✓ Verified the generated regex against the original DFA.")
