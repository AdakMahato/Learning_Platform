"""Arc 11, Mission 11.5 ("Make Every Step Start With a Terminal") -
dispatched by config["mode"].

Greibach Normal Form, kept deliberately CONCEPTUAL (spec's own
instruction: "do not spend more implementation effort here than
necessary to teach the concept"). The GNF Lens's primary job is
CLASSIFICATION (a fully general, always-correct `is_gnf`), never
confusing "starts with a terminal" with "contains a terminal somewhere"
(spec misconception #15). GNF conversion is explicitly scope-limited and
honest about it - see `toc_cfg_transform.convert_to_gnf`'s own docstring.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_cfg_engine as e
from components.theory_of_computation import toc_cfg_model as m
from components.theory_of_computation import toc_cfg_transform as t
from components.theory_of_computation import toc_finite_memory_model as fm

_NAMESPACE = "gnf_lens"
_STATE_KEY = f"{_NAMESPACE}_local_state"
_CASE = fm.CASE_BALANCED_PARENS


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "gnf_definition")
    dispatch = {
        "gnf_definition": _render_gnf_definition,
        "gnf_lens_classify_basic": _render_classify_basic,
        "gnf_lens_classify_tricky": _render_classify_tricky,
        "cnf_vs_gnf_compare": _render_cnf_vs_gnf_compare,
        "gnf_conversion_demo": _render_conversion_demo,
        "gnf_left_recursion_scope": _render_left_recursion_scope,
        "gnf_verify": _render_gnf_verify,
        "misconception_recap": _render_misconception_recap,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown gnf_lens mode: '{mode}'")
        return
    case_file.ensure_case(_CASE, arc_label="Arc 11")
    renderer(config)


def _render_gnf_definition(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "definition")
    st.markdown("#### 📖 Greibach Normal Form")
    st.markdown("**`A → a α`** - a single leading TERMINAL, followed by zero or more nonterminals.")
    st.markdown("Every productive step in a GNF derivation produces exactly one terminal symbol.")
    if st.button("I understand the GNF shape", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Learned the GNF production shape.")


def _render_classify_basic(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "classifybasic")
    st.markdown("#### 🔎 GNF Lens: Classify These")
    items = [("A → aBC", True), ("A → b", True), ("A → aB", True), ("A → BC", False)]
    answers = {}
    for i, (text, _) in enumerate(items):
        answers[text] = st.radio(f"`{text}`:", ["Valid GNF-shaped", "Invalid"], key=f"{instance_id}_{i}", index=None)
    if st.button("Check", key=f"{instance_id}_check") and all(answers.values()):
        correct = all((answers[text] == "Valid GNF-shaped") == expected for text, expected in items)
        if correct:
            _mark(instance_id)
            st.success("All correct - every valid one begins with a terminal.")
        else:
            st.warning("Check the FIRST symbol of each right-hand side.")
    if is_complete(instance_id):
        st.caption("✓ Classified basic productions by GNF shape.")


def _render_classify_tricky(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "classifytricky")
    st.markdown("#### 🕵️ The Tricky Ones")
    st.markdown("`A → Ba` contains a terminal - but does it BEGIN with one?")
    choice = st.radio("Is `A → Ba` valid GNF?", ["Yes - it contains a terminal.", "No - it doesn't BEGIN with a terminal."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - GNF requires the FIRST symbol to be a terminal, not merely 'contains a terminal somewhere.'")
        else:
            st.warning("Look at the FIRST symbol specifically: is it 'B' or 'a'?")
    if is_complete(instance_id):
        st.caption("✓ Distinguished 'begins with a terminal' from 'contains a terminal somewhere.'")


def _render_cnf_vs_gnf_compare(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "compare")
    st.markdown("#### ⚖️ CNF vs GNF")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**CNF:**")
        st.code("A → BC", language=None)
    with col2:
        st.markdown("**GNF:**")
        st.code("A → a α", language=None)
    choice = st.radio("Are CNF and GNF basically the same restriction?", ["Yes, essentially the same.", "No - CNF restricts to exactly two nonterminals or one terminal; GNF requires a LEADING terminal."],
                       key=f"{instance_id}_choice", index=None)
    if st.button("Check", key=f"{instance_id}_check") and choice is not None:
        if choice.startswith("No"):
            _mark(instance_id)
            st.success("Correct - they are genuinely different restrictions serving different purposes.")
        else:
            st.warning("Compare the two shapes directly - do they require the same thing?")
    if is_complete(instance_id):
        st.caption("✓ Distinguished CNF's shape from GNF's shape.")


def _render_conversion_demo(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "conversiondemo")
    st.markdown("#### 🔧 A Real GNF Conversion")
    g = m.build_grammar(["S", "A", "B"], ["a", "b"], [("S", ["A", "B"]), ("A", ["a"]), ("B", ["b"])], "S")[0]
    st.markdown("CNF grammar: " + " · ".join(f"`{p.text()}`" for p in g.productions))
    if st.button("Convert to GNF", key=f"{instance_id}_convert"):
        gnf, msg = t.convert_to_gnf(g)
        st.session_state[f"{_STATE_KEY}_result_{instance_id}"] = (gnf, msg)
        if gnf is not None:
            _mark(instance_id)
    result = st.session_state.get(f"{_STATE_KEY}_result_{instance_id}")
    if result:
        gnf, msg = result
        st.info(msg)
        if gnf is not None:
            st.markdown("GNF grammar: " + " · ".join(f"`{p.text()}`" for p in gnf.productions))
            ok, _ = t.is_gnf(gnf)
            st.markdown(f"is_gnf check: {'✅ valid' if ok else '❌ invalid'}")
            orig_gen = e.generate_bounded(g, max_depth=8, max_states=500, max_results=8)
            gnf_gen = e.generate_bounded(gnf, max_depth=8, max_states=500, max_results=8)
            st.markdown(f"Bounded-language evidence: original={orig_gen.strings}, GNF={gnf_gen.strings}")
            case_file.set_arc11_gnf_evidence(_CASE.id, True, "Converted a non-left-recursive CNF grammar to GNF.")
    if is_complete(instance_id):
        st.caption("✓ Ran a real, verified GNF conversion.")


def _render_left_recursion_scope(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "leftrecursion")
    st.markdown("#### 🚧 A Grammar Our Converter Honestly Refuses")
    g = m.build_grammar(["S", "A"], ["a"], [("S", ["S", "A"]), ("S", ["a"]), ("A", ["a"])], "S")[0]
    st.markdown("Grammar (left-recursive): " + " · ".join(f"`{p.text()}`" for p in g.productions))
    if st.button("Try to convert to GNF", key=f"{instance_id}_convert"):
        has_lr = t.has_left_recursion(g)
        gnf, msg = t.convert_to_gnf(g)
        st.session_state[f"{_STATE_KEY}_lr_{instance_id}"] = (has_lr, gnf, msg)
        _mark(instance_id)
    result = st.session_state.get(f"{_STATE_KEY}_lr_{instance_id}")
    if result:
        has_lr, gnf, msg = result
        st.markdown(f"Left recursion detected: {has_lr}")
        st.info(msg)
        st.markdown("Notice: the engine returns `None` and an honest explanation, rather than ever emitting an incorrect 'GNF' grammar.")
    if is_complete(instance_id):
        st.caption("✓ Saw the GNF converter honestly refuse an out-of-scope grammar rather than emit a wrong answer.")


def _render_gnf_verify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "gnfverify")
    st.markdown("#### ✅ Construct Your Own GNF Production")
    lhs = st.text_input("Nonterminal (LHS):", value="A", key=f"{instance_id}_lhs")
    rhs = st.text_input("Right-hand side (space-separated symbols, terminal first):", value="a B C", key=f"{instance_id}_rhs")
    if st.button("Check with is_gnf-style rule", key=f"{instance_id}_check"):
        tokens = rhs.split()
        # a minimal single-production grammar just to run the real is_gnf() check
        nts = {sym for sym in tokens if sym.isupper()} | {lhs}
        ts = {sym for sym in tokens if not sym.isupper()}
        g, errors = m.build_grammar(list(nts), list(ts), [(lhs, tokens)], lhs)
        if g is None:
            st.warning(f"Structurally invalid: {errors}")
        else:
            ok, viol = t.is_gnf(g)
            if ok:
                _mark(instance_id)
                st.success("Correct - this production is GNF-shaped.")
            else:
                st.warning("; ".join(viol))
    if is_complete(instance_id):
        st.caption("✓ Constructed and verified your own GNF-shaped production.")


def _render_misconception_recap(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "recap")
    st.markdown("#### 🔁 Recap")
    q1 = st.radio("GNF is basically the same restriction as CNF:", ["True", "False"], key=f"{instance_id}_q1", index=None)
    q2 = st.radio("GNF means the right-hand side contains a terminal SOMEWHERE:", ["True", "False"], key=f"{instance_id}_q2", index=None)
    if st.button("Check", key=f"{instance_id}_check") and q1 and q2:
        if q1 == "False" and q2 == "False":
            _mark(instance_id)
            st.success("Correct on both counts.")
        else:
            st.warning("Both statements are FALSE - review the GNF Lens stages above.")
    if is_complete(instance_id):
        st.caption("✓ Recapped the two most common GNF misconceptions.")
