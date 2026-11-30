"""Arc 8 capstone, Mission 8.7 ("The Regularity Case Files") - dispatched
by config["mode"].

Five fresh cases (A-E), none reused verbatim from Arc 8's own teaching
examples, each requiring the learner to select and apply the CORRECT
tool: direct construction, the Pumping Lemma, a closure argument, a
decision procedure, or - deliberately - the discipline to say "insufficient
information" rather than guess (spec's explicit anti-pattern: cases must
not be solvable by recognizing a familiar textbook example).

Case A: length divisible by 3            -> direct DFA construction (regular)
Case B: L = {ww : w in {a,b}*}           -> Pumping Lemma (non-regular)
Case C: (even # of 1s) OR (ends in 1 AND even # of 0s)  -> closure (regular)
Case D: are two given machines equivalent? -> decision procedure
Case E: one surviving pumping witness, nothing else -> insufficient information
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file, dfa_graph
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import toc_closure_model as cm
from components.theory_of_computation import toc_decision_model as dec
from components.theory_of_computation import toc_pumping_model as pm
from components.theory_of_computation import toc_model as m

_NAMESPACE = "regularity_case_files"
_STATE_KEY = f"{_NAMESPACE}_local_state"

TOOLS = [
    "Direct DFA construction",
    "Pumping Lemma (non-regularity proof)",
    "Closure property argument",
    "Decision procedure (emptiness/equivalence/inclusion/etc.)",
    "Insufficient information - cannot classify from what's given",
]

_DFA_LEN_MOD3 = dm.DFA(
    states=["R0", "R1", "R2"], alphabet=["0", "1"],
    transitions={(f"R{i}", sym): f"R{(i + 1) % 3}" for i in range(3) for sym in ("0", "1")},
    start="R0", accept={"R0"},
    meanings={"R0": "length so far is 0 mod 3", "R1": "length so far is 1 mod 3", "R2": "length so far is 2 mod 3"},
)


def _is_ww(w: str) -> bool:
    n = len(w)
    if n % 2 != 0:
        return False
    half = n // 2
    return w[:half] == w[half:]


_CASE_B_WITNESS, _CASE_B_P = "aaabaaab", 3

_UNION_A = dm.ALL_REFERENCE_DFAS["case_a"]           # even number of 1s
_UNION_B = dm.ALL_REFERENCE_DFAS["combined_even0_end1"]  # ends in 1, even number of 0s
_EQUIV_A = dm.ALL_REFERENCE_DFAS["case_a"]
_EQUIV_B = dm.ALL_REFERENCE_DFAS["combined_even0_end1"]

CASE_A = m.LanguageCase(
    id="case8_lenmod3", case_number="#017", title="Length Divisible by Three",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "length-divisible-by-3 (placeholder, see module docstring)"}),
    specimens=["", "000", "0", "01", "011", "010101", "1", "11"],
)
CASE_B = m.LanguageCase(
    id="case8_ww", case_number="#018", title="Repeated Halves",
    alphabet=["a", "b"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "ww-repeated-halves (placeholder, see module docstring)"}),
    specimens=["", "abab", "aa", "bb", "ab", "aabaab", "abba"],
)
CASE_C = m.LanguageCase(
    id="case8_union", case_number="#019", title="Even Ones, or Even Zeros Ending in One",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "union-of-two-regular-properties (placeholder, see module docstring)"}),
    specimens=["", "11", "01", "0011", "010", "1", "0"],
)
CASE_D = m.LanguageCase(
    id="case8_equivtest", case_number="#020", title="Are These Two Machines the Same?",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "equivalence-comparison (placeholder, see module docstring)"}),
    specimens=["", "1", "11", "01", "0011"],
)
CASE_E = m.LanguageCase(
    id="case8_insufficient", case_number="#021", title="One Witness Is Not Enough",
    alphabet=["0", "1"],
    hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "insufficient-information (placeholder, see module docstring)"}),
    specimens=[],
)

ALL_CAPSTONE_CASES = {c.id: c for c in (CASE_A, CASE_B, CASE_C, CASE_D, CASE_E)}


def _state(instance_id: str) -> dict[str, Any]:
    return st.session_state.setdefault(_STATE_KEY, {}).setdefault(instance_id, {})


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "case_a_classify")
    dispatch = {
        "case_a_classify": _render_case_a,
        "case_b_classify": _render_case_b,
        "case_c_classify": _render_case_c,
        "case_d_classify": _render_case_d,
        "case_e_classify": _render_case_e,
        "tool_selection_synthesis": _render_tool_selection_synthesis,
        "structured_defense": _render_structured_defense,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown regularity_case_files mode: '{mode}'")
        return
    for c in ALL_CAPSTONE_CASES.values():
        case_file.ensure_case(c, arc_label="Arc 8")
    renderer(config)


def _classify_stage(instance_id: str, case: m.LanguageCase, prompt: str, correct_tool: str,
                     verify_fn) -> None:
    st.markdown(prompt)
    tool = st.selectbox("Correct tool:", TOOLS, key=f"{instance_id}_tool", index=None)
    if st.button("Check", key=f"{instance_id}_check") and tool is not None:
        if tool == correct_tool:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.record_arc8_claim(case.id, f"Classified via: {correct_tool}")
            st.success("Correct tool selected.")
            verify_fn()
        else:
            st.warning("Reconsider - look again at what the case is actually asking you to determine.")

    if is_complete(instance_id):
        st.caption(f"✓ Correctly identified the tool for {case.title}.")


# --- 8.7.1: Case A - length divisible by 3 (direct construction) -----------


def _render_case_a(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "casea")
    st.markdown("#### 📁 Case A: Length Divisible by Three")

    def verify():
        st.plotly_chart(dfa_graph.render_figure(_DFA_LEN_MOD3), use_container_width=True, key=f"{instance_id}_g")
        for w in ["", "000", "01", "010101"]:
            st.caption(f"`{w}` (length {len(w)}): machine says {dm.accepts(_DFA_LEN_MOD3, w)}, "
                       f"actual length%3==0: {len(w) % 3 == 0}")

    _classify_stage(instance_id, CASE_A,
                     "L = strings over {0,1} whose length is a multiple of 3.",
                     "Direct DFA construction", verify)


# --- 8.7.2: Case B - ww (Pumping Lemma) --------------------------------------


def _render_case_b(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "caseb")
    st.markdown("#### 📁 Case B: Repeated Halves")

    def verify():
        res = pm.check_non_regularity_proof(_CASE_B_WITNESS, _CASE_B_P, _is_ww, max_i=6)
        st.markdown(f"Witness `{_CASE_B_WITNESS}` (p={_CASE_B_P}): {res.total_decompositions} valid decompositions, "
                    f"all_broken = **{res.all_broken}**.")

    _classify_stage(instance_id, CASE_B,
                     "L = { ww : w ∈ {a,b}* } - every string that is some string immediately repeated.",
                     "Pumping Lemma (non-regularity proof)", verify)


# --- 8.7.3: Case C - union of two regular properties (closure) --------------


def _render_case_c(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "casec")
    st.markdown("#### 📁 Case C: Even Ones, or Even Zeros Ending in One")

    def verify():
        result = cm.union_dfa(_UNION_A, _UNION_B)
        st.markdown(f"Union machine built: {len(result.dfa.states)} reachable states.")
        for w in ["", "11", "0011", "010"]:
            st.caption(f"`{w}`: union accepts = {dm.accepts(result.dfa, w)}")

    _classify_stage(instance_id, CASE_C,
                     "L = (strings with an even number of 1s) ∪ (strings ending in 1 with an even number of 0s). "
                     "Both pieces are already-known regular languages.",
                     "Closure property argument", verify)


# --- 8.7.4: Case D - equivalence (decision procedure) -----------------------


def _render_case_d(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "cased")
    st.markdown("#### 📁 Case D: Are These Two Machines the Same?")
    st.markdown("You are given two existing machines: 'even number of 1s' and 'ends in 1 with an even number of 0s'. "
                "Are they equivalent?")

    def verify():
        r = dec.check_equivalence(_EQUIV_A, _EQUIV_B)
        st.markdown(f"Equivalent: **{r.equivalent}**. Witness: `{r.witness}` "
                    f"(independently verified: {r.witness_verified_independently})")

    _classify_stage(instance_id, CASE_D,
                     "Determine whether two ALREADY-BUILT machines accept the same language.",
                     "Decision procedure (emptiness/equivalence/inclusion/etc.)", verify)


# --- 8.7.5: Case E - insufficient information -------------------------------


def _render_case_e(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "casee")
    st.markdown("#### 📁 Case E: One Witness Is Not Enough")
    st.markdown(
        "An unfamiliar language L is described only by: 'a colleague tried ONE witness string with the Pumping "
        "Lemma, and every decomposition they tried survived pumping.' No DFA has been built. No closure argument "
        "has been made. No other witness has been tried."
    )

    def verify():
        st.info("Nothing here rules in or rules out regularity. The correct move is to gather more evidence "
                "(build a machine, try a different witness, or find a closure argument) - not to guess.")

    _classify_stage(instance_id, CASE_E,
                     "What can you conclude about L right now?",
                     "Insufficient information - cannot classify from what's given", verify)


# --- 8.7.6: tool-selection synthesis across all 5 -----------------------------


def _render_tool_selection_synthesis(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "synthesis")
    st.markdown("#### 🧭 Match Every Case to Its Tool")
    cases = [CASE_A, CASE_B, CASE_C, CASE_D, CASE_E]
    correct = [
        "Direct DFA construction",
        "Pumping Lemma (non-regularity proof)",
        "Closure property argument",
        "Decision procedure (emptiness/equivalence/inclusion/etc.)",
        "Insufficient information - cannot classify from what's given",
    ]
    picks = [st.selectbox(f"{c.title}:", TOOLS, key=f"{instance_id}_{c.id}", index=None) for c in cases]
    if st.button("Check all", key=f"{instance_id}_check"):
        if picks == correct:
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("All correct - you correctly transferred tool selection across five unfamiliar cases.")
        else:
            st.warning("Some are off - reconsider each case's actual demand, not its surface appearance.")

    if is_complete(instance_id):
        st.caption("✓ Correctly matched every case to its tool.")


# --- 8.7.7: structured final defense -----------------------------------------


def _render_structured_defense(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "defense")
    st.markdown("#### 🗂️ Final Case Defense")
    text = st.text_area(
        "Across all five cases, what determined which tool was correct - the SURFACE FORM of the language, "
        "or something deeper? Defend your answer.",
        key=f"{instance_id}_defense", height=120,
    )
    if st.button("Submit final defense", key=f"{instance_id}_submit") and text.strip():
        for c in ALL_CAPSTONE_CASES.values():
            case_file.set_arc8_final_case_defense(c.id, text.strip())
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        st.success("Final defense recorded across all five cases.")

    if is_complete(instance_id):
        st.caption("✓ Submitted the structured final defense.")
    for c in ALL_CAPSTONE_CASES.values():
        case_file.render_summary(c.id)
