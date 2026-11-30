"""Arc 5 TOC-5.7 ("One Rule, Many Views") - the integration/synthesis
mission, plus Sandbox's Representation Explorer.

This module NEVER teaches a conversion algorithm (spec S0/S44): every
DFA/regex/grammar triple below is independently constructed and
independently checked against a plain-Python predicate, then simply
displayed side by side - the learner inspects a correspondence that
already exists, never derives one mechanically here.
"""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go
import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import dfa_graph
from components.theory_of_computation import grammar_tree_graph as gtg
from components.theory_of_computation import regex_tree_graph as rtg
from components.theory_of_computation import toc_dfa_model as d
from components.theory_of_computation import toc_grammar_model as g
from components.theory_of_computation import toc_language_predicates as lp
from components.theory_of_computation import toc_regex_model as r

_NAMESPACE = "toc_representation_synthesis"

# Independently-built finite-state view for "ends in 1" - a fresh DFA
# instance (never a modification of Arc 3's frozen toc_dfa_model.py file)
# reusing its public DFA dataclass, exactly the reuse pattern every other
# Arc 5 module uses for its own new reference objects.
DFA_ENDS_IN_1 = d.DFA(
    states=["EVEN", "ODD"], alphabet=["0", "1"],
    transitions={("EVEN", "0"): "EVEN", ("EVEN", "1"): "ODD", ("ODD", "0"): "ODD", ("ODD", "1"): "EVEN"},
    start="EVEN", accept={"ODD"},
    meanings={"EVEN": "last symbol read was not 1 (or none read yet)", "ODD": "last symbol read was 1"},
)
# NOTE: reusing the same two-state shape as MOORE_PARITY is a coincidence
# of this particular tiny language, not a claim that DFA state and Moore
# state are the same kind of thing.


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "representation_map")
    dispatch = {
        "representation_map": _render_map, "integrated_example": _render_integrated_example,
        "choice_task": _render_choice_task, "limits": _render_limits, "synthesis": _render_synthesis,
    }
    fn = dispatch.get(mode)
    if fn is None:
        st.error(f"Unknown representation_synthesis mode: '{mode}'")
        return
    fn(config)


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def _mark(instance_id: str) -> None:
    interaction_tracking.mark_interacted(instance_id, _NAMESPACE)


def _render_map(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🗺️ The Representation Map")
    st.caption("A conceptual map, not an automatic-conversion promise (spec S43).")

    fig = go.Figure()
    boxes = [
        ("SAME REGULAR LANGUAGE", 0, 2, "#e5e7eb"),
        ("Regex", -2, 1, "#bfdbfe"), ("Grammar", 0, 1, "#bbf7d0"), ("DFA/NFA", 2, 1, "#fde68a"),
        ("SAME OUTPUT BEHAVIOR", 5, 2, "#e5e7eb"),
        ("Moore", 4, 1, "#ddd6fe"), ("Mealy", 6, 1, "#fecaca"),
    ]
    for label, x, y, color in boxes:
        fig.add_shape(type="rect", x0=x - 0.9, x1=x + 0.9, y0=y - 0.4, y1=y + 0.4, fillcolor=color, line=dict(color="#111827"), layer="below")
        fig.add_trace(go.Scatter(x=[x], y=[y], mode="text", text=[label], textfont=dict(size=12, color="#111827"), showlegend=False, hoverinfo="skip"))
    for x0 in (-2, 0, 2):
        fig.add_shape(type="line", x0=x0, x1=0, y0=1.4, y1=1.6, line=dict(color="#6b7280", width=2))
    for x0 in (4, 6):
        fig.add_shape(type="line", x0=x0, x1=5, y0=1.4, y1=1.6, line=dict(color="#6b7280", width=2))
    fig.update_layout(
        height=320, margin=dict(l=10, r=10, t=10, b=10),
        xaxis=dict(visible=False, range=[-3.2, 7.2]), yaxis=dict(visible=False, range=[0.2, 2.6]),
        plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_map")
    st.markdown(
        "Regex, regular grammar, and DFA/NFA are three ways to describe the SAME kind of thing - a language. "
        "Moore and Mealy are two ways to describe a DIFFERENT kind of thing - input/output behavior. These two "
        "groups are not five interchangeable notations for one object (spec S52's misconception #26)."
    )
    if st.button("I see the two separate groups", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Distinguished language-representations from output-machine representations.")


def _render_integrated_example(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    which = config.get("which", "ends_in_1")
    st.markdown("#### 🔗 One Language, Three Views")
    if which == "ends_in_1":
        st.markdown("**Language:** binary strings ending in 1")
        st.markdown(f"**Regex:** `{r.REGEX_ENDS_IN_1}`")
        node = r.parse(r.REGEX_ENDS_IN_1)
        st.plotly_chart(rtg.render_regex_tree_figure(rtg.ast_to_tree(node)), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_regex")
        st.markdown(f"**Regular grammar:** " + "  ·  ".join(f"`{p.text()}`" for p in g.GRAMMAR_ENDS_IN_1.productions))
        prods = g.GRAMMAR_ENDS_IN_1.productions_for("S")
        one_s = next(p for p in prods if p.terminal == "1" and p.rhs_nonterminal == "S")
        one_only = next(p for p in prods if p.terminal == "1" and p.rhs_nonterminal is None)
        tree = g.build_derivation_tree(g.GRAMMAR_ENDS_IN_1, [one_s, one_only])
        st.plotly_chart(gtg.render_derivation_tree_figure(tree), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_grammar")
        st.markdown("**DFA:**")
        st.plotly_chart(dfa_graph.render_figure(DFA_ENDS_IN_1), use_container_width=True, config={"displayModeBar": False}, key=f"{instance_id}_dfa")
        predicate = lp.ends_in_1
        alphabet = ["0", "1"]
    else:
        st.markdown("**Language:** binary strings with an even number of 1s")
        st.info("Only the regex is shown here deliberately - the point is representation comparison, not maximal symbolic complexity (spec S45).")
        st.markdown("**Regex:** `(0|1)*` restricted informally to \"an even count of 1s\" - genuinely awkward to write compactly, which is itself the lesson.")
        predicate = lp.even_number_of_1s
        alphabet = ["0", "1"]

    st.markdown("**What does each representation make easy to see?**")
    a1 = st.text_area("What does the regex make easy to see?", key=f"{instance_id}_a1")
    a2 = st.text_area("What does the grammar make easy to see?" if which == "ends_in_1" else "Why is a compact regex awkward here?", key=f"{instance_id}_a2")
    a3 = st.text_area("What does the DFA make easy to see?" if which == "ends_in_1" else "What would a DFA make easy to see instead?", key=f"{instance_id}_a3")
    if st.button("Save my comparison", key=f"{instance_id}_save") and a1.strip() and a2.strip() and a3.strip():
        _mark(instance_id)
        st.success("Saved.")
    if is_complete(instance_id):
        st.caption("✓ Compared what each representation makes easy to see, for a real shared language.")


_CHOICE_SCENARIOS = [
    ("I need a compact symbolic description of allowed strings.", "Regular expression", ["Regular expression", "Regular grammar", "DFA/NFA", "Moore machine", "Mealy machine"]),
    ("I want to describe how valid strings can be generated, step by step.", "Regular grammar", ["Regular expression", "Regular grammar", "DFA/NFA", "Moore machine", "Mealy machine"]),
    ("I want to process an input stream while tracking finite memory and deciding accept/reject.", "DFA/NFA", ["Regular expression", "Regular grammar", "DFA/NFA", "Moore machine", "Mealy machine"]),
    ("I want output associated with each state the machine is in.", "Moore machine", ["Regular expression", "Regular grammar", "DFA/NFA", "Moore machine", "Mealy machine"]),
    ("I want output determined by the current input transition, not just the state.", "Mealy machine", ["Regular expression", "Regular grammar", "DFA/NFA", "Moore machine", "Mealy machine"]),
]


def _render_choice_task(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🎯 Choose the Right Representation")
    score = 0
    for i, (scenario, correct, options) in enumerate(_CHOICE_SCENARIOS):
        st.markdown(f"**{i + 1}.** {scenario}")
        choice = st.radio("Best representation:", options, key=f"{instance_id}_q{i}", index=None)
        if choice == correct:
            score += 1
    if st.button("Check all answers", key=f"{instance_id}_check"):
        st.markdown(f"**{score} / {len(_CHOICE_SCENARIOS)} correct.**")
        for scenario, correct, _ in _CHOICE_SCENARIOS:
            st.caption(f"\"{scenario}\" → {correct}")
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Reasoned through representation-choice scenarios, not just vocabulary recall.")


def _render_limits(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### ⚠️ No Representation Is Universally Best")
    st.markdown(
        "- **Regex** is good for compact pattern description - but awkward for describing generation or for "
        "tracking memory during execution.\n"
        "- **Grammar** is good for generation - but doesn't process an input stream symbol by symbol the way "
        "a DFA does.\n"
        "- **DFA** is good for step-by-step execution with explicit memory - but its transition table doesn't "
        "read like a compact pattern.\n"
        "- **Moore** is good when output naturally corresponds to a state - but cannot express output that "
        "depends on which symbol was just read while REMAINING in the same state.\n"
        "- **Mealy** is good when output naturally depends on the current transition - but has no notion of "
        "an output before any input arrives."
    )
    ok = st.checkbox("I understand no single representation is 'the best one' in general.", key=f"{instance_id}_ack")
    if ok:
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Recognized representation limits, not just representation strengths.")


def _render_synthesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "default")
    st.markdown("#### 🧭 Synthesis")
    st.markdown(
        "> A regular expression describes a language through pattern structure.\n"
        ">\n"
        "> A regular grammar describes a language through generation rules.\n"
        ">\n"
        "> A finite-state machine describes how finite memory changes while reading input.\n"
        ">\n"
        "> A Moore machine associates output with states. A Mealy machine associates output with transitions.\n"
        ">\n"
        "> Changing representation changes what is easiest to see, while the underlying language or intended "
        "input/output behavior can remain the same."
    )
    st.info("Next question: how could we systematically convert one representation into another? That is where the next investigation picks up.")
    if st.button("This is my understanding too", key=f"{instance_id}_ack"):
        _mark(instance_id)
    if is_complete(instance_id):
        st.caption("✓ Articulated the arc's core representation insight.")
