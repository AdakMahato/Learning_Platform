"""Arc 2 stabilization-pass addition: an open-ended Sandbox tool for state
sufficiency / future-distinguishability (CLAUDE.md's ARC 1->12 STABILIZATION
PASS work, Phase 5).

Unlike future_distinction_tester.py's "tester" mode (a fixed case_id, fixed
history_a/history_b, and a preset list of continuations chosen by the
mission author), this tool lets the learner choose ALL of it: the target
language (via the same closed dimension_menu/build_rule_from_selection
vocabulary Arc 1's own hypothesis_lens.py and language_construction.py
already use - no second, competing notion of "language" is invented here),
two histories of their own choosing, and any continuation they want to
test - plus a bounded automatic search for a distinguishing continuation.

Deliberately stays within Arc 2's own established vocabulary throughout:
history, memory, relevant information, future behavior, distinguish,
safely merge, state summary. Never uses the term "Myhill-Nerode" and never
frames anything as a formal theorem - this is the same intuition-building
register future_distinction_tester.py itself uses ("Does the future tell
them apart?", "evidence, not proof"), not a formal-proof tool.

Reuses toc_memory_model.continuation_distinguishes directly (itself a thin
wrapper over toc_model.evaluate_rule) as the ONLY notion of "does a future
distinguish two histories" - there is no second, parallel engine here.

Sandbox discipline: pure open experimentation, no case_file writes (this
tool has no fixed case to attach evidence to - matching
language_construction.py's own Sandbox-only precedent), bounded search
(never unbounded), no continuous animation, no free-form drag-and-drop.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_memory_model as mm, toc_model as m, toc_tokens

_NAMESPACE = "toc_distinction_lab"

_ALPHABET_OPTIONS: dict[str, list[str]] = {"{0, 1}": ["0", "1"], "{a, b}": ["a", "b"]}

# Bounded search: alphabet size <= 2 and this length cap keep the search
# space tiny (at most sum_{k=0..4} 2^k = 31 continuations) and instant -
# a deliberate, small, honest bound, never an unbounded search.
_MAX_SEARCH_LENGTH = 4

_EXAMPLE_SAFE = {"alphabet_label": "{0, 1}", "dim_key": "starts_with", "kwargs": {"prefix": "1"},
                 "history_a": "10", "history_b": "11"}
_EXAMPLE_UNSAFE = {"alphabet_label": "{0, 1}", "dim_key": "starts_with", "kwargs": {"prefix": "1"},
                    "history_a": "10", "history_b": "01"}


def find_distinguishing_continuation(
    history_a: str, history_b: str, rule: m.Rule, alphabet: list[str], max_length: int,
) -> str | None:
    """The bounded search itself, pulled out as a pure function so it is
    directly unit-testable without going through Streamlit at all: checks
    every continuation of `alphabet` up to `max_length`, shortest first and
    lexicographic within a length (matching m.sigma_star_by_length's own
    deterministic order), returning the FIRST one that distinguishes the
    two histories under `rule`, or None if no continuation in that bounded
    range distinguishes them. None is evidence only - a bounded search
    finding nothing never proves no longer continuation would separate
    them, exactly like Arc 1/2's own evidence-vs-proof discipline."""
    levels = m.sigma_star_by_length(alphabet, max_length)
    for length in sorted(levels):
        for cont in levels[length]:
            if mm.continuation_distinguishes(history_a, history_b, cont, rule):
                return cont
    return None


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_state", {}).setdefault(
        instance_id, {"tested": [], "search_result": None}
    )


def _apply_example(instance_id: str, example: dict[str, Any]) -> None:
    alphabet = _ALPHABET_OPTIONS[example["alphabet_label"]]
    menu_keys = [d["key"] for d in m.dimension_menu(alphabet)]
    st.session_state[f"{instance_id}_alphabet"] = example["alphabet_label"]
    # Write directly to the SAME session_state key the "The machine must
    # eventually decide" selectbox itself is keyed on (never a separate
    # bookkeeping key read back into `index=`) - a selectbox whose key
    # already has a persisted value from an earlier render silently
    # ignores a freshly-computed `index=` argument (the widget's displayed
    # label does not repaint even though downstream logic uses the new
    # value), exactly the same class of stale-widget-state bug already
    # fixed for the History A/B text inputs below.
    st.session_state[f"{instance_id}_dim"] = menu_keys.index(example["dim_key"])
    for k, v in example["kwargs"].items():
        st.session_state[f"{instance_id}_kw_{k}"] = v
    st.session_state[f"{instance_id}_hist_a"] = example["history_a"]
    st.session_state[f"{instance_id}_hist_b"] = example["history_b"]
    _state(instance_id)["tested"] = []
    _state(instance_id)["search_result"] = None


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    instance_id = config.get("instance_id", "default")
    state = _state(instance_id)

    st.markdown("#### 🔮 Future Distinction Lab")
    st.caption(
        "Build two histories of your own choosing. Test whether some possible future can tell "
        "them apart - or search for one automatically."
    )

    col_ex1, col_ex2 = st.columns(2)
    with col_ex1:
        if st.button("Load a safe-merge example", key=f"{instance_id}_load_safe"):
            _apply_example(instance_id, _EXAMPLE_SAFE)
            st.rerun()
    with col_ex2:
        if st.button("Load an unsafe-merge example", key=f"{instance_id}_load_unsafe"):
            _apply_example(instance_id, _EXAMPLE_UNSAFE)
            st.rerun()

    st.markdown("**Step 1 — What is the machine trying to decide?**")
    alphabet_label = st.selectbox("Alphabet", list(_ALPHABET_OPTIONS), key=f"{instance_id}_alphabet")
    alphabet = _ALPHABET_OPTIONS[alphabet_label]

    menu = m.dimension_menu(alphabet)
    labels = [d["label"] for d in menu]
    st.session_state.setdefault(f"{instance_id}_dim", 0)
    dim_index = st.selectbox(
        "The machine must eventually decide:", range(len(menu)), format_func=lambda i: labels[i],
        key=f"{instance_id}_dim",
    )
    dim = menu[dim_index]

    kwargs: dict[str, Any] = {}
    if dim.get("needs_symbol"):
        kwargs["symbol"] = st.selectbox("Which symbol?", alphabet, key=f"{instance_id}_kw_symbol")
    if dim.get("needs_comparator"):
        comparator_labels = {"even": "an even number of", "odd": "an odd number of",
                              "exact": "exactly N", "at_least": "at least N", "at_most": "at most N"}
        kwargs["comparator"] = st.selectbox("How should the count compare?", list(comparator_labels),
                                             format_func=lambda k: comparator_labels[k],
                                             key=f"{instance_id}_kw_comparator")
    if dim.get("needs_n") and kwargs.get("comparator") in ("exact", "at_least", "at_most"):
        kwargs["n"] = st.number_input("N =", min_value=0, max_value=6, value=1, step=1, key=f"{instance_id}_kw_n")
    if dim.get("needs_parity"):
        kwargs["parity"] = st.selectbox("Even or odd length?", ["even", "odd"], key=f"{instance_id}_kw_parity")
    if dim.get("needs_prefix"):
        kwargs["prefix"] = st.selectbox("Starts with which symbol?", alphabet, key=f"{instance_id}_kw_prefix")
    if dim.get("needs_suffix"):
        kwargs["suffix"] = st.selectbox("Ends with which symbol?", alphabet, key=f"{instance_id}_kw_suffix")
    if dim.get("needs_pattern"):
        patterns = alphabet + [a + b for a in alphabet for b in alphabet]
        kwargs["pattern"] = st.selectbox("Contains which pattern?", patterns, key=f"{instance_id}_kw_pattern")

    rule = m.build_rule_from_selection(dim["key"], **kwargs)
    st.info(f"**The machine must decide:** whether a string is in the set of {m.describe_rule(rule)}.")

    st.markdown("**Step 2 — Give two histories**")
    st.session_state.setdefault(f"{instance_id}_hist_a", "10")
    st.session_state.setdefault(f"{instance_id}_hist_b", "01")
    col_a, col_b = st.columns(2)
    with col_a:
        history_a = st.text_input("History A", key=f"{instance_id}_hist_a")
    with col_b:
        history_b = st.text_input("History B", key=f"{instance_id}_hist_b")

    valid_a = m.is_valid_string(history_a, alphabet)
    valid_b = m.is_valid_string(history_b, alphabet)
    if not valid_a or not valid_b:
        st.error(f"Both histories must use only symbols from {alphabet_label}.")
        return

    toc_tokens.render_token_strip(history_a)
    toc_tokens.render_token_strip(history_b)

    st.markdown("**Step 3 — Test a continuation**")
    continuation = st.text_input("A possible future continuation (may be empty)", value="",
                                  key=f"{instance_id}_continuation")
    if not m.is_valid_string(continuation, alphabet):
        st.error(f"The continuation must use only symbols from {alphabet_label}.")
    elif st.button("Test this continuation", key=f"{instance_id}_test"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        distinguishes = mm.continuation_distinguishes(history_a, history_b, continuation, rule)
        state["tested"].append(continuation)
        full_a, full_b = history_a + continuation, history_b + continuation
        verdict_a = "belongs" if m.evaluate_rule(full_a, rule) else "does not belong"
        verdict_b = "belongs" if m.evaluate_rule(full_b, rule) else "does not belong"
        cont_display = continuation if continuation else "ε (nothing more)"
        st.markdown(f"With continuation `{cont_display}`: `{full_a}` **{verdict_a}**, `{full_b}` **{verdict_b}**.")
        if distinguishes:
            st.error(
                "This future **distinguishes** History A from History B - one continues to belong "
                "and the other does not. They cannot safely share a memory situation."
            )
        else:
            st.success(
                "This future does **not** distinguish them - both behave the same way here. "
                "That is evidence they might share a memory situation, not proof no future ever separates them."
            )

    if state["tested"]:
        st.caption(f"Continuations tested so far: {', '.join(c or 'ε' for c in state['tested'])}")

    st.markdown("**Step 4 — Search for a distinguishing continuation automatically**")
    st.caption(f"Checks every continuation up to length {_MAX_SEARCH_LENGTH} over {alphabet_label}.")
    if st.button("Search automatically", key=f"{instance_id}_search"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        found = find_distinguishing_continuation(history_a, history_b, rule, alphabet, _MAX_SEARCH_LENGTH)
        state["search_result"] = {"found": found}

    result = state.get("search_result")
    if result is not None:
        if result["found"] is not None:
            cont = result["found"]
            cont_display = cont if cont else "ε (nothing more)"
            st.error(
                f"**Counterexample found:** the continuation `{cont_display}` distinguishes History A "
                f"from History B. **Unsafe to merge** - here is the exact future that breaks it: "
                f"`{history_a + cont}` and `{history_b + cont}` do not both belong or both not belong."
            )
        else:
            st.success(
                f"**No distinguishing continuation found** among every continuation up to length "
                f"{_MAX_SEARCH_LENGTH}. This is evidence History A and History B could **safely merge** "
                f"into the same memory situation - not a proof that no longer future ever separates them."
            )

    if is_complete(instance_id):
        st.caption("✓ Tested whether a future distinguishes two histories.")
