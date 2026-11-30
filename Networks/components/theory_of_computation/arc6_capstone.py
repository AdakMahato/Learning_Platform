"""Arc 6 capstone (Mission 6.6, "Run the Full Conversion Pipeline").

Language: binary strings formed by concatenating any number of the
two-symbol blocks '01' and '10' - i.e. L = (01|10)*. Deliberately NOT
reused from Arc 3/4/5 (those used parity/ends-in/contains-substring
languages; this is a block-repetition structure), and deliberately
directly expressible with union/concat/star alone (no intersection or
complement needed to obtain the STARTING regex), so the capstone's first
step is a real, honest regex-writing task rather than something that
secretly requires an untaught operator.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import toc_regex_model as rx
from components.theory_of_computation import toc_nfa_model as nm
from components.theory_of_computation import toc_dfa_model as dm
from components.theory_of_computation import nfa_graph, dfa_graph, gnfa_graph
from components.theory_of_computation import regex_tree_graph as rtg
from components.theory_of_computation.toc_thompson_model import thompson
from components.theory_of_computation.toc_subset_construction import build_subset_construction
from components.theory_of_computation.toc_dfa_minimization import minimize, unreachable_states
from components.theory_of_computation.toc_gnfa_model import dfa_to_gnfa, eliminate_all
from components.theory_of_computation import case_file

_NAMESPACE = "arc6_capstone"

CAPSTONE_REGEX_TEXT = "(01|10)*"
CAPSTONE_LANGUAGE_DESCRIPTION = "binary strings formed by concatenating any number of the blocks '01' and '10'"


def _independent_predicate(w: str) -> bool:
    """Ground truth, computed WITHOUT calling any of this arc's own
    conversion machinery - a real independent oracle for the capstone's
    own bounded equivalence tests."""
    i = 0
    while i < len(w):
        if w[i:i + 2] not in ("01", "10"):
            return False
        i += 2
    return True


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
    part = config.get("part", "specify")
    dispatch = {
        "specify": _render_specify,
        "thompson": _render_thompson,
        "subset": _render_subset,
        "minimize": _render_minimize,
        "back_to_regex": _render_back_to_regex,
        "compare_verify": _render_compare_verify,
        "break_pipeline": _render_break_pipeline,
        "defense": _render_defense,
    }
    renderer = dispatch.get(part)
    if renderer is None:
        st.error(f"Unknown arc6_capstone part: '{part}'")
        return
    renderer(config)


def _case_id() -> str:
    return "arc6_capstone_case"


def _ensure_case() -> None:
    from components.theory_of_computation import toc_model as m
    # This language (repeated '01'/'10' blocks) has no matching RULE_*
    # predicate - `hidden_rule` below is a documented PLACEHOLDER only
    # (same established pattern as nfa_capstone.py's own CAPSTONE_CASE),
    # never evaluated to define this case's actual language, which lives
    # entirely in this module's `_independent_predicate` and the real
    # regex/NFA/DFA objects built from it.
    case = m.LanguageCase(
        id=_case_id(), case_number="#009", title="Blocks of 01 and 10",
        alphabet=["0", "1"],
        hidden_rule=m.Rule(m.RULE_CONTAINS_PATTERN, {"pattern": "01-or-10-blocks (placeholder, see module docstring)"}),
        specimens=["", "01", "10", "0110", "0101", "011", "010"],
    )
    case_file.ensure_case(case, arc_label="Arc 6")


# --- Part 1: Specify the Language ------------------------------------------


def _render_specify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "specify")
    _ensure_case()
    st.markdown(f"**Unfamiliar language:** {CAPSTONE_LANGUAGE_DESCRIPTION}.")
    st.markdown("Examples that belong: `01`, `10`, `0110`, `1001`, `010110`. Examples that do NOT: `0`, `1`, `011`, `00`.")
    text = st.text_input("Write a regex for this language (union `|`, concat, star `*`, parentheses only):",
                          value=st.session_state.get(f"{instance_id}_text", ""), key=f"{instance_id}_text")
    if st.button("Parse and check", key=f"{instance_id}_check") and text.strip():
        node, err = rx.try_parse(text.strip())
        if err is not None:
            st.error(f"Parse error: {err}")
        else:
            samples = ["", "01", "10", "0110", "1001", "010110", "0", "1", "011", "00", "0101"]
            mismatches = [w for w in samples if rx.matches(node, w) != _independent_predicate(w)]
            if mismatches:
                st.warning(f"Your regex disagrees with the intended language on: {mismatches}. Keep refining.")
            else:
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
                st.success("Your regex matches the intended language on every tested specimen.")
                _state(instance_id)["node"] = node
                case_file.set_arc6_regex(_case_id(), text.strip())
    node = _state(instance_id).get("node")
    if node is not None:
        st.markdown("**Syntax tree:**")
        st.plotly_chart(rtg.render_regex_tree_figure(rtg.ast_to_tree(node)), use_container_width=True, key=f"{instance_id}_tree")
    if is_complete(instance_id):
        st.success("✓ Specified and validated the source regex.")


def _get_node(instance_id_specify: str = "specify") -> Any:
    node = _state(instance_id_specify).get("node")
    if node is None:
        node = rx.parse(CAPSTONE_REGEX_TEXT)
    return node


# --- Part 2: Thompson Construction -----------------------------------------


def _render_thompson(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "thompson")
    node = _get_node()
    if st.button("Run Thompson construction", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        result = thompson(node)
        _state(instance_id)["result"] = result
    result = _state(instance_id).get("result")
    if result is not None:
        st.plotly_chart(nfa_graph.render_figure(result.nfa), use_container_width=True, key=f"{instance_id}_g")
        st.markdown(f"**{len(result.nfa.states)} states**, {len(result.steps)} construction steps.")
        test = st.text_input("Verify: test a string against regex AND ε-NFA:", value="0110", key=f"{instance_id}_test")
        if st.button("Compare", key=f"{instance_id}_cmp"):
            r_v = rx.matches(node, test)
            n_v = nm.accepts(result.nfa, test)
            st.markdown(f"regex: **{'match' if r_v else 'no match'}**, ε-NFA: **{'accept' if n_v else 'reject'}** "
                        f"({'agree' if r_v == n_v else 'MISMATCH'})")
    if is_complete(instance_id):
        st.success("✓ Built and verified the ε-NFA via Thompson construction.")


# --- Part 3: Subset Construction --------------------------------------------


def _render_subset(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "subset")
    node = _get_node()
    result = thompson(node)
    if st.button("Run subset construction", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        subset_result = build_subset_construction(result.nfa)
        _state(instance_id)["subset_result"] = subset_result
        case_file.set_arc6_thompson(_case_id(), result.nfa, len(result.steps))
        case_file.set_arc6_subset_construction(_case_id(), subset_result.dfa, subset_result.dfa.states)
    subset_result = _state(instance_id).get("subset_result")
    if subset_result is not None:
        st.plotly_chart(dfa_graph.render_figure(subset_result.dfa, current_state=subset_result.dfa.start),
                         use_container_width=True, key=f"{instance_id}_g")
        st.markdown(f"**{len(subset_result.dfa.states)} reachable DFA states.**")
        specimens = ["", "01", "10", "0110", "1001", "0", "1", "011"]
        rows = [{"input": w or "ε", "ε-NFA": nm.accepts(result.nfa, w), "DFA": dm.accepts(subset_result.dfa, w)}
                for w in specimens]
        st.table(rows)
    if is_complete(instance_id):
        st.success("✓ Built and verified the DFA via subset construction.")


# --- Part 4: Minimize --------------------------------------------------------


def _render_minimize(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "minimize")
    node = _get_node()
    result = thompson(node)
    subset_result = build_subset_construction(result.nfa)
    if st.button("Remove unreachable states and minimize", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        reachable_dfa, unreachable, tf_result, minimized = minimize(subset_result.dfa)
        _state(instance_id)["minimized"] = minimized
        _state(instance_id)["unreachable"] = unreachable
        _state(instance_id)["reachable_dfa"] = reachable_dfa
        case_file.set_arc6_dfa(_case_id(), reachable_dfa, unreachable)
        case_file.set_arc6_minimized_dfa(_case_id(), minimized, tf_result.equivalence_classes)
    minimized = _state(instance_id).get("minimized")
    if minimized is not None:
        st.markdown(f"Unreachable states removed: `{_state(instance_id)['unreachable'] or 'none'}`")
        st.plotly_chart(dfa_graph.render_figure(minimized, current_state=minimized.start),
                         use_container_width=True, key=f"{instance_id}_g")
        st.markdown(f"**Minimized to {len(minimized.states)} states** "
                    f"(from {len(subset_result.dfa.states)} subset-construction states).")
        specimens = ["", "01", "10", "0110", "1001", "0", "1", "011"]
        mismatches = [w for w in specimens if dm.accepts(subset_result.dfa, w) != dm.accepts(minimized, w)]
        if mismatches:
            st.error(f"Mismatch found: {mismatches}")
        else:
            st.success("Minimized DFA agrees with the original DFA on every tested specimen.")
    if is_complete(instance_id):
        st.success("✓ Removed unreachable states and minimized the DFA.")


# --- Part 5: Back to a Regex (GNFA + elimination) ---------------------------


def _render_back_to_regex(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "backtoregex")
    node = _get_node()
    result = thompson(node)
    subset_result = build_subset_construction(result.nfa)
    _, _, _, minimized = minimize(subset_result.dfa)
    g = dfa_to_gnfa(minimized)
    order_choice = st.radio("Choose an elimination order:", ["Forward (declared state order)", "Reversed"],
                             index=None, key=f"{instance_id}_order")
    if st.button("Perform state elimination", key=f"{instance_id}_run") and order_choice is not None:
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        order = list(minimized.states) if order_choice.startswith("Forward") else list(reversed(minimized.states))
        elim = eliminate_all(g, order)
        _state(instance_id)["elim"] = elim
        _state(instance_id)["minimized"] = minimized
        case_file.set_arc6_gnfa(_case_id(), g.states, order)
        case_file.set_arc6_generated_regex(_case_id(), rx.to_text(elim.final_regex))
    elim = _state(instance_id).get("elim")
    if elim is not None:
        st.plotly_chart(gnfa_graph.render_figure(elim.gnfas[-1]), use_container_width=True, key=f"{instance_id}_g")
        st.success(f"**Generated regex:** `{rx.to_text(elim.final_regex)}`")

        st.divider()
        st.markdown("**Now compare the original and generated regex, and search for a counterexample.**")
        st.markdown(f"Original: `{rx.to_text(node)}`  ·  Generated: `{rx.to_text(elim.final_regex)}`")
        custom = st.text_input("Propose your own test string:", key=f"{instance_id}_custom")
        if st.button("Run bounded equivalence tests", key=f"{instance_id}_verify"):
            specimens = ["", "01", "10", "0110", "1001", "010110", "0", "1", "011", "00", "0101"]
            if custom.strip():
                specimens.append(custom.strip())
            rows = []
            counterexample = None
            for w in specimens:
                a = rx.matches(node, w)
                b = rx.matches(elim.final_regex, w)
                if a != b and counterexample is None:
                    counterexample = w
                rows.append({"input": w or "ε", "original": a, "generated": b, "agree?": "✓" if a == b else "✗"})
            st.table(rows)
            if counterexample is not None:
                st.error(f"Counterexample: `{counterexample}`.")
            else:
                st.info("No counterexample found on this bounded specimen set - evidence, not a formal proof.")
                interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
    if is_complete(instance_id):
        st.success("✓ Converted the minimized DFA back into a regex, and verified it against the original.")


# --- Part 6: Compare and Verify ----------------------------------------------


def _render_compare_verify(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "compareverify")
    node = _get_node()
    elim = _state("backtoregex").get("elim")
    if elim is None:
        result = thompson(node)
        subset_result = build_subset_construction(result.nfa)
        _, _, _, minimized = minimize(subset_result.dfa)
        g = dfa_to_gnfa(minimized)
        elim = eliminate_all(g, list(minimized.states))
    st.markdown(f"**Original regex:** `{rx.to_text(node)}`")
    st.markdown(f"**Generated regex:** `{rx.to_text(elim.final_regex)}`")
    custom = st.text_input("Propose your own test string to search for a counterexample:", key=f"{instance_id}_custom")
    if st.button("Run bounded equivalence tests", key=f"{instance_id}_run"):
        interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
        specimens = ["", "01", "10", "0110", "1001", "010110", "0", "1", "011", "00", "0101"]
        if custom.strip():
            specimens.append(custom.strip())
        rows = []
        counterexample = None
        for w in specimens:
            a = rx.matches(node, w)
            b = rx.matches(elim.final_regex, w)
            if a != b and counterexample is None:
                counterexample = w
            rows.append({"input": w or "ε", "original": a, "generated": b, "agree?": "✓" if a == b else "✗"})
            case_file.record_arc6_equivalence_test(_case_id(), w, a == b)
        st.table(rows)
        if counterexample is not None:
            st.error(f"Counterexample: `{counterexample}` - the pipeline has a real defect somewhere.")
            case_file.record_arc6_counterexample(_case_id(), counterexample)
        else:
            st.info("No counterexample found on this bounded specimen set - evidence, not a formal proof of equivalence.")
    if is_complete(instance_id):
        st.success("✓ Ran bounded equivalence tests and searched for counterexamples.")


# --- Part 7: Break the Pipeline ----------------------------------------------


_DEFECTS = {
    "missing_epsilon": "Thompson: a missing ε edge in one fragment",
    "no_closure": "Subset construction: forgot to apply ε-closure after a move",
    "all_accepting_required": "Subset construction: incorrectly required ALL member states to be accepting",
    "distinguish_stopped_early": "Minimization: distinguishability propagation stopped one round too early",
    "overwrote_direct_edge": "State elimination: a direct edge was overwritten instead of unioned",
    "forgot_loop_star": "State elimination: the self-loop star was forgotten (used R_kk instead of (R_kk)*)",
}


def _render_break_pipeline(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "break")
    import random
    defect_key = f"{instance_id}_defect_choice"
    if defect_key not in st.session_state:
        st.session_state[defect_key] = random.choice(list(_DEFECTS.keys()))
    defect_id = st.session_state[defect_key]

    node = _get_node()
    result = thompson(node)
    subset_result = build_subset_construction(result.nfa)
    _, _, _, minimized = minimize(subset_result.dfa)

    st.markdown("One of the pipeline's stages below produced a WRONG result on purpose. Find which one, and why.")

    if defect_id == "missing_epsilon":
        broken_nfa = replace(result.nfa, epsilon_transitions={})
        st.markdown("**Thompson output (possibly defective):**")
        st.plotly_chart(nfa_graph.render_figure(broken_nfa), use_container_width=True, key=f"{instance_id}_g")
        test_w = "01"
        st.caption(f"Try testing `{test_w}` against this machine and the original regex.")
    elif defect_id == "all_accepting_required":
        st.markdown("**Claim:** \"A subset is accepting only if EVERY member NFA state is accepting.\"")
        st.caption("Apply this (wrong) rule to the real subset construction below and see where it diverges.")
        st.plotly_chart(dfa_graph.render_figure(subset_result.dfa), use_container_width=True, key=f"{instance_id}_g")
    elif defect_id == "overwrote_direct_edge":
        st.markdown("**Claim:** \"When eliminating a state, a new path through it REPLACES any existing direct edge.\"")
        g = dfa_to_gnfa(minimized)
        st.plotly_chart(gnfa_graph.render_figure(g), use_container_width=True, key=f"{instance_id}_g")
    else:
        st.markdown(f"**Scenario:** {_DEFECTS[defect_id]}")
        st.plotly_chart(dfa_graph.render_figure(minimized), use_container_width=True, key=f"{instance_id}_g")

    guess = st.selectbox("Which defect is being demonstrated?", ["Choose..."] + list(_DEFECTS.values()),
                          key=f"{instance_id}_guess")
    invariant_guess = st.text_input("What invariant does this defect violate? (one sentence)", key=f"{instance_id}_invariant")
    if st.button("Submit diagnosis", key=f"{instance_id}_submit"):
        if guess == _DEFECTS[defect_id] and invariant_guess.strip():
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            st.success("Correct diagnosis - the accepted language is exactly what every one of these transformations must preserve.")
        else:
            st.warning(f"Not quite. The actual defect: {_DEFECTS[defect_id]}. Explain which invariant it breaks.")
    if is_complete(instance_id):
        st.success("✓ Diagnosed a deliberate pipeline defect.")


# --- Part 8: Defend the Invariant --------------------------------------------


_DEFENSE_QUESTIONS = [
    ("fragment_interface", "Why does each Thompson fragment have exactly one entry and one exit state?"),
    ("star_zero", "Why does a Thompson star fragment need a route for zero repetitions?"),
    ("subset_to_state", "Why does subset construction turn a SET of NFA states into ONE DFA state?"),
    ("closure_recompute", "Why must ε-closure be recomputed after consuming a symbol, not only at the start?"),
    ("accepting_subset", "Why is a subset accepting if it contains at least one NFA accepting state?"),
    ("unreachable_removal", "Why can unreachable states be removed without changing the language?"),
    ("base_case", "Why does an accepting/nonaccepting pair start out already distinguishable?"),
    ("propagation", "Why does a distinguishable DESTINATION pair make the SOURCE pair distinguishable too?"),
    ("multiple_minimal", "Why can two different-looking minimized DFAs both be correct?"),
    ("loop_star", "Why does state elimination use (R_kk)* rather than just R_kk?"),
    ("union_direct", "Why must a direct edge be unioned with the path through an eliminated state, never overwritten?"),
    ("order_changes_text", "Why can different elimination orders produce different regex TEXT for the same language?"),
    ("invariant", "What single property must survive every conversion in this arc?"),
]


def _render_defense(config: dict[str, Any]) -> None:
    instance_id = config.get("instance_id", "defense")
    st.markdown("### Defend the complete invariant")
    answers = {}
    for key, q in _DEFENSE_QUESTIONS:
        answers[key] = st.text_area(q, key=f"{instance_id}_{key}", height=68)
    if st.button("Submit full defense", key=f"{instance_id}_submit"):
        if all(v.strip() for v in answers.values()):
            interaction_tracking.mark_interacted(instance_id, _NAMESPACE)
            case_file.set_arc6_pipeline_defense(_case_id(), "\n".join(f"{k}: {v.strip()}" for k, v in answers.items()))
            st.success("Defense recorded. You have carried one language through the full conversion pipeline.")
            st.balloons()
        else:
            st.warning("Answer every question before submitting.")
    if is_complete(instance_id):
        st.success("✓ Defended the semantic invariant across the full pipeline.")
