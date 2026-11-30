"""Arc 5 TOC-5.3 ("Describe It As Rules") + TOC-5.4 ("Generate the
Language") + Sandbox Grammar Workshop - one shared component, many modes
(same economical pattern as regex_workbench.py / Arc 3-4's synchronized
views).

Generation, never recognition (spec S22): every mode here builds strings
UP from the start symbol - there is no "feed a string in" interaction
anywhere in this file, on purpose.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import grammar_tree_graph as gtg
from components.theory_of_computation import toc_grammar_model as g
from components.theory_of_computation import toc_language_predicates as lp

_NAMESPACE = "toc_grammar_workbench"


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "intro")
    dispatch = {
        "intro": _render_intro, "terminology": _render_terminology,
        "derivation_tree": _render_derivation_tree, "generation_conveyor": _render_generation_conveyor,
        "regular_form_check": _render_regular_form_check, "construction": _render_construction,
        "bounded_sample": _render_bounded_sample, "grammar_vs_regex": _render_grammar_vs_regex,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown grammar_workbench mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _deriv_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_deriv", {}).setdefault(instance_id, {"choices": []})


def _grammar_for(ref: str) -> g.Grammar:
    return {"a_or_b": g.GRAMMAR_A_OR_B, "ends_in_1": g.GRAMMAR_ENDS_IN_1}[ref]


def _render_intro(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    grammar = _grammar_for(config.get("grammar_ref", "a_or_b"))
    st.markdown("#### 📜 Instead of a Pattern — a Rule for Generating Strings")
    st.markdown("Productions: " + "  ·  ".join(f"`{p.text()}`" for p in grammar.productions))
    st.caption("Starting from the start symbol, repeatedly apply a production of your choice to build up a string.")
    state = _deriv_state(instance_id)
    steps = g.derive(grammar, state["choices"])
    current_nt = steps[-1].active_nonterminal
    st.markdown(f"**Current sentential form:** `{steps[-1].sentential_prefix}{current_nt or ''}`")
    if current_nt is not None:
        options = grammar.productions_for(current_nt)
        choice = st.radio("Choose a production to apply:", options, format_func=lambda p: p.text(), key=f"{instance_id}_choice")
        if st.button("Apply", key=f"{instance_id}_apply"):
            state["choices"].append(choice)
            _mark(instance_id)
            st.rerun()
    else:
        st.success(f"Derivation complete - generated string: `{g.generated_string(steps)}`")
    if st.button("Restart derivation", key=f"{instance_id}_restart"):
        state["choices"] = []
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Generated a string by applying productions, one at a time.")


def _render_terminology(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    grammar = _grammar_for(config.get("grammar_ref", "a_or_b"))
    st.markdown("#### 🏷️ Naming the Parts")
    st.markdown(f"**Terminals** (Σ): {{{', '.join(grammar.terminals)}}} — the actual symbols in the final string.")
    st.markdown(f"**Nonterminals**: {{{', '.join(grammar.nonterminals)}}} — placeholders still waiting to be expanded.")
    st.markdown(f"**Start symbol**: `{grammar.start}` — where every derivation begins.")
    st.markdown("**Productions:**")
    for p in grammar.productions:
        st.markdown(f"- `{p.text()}`")
    st.markdown("**Derivation**: the sequence of production applications that turns the start symbol into a finished string.")
    q1 = st.radio("Is `S` in this grammar a terminal or a nonterminal?", ["Terminal", "Nonterminal"], key=f"{instance_id}_q1")
    q2 = st.radio(f"Is `{grammar.terminals[0]}` a terminal or a nonterminal?", ["Terminal", "Nonterminal"], key=f"{instance_id}_q2")
    if st.button("Check", key=f"{instance_id}_check"):
        correct = q1 == "Nonterminal" and q2 == "Terminal"
        st.success("Correct.") if correct else st.error("Not quite - a nonterminal is a placeholder still waiting to be expanded; a terminal is a real symbol that appears in the final string.")
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Distinguished terminals, nonterminals, productions, and the start symbol.")


def _render_derivation_tree(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    grammar = _grammar_for(config.get("grammar_ref", "a_or_b"))
    target = config.get("target_string", "aab")
    st.markdown("#### 🌳 The Derivation Tree")
    st.markdown(f"Generating `{target}` from `{grammar.start}`.")
    choices = []
    prefix, nt = "", grammar.start
    for c in target[:-1]:
        prod = next(p for p in grammar.productions_for(nt) if p.terminal == c and p.rhs_nonterminal is not None)
        choices.append(prod)
        prefix, nt = g.apply_production(prefix, nt, prod)
    if nt is not None:
        last = next(p for p in grammar.productions_for(nt) if p.terminal == target[len(prefix):] and p.rhs_nonterminal is None)
        choices.append(last)
    tree = g.build_derivation_tree(grammar, choices)
    fig = gtg.render_derivation_tree_figure(tree)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_tree")
    st.caption("Green squares are terminals (final symbols); blue circles are nonterminals still awaiting expansion.")
    if st.button("I understand this derivation tree", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Inspected a genuine branching derivation tree.")


def _render_generation_conveyor(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    grammar = _grammar_for(config.get("grammar_ref", "ends_in_1"))
    state = _deriv_state(instance_id)
    st.markdown("#### 🎞️ Generation Conveyor")
    steps = g.derive(grammar, state["choices"])
    st.markdown("**START SYMBOL → CURRENT FORM → CHOSEN PRODUCTION → NEW FORM → FINAL STRING**")
    rows = []
    for i, step in enumerate(steps):
        prod_text = step.production_used.text() if step.production_used else "—"
        form = f"{step.sentential_prefix}{step.active_nonterminal or ''}"
        rows.append(f"Step {i} | production: {prod_text} | form: {form}")
    st.code("\n".join(rows), language=None)
    current_nt = steps[-1].active_nonterminal
    if current_nt is not None:
        options = grammar.productions_for(current_nt)
        choice = st.radio("Next production:", options, format_func=lambda p: p.text(), key=f"{instance_id}_next")
        if st.button("Apply", key=f"{instance_id}_apply"):
            state["choices"].append(choice)
            _mark(instance_id)
            st.rerun()
    else:
        st.success(f"Final string generated: `{g.generated_string(steps)}` — the grammar GENERATES; it never consumes an input.")
    if st.button("Restart", key=f"{instance_id}_restart"):
        state["choices"] = []
        st.rerun()
    if is_complete(instance_id):
        st.caption("✓ Watched a grammar generate a string, step by step - contrast this with a DFA/NFA consuming one.")


_FORM_CHECK_ITEMS = [
    ("S", ["a", "B"], True),
    ("S", ["A", "B"], False),
    ("S", ["B", "a"], False),
    ("S", ["a", "b"], False),
    ("S", ["a"], True),
    ("S", ["ε"], True),
]


def _render_regular_form_check(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ✅ Is This Production in the Right-Linear Form Used Here?")
    nonterminals = {"A", "B", "S"}
    idx = config.get("item_index", 0)
    lhs, rhs, _ = _FORM_CHECK_ITEMS[idx % len(_FORM_CHECK_ITEMS)]
    st.markdown(f"Production: `{lhs} → {''.join(rhs)}`")
    guess = st.radio("Your assessment:", ["Valid right-linear form", "Not in this right-linear form"], key=f"{instance_id}_guess")
    if st.button("Check", key=f"{instance_id}_check"):
        ok, explanation = g.validate_production(lhs, rhs, nonterminals)
        matches_guess = (guess == "Valid right-linear form") == ok
        (st.success if matches_guess else st.warning)(explanation)
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Used the validator's structural explanation, not a bare 'not regular.'")


def _construction_state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(f"{_NAMESPACE}_construction", {}).setdefault(
        instance_id, {"nonterminals": "", "terminals": "", "productions": [], "start": "", "created": False},
    )


def _render_construction(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    target_ref = config.get("target_ref", "ends_in_1")
    target_desc = lp.LANGUAGE_DESCRIPTIONS[target_ref]
    predicate = lp.LANGUAGE_PREDICATES[target_ref]
    alphabet = lp.LANGUAGE_ALPHABETS[target_ref]
    state = _construction_state(instance_id)

    st.markdown("#### 🏗️ Build Your Own Regular Grammar")
    st.markdown(f"**Target language:** {target_desc}")

    if not state["created"]:
        nts = st.text_input("Nonterminal names (comma-separated):", value=state["nonterminals"], key=f"{instance_id}_nts")
        ts = st.text_input(f"Terminal symbols (should match Σ = {{{', '.join(alphabet)}}}):", value=",".join(alphabet), key=f"{instance_id}_ts")
        start = st.text_input("Start symbol:", key=f"{instance_id}_start")
        if st.button("Create grammar skeleton", key=f"{instance_id}_create") and nts.strip() and start.strip():
            state["nonterminals"] = nts
            state["terminals"] = ts
            state["start"] = start.strip()
            state["created"] = True
            st.rerun()
        return

    nonterminals = [n.strip() for n in state["nonterminals"].split(",") if n.strip()]
    terminals = [t.strip() for t in state["terminals"].split(",") if t.strip()]
    st.markdown(f"Nonterminals: {{{', '.join(nonterminals)}}} · Terminals: {{{', '.join(terminals)}}} · Start: `{state['start']}`")

    st.markdown("**Add a production:**")
    col1, col2, col3 = st.columns(3)
    lhs = col1.selectbox("LHS:", nonterminals, key=f"{instance_id}_lhs")
    rhs_kind = col2.selectbox("RHS shape:", ["terminal + nonterminal", "terminal only", "ε"], key=f"{instance_id}_kind")
    if rhs_kind == "terminal + nonterminal":
        t = col3.selectbox("terminal:", terminals, key=f"{instance_id}_t1")
        nt = st.selectbox("then nonterminal:", nonterminals, key=f"{instance_id}_nt1")
        rhs_tokens = [t, nt]
    elif rhs_kind == "terminal only":
        t = col3.selectbox("terminal:", terminals, key=f"{instance_id}_t2")
        rhs_tokens = [t]
    else:
        rhs_tokens = ["ε"]
    if st.button("Add production", key=f"{instance_id}_add"):
        state["productions"].append((lhs, rhs_tokens))
        st.rerun()

    if state["productions"]:
        st.markdown("**Your productions:**")
        for i, (plhs, prhs) in enumerate(state["productions"]):
            c1, c2 = st.columns([5, 1])
            c1.markdown(f"`{plhs} → {''.join(prhs)}`")
            if c2.button("✕", key=f"{instance_id}_rm_{i}"):
                state["productions"].pop(i)
                st.rerun()

    grammar, errors = g.build_grammar(nonterminals, terminals, state["productions"], state["start"])
    if errors:
        for e in errors:
            st.error(e)
        return
    if grammar is None or not state["productions"]:
        st.info("Add at least one production to test your grammar.")
        return

    st.success("Every production fits the right-linear form used in this course.")
    strings, truncated = g.generate_bounded(grammar, max_depth=8, max_count=30)
    st.markdown(f"**Bounded generated strings** (depth ≤ 8{', truncated' if truncated else ''}): {', '.join(f'`{s}`' for s in strings) or '(none yet)'}")

    mismatches = [s for s in strings if not predicate(s)]
    if mismatches:
        st.error(f"Your grammar also generates strings outside the target language: {', '.join(mismatches[:5])}")
    else:
        st.success("Every generated string (within the bound) matches the target language.")

    if st.button("Check my grammar against the target language", key=f"{instance_id}_verify"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Built and tested your own regular grammar.")


def _render_bounded_sample(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    grammar = _grammar_for(config.get("grammar_ref", "ends_in_1"))
    st.markdown("#### 🎲 Bounded Language Sample")
    depth = st.slider("Maximum derivation depth:", 2, 12, 6, key=f"{instance_id}_depth")
    if st.button("Generate", key=f"{instance_id}_gen"):
        strings, truncated = g.generate_bounded(grammar, max_depth=depth, max_count=20)
        st.code("\n".join(strings) or "(none)", language=None)
        if truncated:
            st.warning("Bounded: some branches were cut off at this depth before completing - not every generatable string is shown.")
        else:
            st.caption("Bounded sample (not necessarily every string the grammar could ever generate at greater depth).")
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Generated a bounded sample and saw the truncation caveat.")


def _render_grammar_vs_regex(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    from components.theory_of_computation import toc_regex_model as r

    grammar = g.GRAMMAR_A_OR_B
    regex_node = r.parse(r.REGEX_A_STAR_B)
    st.markdown("#### 🔍 Same Language, Two Views")
    st.markdown("**Regex** (pattern-focused): `a*b`")
    st.markdown("**Grammar** (generation-focused): " + "  ·  ".join(f"`{p.text()}`" for p in grammar.productions))
    grammar_strings, _ = g.generate_bounded(grammar, max_depth=8, max_count=10)
    regex_strings = r.bounded_samples(regex_node, ["a", "b"], max_length=8, max_count=10)
    st.markdown(f"**Grammar-generated samples:** {', '.join(grammar_strings)}")
    st.markdown(f"**Regex-matched samples:** {', '.join(regex_strings)}")
    st.info(
        "These appear to describe the same language in our tested examples; later we will learn systematic "
        "conversion methods. Matching a bounded sample does not by itself prove the two descriptions are exactly "
        "equivalent."
    )
    if st.button("I see how these compare", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Compared a regex and a grammar describing the same language.")
