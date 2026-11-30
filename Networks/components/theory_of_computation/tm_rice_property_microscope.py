"""Arc 15, Mission 15.7 ("Ask What the Program Means") - dispatched by config["mode"]. Also serves the `toc_rice_property_microscope` Sandbox tool
(mode "sandbox_explore") and the `toc_computability_boundary_lab` Sandbox tool (mode "sandbox_boundary"); neither completes Learn.

Every classification is derived from EXPERIMENTS on real machines (`toc_rice_model.run_experiment`): a property is semantic only if its answer
survives description-only rewrites and a different machine with the same language; it is nontrivial only if one real machine has it and
another lacks it. A label never decides anything.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc15_machines as am
from components.theory_of_computation import toc_arc15_ui as ui
from components.theory_of_computation import toc_arc15_visuals as vis
from components.theory_of_computation import toc_computability_boundary as bd
from components.theory_of_computation import toc_diagonalization as dg
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_rice_model as rice

_NAMESPACE = "tm_rice_property_microscope"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
kit = ui.Kit(_NAMESPACE)
O = ui.Option

PROP_TEXT = {k: p.description for k, p in rice.RICE_PROPERTIES.items()}
ABOUT = {"language": "language", "description": "description", "behavior": "behavior"}


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "properties_exist")
    dispatch = {
        "properties_exist": _properties_exist, "what_is_it_about": _what_is_it_about, "syntax_or_meaning": _syntax_or_meaning, "positive_example": _positive_example,
        "negative_example": _negative_example, "nontrivial": _nontrivial, "test_conditions": _test_conditions, "try_decider": _try_decider, "not_covered": _not_covered,
        "explain": _explain, "sandbox_explore": _sandbox_explore, "sandbox_boundary": _sandbox_boundary,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_rice_property_microscope mode: '{mode}'")
        return
    ui.inject_css()
    case_file.ensure_case(_CASE, arc_label="Arc 15")
    renderer(config)


def _iid(config: dict[str, Any], default: str) -> str:
    return config.get("instance_id", default)


def _mtitle(k: str) -> str:
    return am.MACHINE_FACTS[k].title


# ---------------------------------------------------------------------------------------------------- 1
def _properties_exist(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc157_properties_exist")
    ui.case_header("Case 015 · Properties", "Programs have properties.")
    st.markdown("You can say many things about a program. Some are about **what it computes** (the language it accepts), some about **how it is written** (its description), "
                "some about **how it runs** (its behavior). Sort these statements.")
    rows = [("a", "It accepts the string 11."), ("b", "It has exactly three states."), ("c", "It halts on every input."), ("d", "Its start state is named q0."),
            ("e", "The language it accepts is empty."), ("f", "It accepts the empty string.")]
    cats = ui.opts(("language", "about what it computes (its language)"), ("description", "about how it is written (its description)"), ("behavior", "about how it runs (halting behavior)"))
    answers = {"a": "language", "b": "description", "c": "behavior", "d": "description", "e": "language", "f": "language"}
    if ui.classify_rows(kit, iid, "What is each statement about?", rows, cats, answers, "The language is what the machine accepts; the description is its table of states and rules; the behavior is what a run does, including whether it halts.", name="c1"):
        kit.mark(iid)
    kit.finished(iid, "You sorted properties by what they talk about.")


# ---------------------------------------------------------------------------------------------------- 2
def _what_is_it_about(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc157_what_is_it_about")
    ui.case_header("Case 015 · Properties", "What does the property talk about?")
    st.markdown("Rewrite a machine **without changing the language it accepts** and see whether a property's answer changes.")
    props = ["state_count_3", "start_named_q0", "contains_11", "accepts_empty"]
    p = st.selectbox("Property", props, format_func=lambda k: PROP_TEXT[k], key=ui.wkey(iid, "p"))
    rw = st.radio("Rewrite", ["rename the states", "add two unreachable states"], key=ui.wkey(iid, "rw"), horizontal=True)
    stt = ui.state(iid)
    seen = stt.setdefault("seen", {})
    if st.button("Apply the rewrite and re-evaluate", key=ui.wkey(iid, "go")):
        prop = rice.RICE_PROPERTIES[p]
        base_key = prop.positive_key or prop.negative_key
        base = am.machine(base_key)
        new = am.rename_states(base, {"q0": "start"}) if rw.startswith("rename") else am.add_unreachable_states(base, 2)
        before, after = rice.property_value(prop, base_key, base), rice.property_value(prop, base_key, new)
        seen[(p, rw)] = (before, after)
    for (k, r), (b, a) in seen.items():
        ui.evidence(f"{PROP_TEXT[k]} | {r}: before = {b}, after = {a} → {'CHANGED' if a != b else 'unchanged'}")
    changed = any(a != b for b, a in seen.values())
    if len(seen) < 3 or not changed:
        st.caption("Try at least three combinations, including one where the answer changes.")
        return
    if kit.choose(iid, "The language was the same in every rewrite. What does a change of answer tell you?",
                  ui.opts(("desc", "The property is about the description, not the language", ""),
                          ("bug", "The rewrite was wrong, so the machines compared did not accept the same language", "Both machines accept the same language by construction."),
                          ("lang", "The property is about the language, and the rewrite changed what the machine accepts", "A property of the language alone cannot change when only the description changes.")),
                  "desc", "A property of the language alone must have the same answer for every description of that language.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You used same-language rewrites to see what a property talks about.")


# ---------------------------------------------------------------------------------------------------- 3
def _syntax_or_meaning(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc157_syntax_or_meaning")
    ui.case_header("Case 015 · Properties", "Syntax or meaning?")
    a, b = "contains_one_decider", "find_one_recognizer"
    st.markdown(f"Two different machines accept exactly the same language (strings with a 1): **{_mtitle(a)}** and **{_mtitle(b)}**. Evaluate properties on both.")
    props = ["accepts_empty", "state_count_3", "always_halts", "contains_11", "start_named_q0"]
    stt = ui.state(iid)
    seen = stt.setdefault("seen", {})
    p = st.selectbox("Property", props, format_func=lambda k: PROP_TEXT[k], key=ui.wkey(iid, "p"))
    if st.button("Evaluate on both machines", key=ui.wkey(iid, "go")):
        prop = rice.RICE_PROPERTIES[p]
        seen[p] = (rice.property_value(prop, a), rice.property_value(prop, b))
    for k, (x, y) in seen.items():
        ui.evidence(f"{PROP_TEXT[k]}: first machine {x}, second machine {y} → {'agree' if x == y else 'DIFFER'}")
    differ = [k for k, (x, y) in seen.items() if x != y]
    if len(seen) < 3 or not differ:
        st.caption("Evaluate at least three properties, including one where the two machines differ.")
        return
    if kit.choose(iid, "The two machines have the same language, yet a property gave different answers. What does that show?",
                  ui.opts(("notlang", "That property is not a property of the language alone: it depends on how the machine is written or how it runs", ""),
                          ("same", "The machines must secretly accept different languages, since a property of a machine cannot differ otherwise", "They accept exactly the same language."),
                          ("rice", "The property must be undecidable, because it separates two machines that nobody can tell apart by testing", "Nothing yet says whether it is decidable.")),
                  "notlang", "Rice's Theorem is about properties of the language. A property that can split two machines with the same language is outside its scope.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You found a property that two same-language machines disagree on.")


# ---------------------------------------------------------------------------------------------------- 4 / 5
def _example_hunt(config: dict[str, Any], default_iid: str, want: bool, prop_key: str, label: str) -> None:
    iid = _iid(config, default_iid)
    ui.case_header("Case 015 · Examples", label)
    prop = rice.RICE_PROPERTIES[prop_key]
    st.markdown(f"Property: **{prop.description}**. Find a machine from the library whose language **{'has' if want else 'does not have'}** this property.")
    stt = ui.state(iid)
    tested = stt.setdefault("tested", {})
    key = st.selectbox("Machine", list(am.MACHINES), format_func=_mtitle, key=ui.wkey(iid, "m"))
    st.caption(f"Description: {_dc(key)}")
    if st.button("Test the property on this machine", key=ui.wkey(iid, "go")):
        tested[key] = rice.property_value(prop, key)
    for k, v in tested.items():
        ui.evidence(f"{_mtitle(k)}: the property {'holds' if v else 'fails'}")
    hit = [k for k, v in tested.items() if v == want]
    if not hit:
        st.caption("No machine with the wanted answer yet.")
        return
    ui.verdict_box(f"Found: {_mtitle(hit[0])}.")
    kit.mark(iid)
    kit.finished(iid, "You found a machine with the wanted answer.")


def _dc(key: str) -> str:
    from components.theory_of_computation import tm_recognizer_behavior_lab as rb
    return rb.DESCRIPTIONS.get(key, "a library machine")


def _positive_example(config: dict[str, Any]) -> None:
    _example_hunt(config, "toc157_positive_example", True, "contains_11", "Find a positive example.")


def _negative_example(config: dict[str, Any]) -> None:
    _example_hunt(config, "toc157_negative_example", False, "contains_11", "Find a negative example.")


# ---------------------------------------------------------------------------------------------------- 6
def _nontrivial(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc157_nontrivial")
    ui.case_header("Case 015 · Conditions", "Is the property nontrivial?")
    st.markdown("A property is **nontrivial** when some machine's language has it and some machine's language lacks it. Count over the whole library of ten machines, then classify.")
    props = ["contains_11", "accepts_empty", "always_true", "language_empty"]
    stt = ui.state(iid)
    seen = stt.setdefault("seen", {})
    for p in props:
        if st.button(f"Count: {PROP_TEXT[p]}", key=ui.wkey(iid, f"c_{p}")):
            seen[p] = rice.library_counts(p)
        if p in seen:
            ui.evidence(f"{PROP_TEXT[p]}: {seen[p][0]} of {seen[p][1]} machines have it")
    if len(seen) < len(props):
        st.caption(f"{len(seen)}/{len(props)} properties counted.")
        return
    rows = [(p, PROP_TEXT[p]) for p in props]
    cats = ui.opts(("non", "nontrivial"), ("triv", "trivial"))
    answers = {p: ("non" if rice.run_experiment(p).nontrivial else "triv") for p in props}
    if ui.classify_rows(kit, iid, "Classify each property.", rows, cats, answers, "A property every machine has - or none has - cannot separate machines, so it is trivial.", name="c1"):
        kit.mark(iid)
    kit.finished(iid, "You counted properties over a library and classified them.")


# ---------------------------------------------------------------------------------------------------- 7
def _test_conditions(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc157_test_conditions")
    ui.case_header("Case 015 · Conditions", "Test Rice's conditions.")
    st.markdown("Use the microscope on each property, then say whether Rice's Theorem applies.")
    stt = ui.state(iid)
    seen = stt.setdefault("seen", {})
    props = list(rice.RICE_PROPERTIES)
    p = st.selectbox("Property", props, format_func=lambda k: PROP_TEXT[k], key=ui.wkey(iid, "p"))
    if st.button("Look through the microscope", key=ui.wkey(iid, "go")):
        seen[p] = True
    shown = [k for k in props if seen.get(k)]
    for k in shown:
        st.markdown(f"**{PROP_TEXT[k]}**")
        vis.show(vis.rice_microscope_html(rice.run_experiment(k)))
    if len(shown) < len(props):
        st.caption(f"{len(shown)}/{len(props)} properties examined.")
        return
    rows = [(k, PROP_TEXT[k]) for k in props]
    cats = ui.opts(("yes", "Rice's Theorem applies"), ("no", "Rice's Theorem does not apply"))
    answers = {k: ("yes" if rice.run_experiment(k).rice_applies else "no") for k in props}
    if ui.classify_rows(kit, iid, "Does Rice's Theorem apply?", rows, cats, answers, "Rice applies exactly when the property is about the language AND some machine has it while another lacks it.", name="c1"):
        kit.mark(iid)
    kit.finished(iid, "You tested both of Rice's conditions on seven properties.")


# ---------------------------------------------------------------------------------------------------- 8
def _try_decider(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc157_try_decider")
    ui.case_header("Case 015 · The Decider", "Try the decider.")
    st.markdown("Suppose someone claims a decider for the property. From any pair <M, w> build a new machine **N**: *on input x, first run M on w; if that halts, run a machine P that has the property on x.* "
                "Then N has the property exactly when M halts on w (when the empty language lacks the property). Check it on the 14 real pairs.")
    stt = ui.state(iid)
    seen = stt.setdefault("seen", {})
    props = ["contains_11", "accepts_empty", "language_empty"]
    p = st.selectbox("Property", props, format_func=lambda k: PROP_TEXT[k], key=ui.wkey(iid, "p"))
    if st.button("Build N for every pair and test", key=ui.wkey(iid, "go")):
        rows = rice.rice_reduction_check(p, list(dg.PROBE_SUITE))
        agree = sum(1 for r in rows if r["halts"] == r["n_has_property"])
        opposite = sum(1 for r in rows if r["halts"] != r["n_has_property"])
        seen[p] = (agree, opposite, len(rows))
    for k, (a, o, n) in seen.items():
        ui.evidence(f"{PROP_TEXT[k]}: N has the property exactly when M halts on {a}/{n} pairs; exactly when M does NOT halt on {o}/{n}")
    if not any(a == n for a, _, n in seen.values()) or not any(o == n for _, o, n in seen.values()):
        st.caption("Test one property where N has it when M halts, and one where N has it when M does not halt.")
        return
    if kit.choose(iid, "In both cases, what would a decider for the property give you?",
                  ui.opts(("halt", "A decider for HALT: ask whether N has the property (and flip the answer if needed)", ""),
                          ("nothing", "Nothing: the property is about the language while HALT is about halting, so the two are unrelated", "N was built so that its property tracks whether M halts."),
                          ("rec", "Only a recognizer for HALT, since the property decider would answer for the halting instances alone", "Deciding the property would answer every instance, yes or no.")),
                  "halt", "A decider for the property would decide HALT. Since HALT is undecidable, so is the property.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You turned a property decider into a HALT decider.")


# ---------------------------------------------------------------------------------------------------- 9
def _not_covered(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc157_not_covered")
    ui.case_header("Case 015 · Limits", "Properties Rice does not cover.")
    props = ["state_count_3", "start_named_q0", "always_halts", "always_true", "contains_11"]
    rows = [(k, PROP_TEXT[k]) for k in props]
    cats = ui.opts((rice.CLASS_RICE, "Rice applies: undecidable"), (rice.CLASS_SYNTACTIC, "about the description: Rice does not apply (inspect the machine)"),
                   (rice.CLASS_BEHAVIOR, "about behavior, not language: Rice does not apply"), (rice.CLASS_TRIVIAL, "trivial: every machine has it"))
    answers = {k: rice.classify_property(k) for k in props}
    if ui.classify_rows(kit, iid, "Sort each property.", rows, cats, answers,
                        "Rice covers nontrivial properties of the language. Description properties can be read off the machine; behavior properties can split machines with the same language; trivial ones never separate anything.", name="c1"):
        kit.mark(iid)
    kit.finished(iid, "You sorted what Rice covers from what it does not.")


# ---------------------------------------------------------------------------------------------------- 10
def _explain(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc157_explain")
    ui.case_header("Case 015 · Classification", "Explain the classification.")
    st.markdown("For at least three properties - including one where Rice applies and one where it does not - fill in the reasoning and check it.")
    stt = ui.state(iid)
    done = stt.setdefault("done", {})
    props = list(rice.RICE_PROPERTIES)
    p = st.selectbox("Property", props, format_func=lambda k: PROP_TEXT[k], key=ui.wkey(iid, "p"))
    c1, c2, c3 = st.columns(3)
    sem = c1.selectbox("Is it a property of the language alone?", ["—", "yes", "no"], key=ui.wkey(iid, f"s_{p}"))
    non = c2.selectbox("Do some machine's language have it and some lack it?", ["—", "yes", "no", "cannot be said (not about the language)"], key=ui.wkey(iid, f"n_{p}"))
    app = c3.selectbox("Does Rice apply?", ["—", "yes", "no"], key=ui.wkey(iid, f"a_{p}"))
    if st.button("Check my reasoning", key=ui.wkey(iid, "check")):
        e = rice.run_experiment(p)
        want_non = "cannot be said (not about the language)" if not e.semantic else ("yes" if e.nontrivial else "no")
        ok = (sem == ("yes" if e.semantic else "no")) and (non == want_non) and (app == ("yes" if e.rice_applies else "no"))
        if ok:
            done[p] = e.rice_applies
            case_file.add_arc15_record(_CASE.id, "rice", {"property": PROP_TEXT[p], "rice_applies": bool(e.rice_applies), "verdict": e.verdict}, key="property")
        else:
            st.warning("Something in the reasoning does not match the experiments - run the microscope in the earlier stage again if needed.")
    for k, ap in done.items():
        ui.evidence(f"{PROP_TEXT[k]}: explained - Rice {'applies' if ap else 'does not apply'}")
    if len(done) >= 3 and any(done.values()) and not all(done.values()):
        case_file.set_arc15_rice_property(_CASE.id, "; ".join(f"{PROP_TEXT[k]} -> Rice {'applies' if v else 'does not apply'}" for k, v in done.items()))
        case_file.record_arc15_claim(_CASE.id, "15.7 explain", "every nontrivial property of the language of a machine is undecidable (Rice's Theorem), checked against real machines", "TESTED")
        kit.mark(iid)
    else:
        st.caption(f"{len(done)} explained; need three, including both kinds of verdict.")
    kit.finished(iid, "Property classification filed in the Case File.")


# ---------------------------------------------------------------------------------------------------- sandbox (never completes Learn)
def _sandbox_explore(config: dict[str, Any]) -> None:
    iid = config.get("instance_id", "sandbox_toc15_rice")
    st.markdown("#### 🔍 Rice Property Microscope")
    p = st.selectbox("Property", list(rice.RICE_PROPERTIES), format_func=lambda k: PROP_TEXT[k], key=ui.wkey(iid, "p"))
    vis.show(vis.rice_microscope_html(rice.run_experiment(p)))


def _sandbox_boundary(config: dict[str, Any]) -> None:
    iid = config.get("instance_id", "sandbox_toc15_boundary")
    st.markdown("#### 🗺️ Computability Boundary Lab")
    a = st.selectbox("First level", bd.ALL_LEVELS, key=ui.wkey(iid, "a"))
    b = st.selectbox("Second level", bd.ALL_LEVELS, index=2, key=ui.wkey(iid, "b"))
    st.markdown(bd.classify_relationship(a, b))
    ex = bd.BOUNDARY_EXAMPLES[a]
    st.caption(f"Example for {a}: {ex.language_label} - {ex.justification}")
    st.markdown("Problems on the map:")
    vis.show(vis.computability_boundary_map_html({k: p.level for k, p in bd.PROBLEMS_15_8.items()}))
