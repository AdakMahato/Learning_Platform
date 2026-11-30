"""Mission 4.2 "FIRST Radar": what tokens can possibly BEGIN a structure.

Also hosts the "FIRST & Nullable Observatory" Sandbox tool (mode
"first_nullable_observatory") and the signature FIRST Propagation Graph
visual (4.2.9's ForgeLang FIRST Observatory).

Modes via config["mode"]:
    "first_of_terminal"        - 4.2.1
    "first_of_nonterminal"     - 4.2.2
    "build_first_manually"     - 4.2.3
    "first_of_production_body" - 4.2.4
    "first_of_sequence"        - 4.2.5
    "nullable_changes_first"   - 4.2.6
    "multiple_nullable"        - 4.2.7
    "first_and_epsilon"        - 4.2.8
    "forgelang_observatory"    - 4.2.9
    "first_challenge"          - 4.2.10
    "first_debugging"          - 4.2.11
    "first_nullable_observatory" - Sandbox
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.compiler_construction.cc_arc3_grammar_model import EPSILON, Grammar, Production
from components.compiler_construction import cc_arc4_grammar_model as gm
from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc4_first_nullable_model as fn

_NAMESPACE = "cc_arc4_first_radar"
_G = sx.GRAMMAR


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode")
    dispatch = {
        "first_of_terminal": _render_first_of_terminal,
        "first_of_nonterminal": _render_first_of_nonterminal,
        "build_first_manually": _render_build_first_manually,
        "first_of_production_body": _render_first_of_production_body,
        "first_of_sequence": _render_first_of_sequence,
        "nullable_changes_first": _render_nullable_changes_first,
        "multiple_nullable": _render_multiple_nullable,
        "first_and_epsilon": _render_first_and_epsilon,
        "forgelang_observatory": _render_forgelang_observatory,
        "first_challenge": _render_first_challenge,
        "first_debugging": _render_first_debugging,
        "first_nullable_observatory": _render_observatory_sandbox,
    }
    fn_ = dispatch.get(mode)
    if fn_ is None:
        st.error(f"Unknown cc_arc4_first_radar mode: '{mode}'")
        return
    fn_(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


# --- 4.2.1: FIRST of a Terminal -----------------------------------------------


def _render_first_of_terminal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔵 FIRST of a Terminal")
    st.code("FIRST(INT) = { INT }", language=None)
    st.markdown("A terminal begins itself, and only itself - there is nothing to search for.")
    if st.button("I understand FIRST of a terminal", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ FIRST of a terminal is trivial: the terminal itself.")


# --- 4.2.2: FIRST of a Simple Nonterminal -------------------------------------


def _render_first_of_nonterminal(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧩 FIRST of a Simple Nonterminal")
    prods = _G.productions_for("factor")
    for p in prods:
        st.code(f"factor → {p.rhs_display()}   contributes: {p.rhs[0]}", language=None)
    st.success(f"FIRST(factor) = {{ {', '.join(sorted(sx.FIRST.first_sets['factor']))} }}")
    if st.button("I see each production's own contribution", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Derived FIRST(factor) from its three real productions.")


# --- 4.2.3: Build FIRST Manually ----------------------------------------------


def _render_build_first_manually(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🛠️ Build FIRST Manually")
    st.caption("Without looking back: which real ForgeLang terminals can begin `factor`?")
    options = sorted(_G.terminals)
    picked = st.multiselect("Select every terminal that can begin factor", options, key=f"{instance_id}_picked")
    if picked:
        expected = sx.FIRST.first_sets["factor"]
        if set(picked) == set(expected):
            st.success("Correct.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            missing = expected - set(picked)
            extra = set(picked) - expected
            msg = []
            if missing:
                msg.append(f"missing: {sorted(missing)}")
            if extra:
                msg.append(f"shouldn't be there: {sorted(extra)}")
            st.error("Not quite - " + "; ".join(msg))
    if is_complete(instance_id):
        st.caption("✓ Built FIRST(factor) from scratch, unaided.")


# --- 4.2.4: FIRST of a Production Body ----------------------------------------


def _render_first_of_production_body(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 📜 FIRST of a Production Body")
    p = _G.productions_for("declaration")[0]
    st.code(f"declaration → {p.rhs_display()}", language=None)
    seq = fn.first_of_sequence(p.rhs, _G, sx.FIRST.first_sets, sx.NULLABLE)
    st.markdown(f"**Step 1:** first symbol is `{p.rhs[0]}` - a terminal, so FIRST({p.rhs[0]}) = {{{p.rhs[0]}}}.")
    st.markdown(f"**Step 2:** `{p.rhs[0]}` is not nullable (it's a terminal), so the scan stops immediately.")
    st.success(f"FIRST(declaration's RHS) = {{ {', '.join(sorted(seq.first))} }}")
    if st.button("I see why this stops after one symbol", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Computed FIRST of a production body that stops at its very first (terminal) symbol.")


# --- 4.2.5: FIRST of a Sequence (generic algorithm) ---------------------------


def _render_first_of_sequence(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧮 FIRST of a Sequence")
    st.markdown("Generic rule: `A → B C D`. Walk left to right; add each symbol's non-ε FIRST contribution; only continue past a symbol if it is nullable.")
    NG = gm.NULLABLE_CHAIN_GRAMMAR
    nullable, first, _, _, _ = sx.full_pipeline(NG)
    seq = fn.first_of_sequence(("B", "C", "D"), NG, first.first_sets, nullable)
    step_idx = st.slider("Walk through the sequence one symbol at a time", 0, len(seq.steps), 0, key=f"{instance_id}_step")
    running = set()
    for i in range(step_idx):
        s = seq.steps[i]
        running |= s.contributed
        st.markdown(f"**Step {i+1}:** symbol `{s.symbol}` — FIRST({s.symbol}) = {{{', '.join(sorted(s.first_of_symbol))}}}. "
                    f"Add {{{', '.join(sorted(s.contributed))}}}. "
                    f"{'Nullable, so continue.' if s.symbol_nullable else 'NOT nullable, so stop here.'}")
    if step_idx == len(seq.steps):
        st.success(f"FIRST(BCD) = {{ {', '.join(sorted(seq.first))} }} (ε excluded: D is not nullable, so the scan always stops before running out of symbols)")
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Walked the FIRST-of-sequence algorithm step by step.")


# --- 4.2.6: Nullable Changes FIRST --------------------------------------------


def _render_nullable_changes_first(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌀 Nullable Changes FIRST")
    small = Grammar(terminals=frozenset({"c"}), nonterminals=frozenset({"B", "C"}),
                     productions=(Production("B", ()), Production("C", ("c",))), start_symbol="B")
    nullable, first, _, _, _ = sx.full_pipeline(small)
    seq = fn.first_of_sequence(("B", "C"), small, first.first_sets, nullable)
    st.code("B → ε\nC → c", language=None)
    st.markdown("**Step 1:** FIRST(B) = {ε}. B contributes nothing real, but B IS nullable, so continue.")
    st.markdown("**Step 2:** FIRST(C) = {c}. Add c.")
    st.success(f"FIRST(B C) = {{ {', '.join(sorted(seq.first))} }}  (includes ε only if the WHOLE sequence can vanish - here C cannot, so ε is excluded)")
    if st.button("I see how B's nullability let the scan reach C", key=f"{instance_id}_ack"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Saw exactly how a nullable leading symbol changes a sequence's FIRST set.")


# --- 4.2.7: Multiple Nullable Symbols -----------------------------------------


def _render_multiple_nullable(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌀🌀 Multiple Nullable Symbols")
    NG = gm.NULLABLE_CHAIN_GRAMMAR
    nullable, first, _, _, _ = sx.full_pipeline(NG)
    st.code("A → B C D\nB → ε | b\nC → ε | c\nD → d", language=None)
    seq = fn.first_of_sequence(("B", "C", "D"), NG, first.first_sets, nullable)
    st.markdown("Perform every intermediate step yourself:")
    answers = []
    for i, s in enumerate(seq.steps):
        pick = st.multiselect(f"Step {i+1}: what does symbol `{s.symbol}` contribute (excluding ε)?",
                               sorted(NG.terminals), key=f"{instance_id}_step_{i}")
        answers.append(set(pick) == set(s.contributed))
    if st.button("Check my steps", key=f"{instance_id}_check"):
        if all(answers) and len(answers) == len(seq.steps):
            st.success(f"All correct. FIRST(A) = {{ {', '.join(sorted(first.first_sets['A']))} }}")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("At least one step's contribution is wrong - recheck each symbol's own FIRST set.")
    if is_complete(instance_id):
        st.caption("✓ Performed every intermediate step of a multi-nullable-symbol FIRST calculation.")


# --- 4.2.8: FIRST and ε -------------------------------------------------------


def _render_first_and_epsilon(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🌫️ FIRST and ε")
    st.info(f"`{EPSILON} ∈ FIRST(A)` means A can derive the empty string - A can disappear. "
            f"{EPSILON} is NEVER an input token and never appears at a real position in a token stream.")
    picked = st.radio(
        "Where would you see ε in an actual ForgeLang token stream?",
        ["Between two real tokens, marking a gap", "At the very end, like an extra token", "Nowhere - ε never appears in a token stream"],
        key=f"{instance_id}_pick", index=None,
    )
    if picked:
        if picked.startswith("Nowhere"):
            st.success("Correct - ε is a fact ABOUT the grammar (this symbol can vanish), never a token you'll find in real input.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("ε is not a token position - it never occurs in real input at all.")
    if is_complete(instance_id):
        st.caption("✓ Correctly distinguished ε (a grammar fact) from an actual input token.")


# --- 4.2.9: ForgeLang FIRST Observatory (signature: FIRST Propagation Graph) ---


def _render_first_propagation(nonterminal: str) -> None:
    prods = _G.productions_for(nonterminal)
    for p in prods:
        seq = sx.FIRST.contributions[p]
        st.markdown(f"**{p.lhs} → {p.rhs_display()}**")
        for i, step in enumerate(seq.steps):
            arrow = "→ continue (nullable)" if step.symbol_nullable else "→ stop"
            st.markdown(f"&nbsp;&nbsp;{i+1}. `{step.symbol}` contributes {{{', '.join(sorted(step.contributed)) or '(nothing)'}}} {arrow}")
        if not seq.steps:
            st.markdown("&nbsp;&nbsp;(ε production - contributes ε directly)")


def _render_forgelang_observatory(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔭 ForgeLang FIRST Observatory")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    st.success(f"FIRST({nt}) = {{ {', '.join(sorted(sx.FIRST.first_sets[nt])) or '(empty)'} }}")
    st.markdown(f"**Nullable?** {'Yes' if sx.NULLABLE.is_nullable(nt) else 'No'}")
    st.markdown("**Contributing productions and their propagation:**")
    _render_first_propagation(nt)
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.caption("✓ Inspected real FIRST sets, with full contribution/propagation evidence, for ForgeLang's actual grammar.")


def _render_observatory_sandbox(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🔭 FIRST & Nullable Observatory")
    st.caption("Inspect any ForgeLang nonterminal's real nullable status and FIRST set, with full propagation evidence.")
    nt = st.selectbox("Nonterminal", sorted(_G.nonterminals), key=f"{instance_id}_nt")
    st.success(f"FIRST({nt}) = {{ {', '.join(sorted(sx.FIRST.first_sets[nt])) or '(empty)'} }}")
    st.markdown(f"**Nullable?** {'Yes' if sx.NULLABLE.is_nullable(nt) else 'No'}")
    with st.expander("Nullable fixed-point iterations"):
        for it in sx.NULLABLE.iterations:
            st.markdown(f"Iteration {it.iteration}: added {list(it.newly_added) or '(none)'}")
    _render_first_propagation(nt)


# --- 4.2.10: FIRST Calculation Challenge --------------------------------------

_CHALLENGE_GRAMMAR = Grammar(
    terminals=frozenset({"w", "x", "y", "z"}),
    nonterminals=frozenset({"P", "Q", "R"}),
    productions=(
        Production("P", ("Q", "R")),
        Production("Q", ()),
        Production("Q", ("w",)),
        Production("R", ("x", "y")),
        Production("R", ("z",)),
    ),
    start_symbol="P",
)


def _render_first_challenge(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🏆 FIRST Calculation Challenge")
    st.caption("A grammar you haven't seen before:")
    st.code("\n".join(f"{p.lhs} → {p.rhs_display()}" for p in _CHALLENGE_GRAMMAR.productions), language=None)
    nullable, first, _, _, _ = sx.full_pipeline(_CHALLENGE_GRAMMAR)
    target = st.selectbox("Calculate FIRST for:", ["Q", "R", "P"], key=f"{instance_id}_target")
    picked = st.multiselect(f"FIRST({target}) =", sorted(_CHALLENGE_GRAMMAR.terminals | {EPSILON}), key=f"{instance_id}_picked_{target}")
    if picked:
        if set(picked) == set(first.first_sets[target]):
            st.success("Correct.")
            done = st.session_state.setdefault(f"{instance_id}_done", set())
            done.add(target)
            if {"P", "Q", "R"} <= done:
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error(f"Not quite. Expected: {{ {', '.join(sorted(first.first_sets[target]))} }}")
    if is_complete(instance_id):
        st.caption("✓ Correctly calculated FIRST for every nonterminal in an unfamiliar grammar.")


# --- 4.2.11: FIRST Debugging --------------------------------------------------


def _render_first_debugging(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🩺 FIRST Debugging")
    expected = sx.FIRST.first_sets["factor"]
    submitted = expected - {"IDENTIFIER"}
    st.markdown(f"Submitted (incorrect): FIRST(factor) = {{ {', '.join(sorted(submitted))} }}")
    st.code("\n".join(f"factor → {p.rhs_display()}" for p in _G.productions_for("factor")), language=None)
    picked = st.selectbox("Which production's contribution was missed?", [f"factor → {p.rhs_display()}" for p in _G.productions_for("factor")], key=f"{instance_id}_pick", index=None)
    if picked:
        if picked.endswith("IDENTIFIER"):
            st.success("Correct - `factor → IDENTIFIER` was left out, so IDENTIFIER never entered the submitted set.")
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        else:
            st.error("That production's contribution IS present in the submitted set - look for the one whose token is missing.")
    if is_complete(instance_id):
        st.caption("✓ Diagnosed a missing source rule behind an incorrect FIRST set, rather than just being told 'wrong'.")
