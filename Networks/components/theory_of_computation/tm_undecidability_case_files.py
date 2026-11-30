"""Arc 15, Mission 15.8 ("Where Is the Boundary?") - dispatched by config["mode"]. Also serves the `toc_undecidability_case_files` Sandbox tool through
mode "sandbox_explore" (open lookup; it never completes Learn).

The learner places twelve problems on the computability boundary map - regular, context-free, decidable, recognizable, not recognizable - and
every placement is checked against the argument that puts the problem there. The Arc 16 capstone is not previewed here.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc15_ui as ui
from components.theory_of_computation import toc_arc15_visuals as vis
from components.theory_of_computation import toc_computability_boundary as bd
from components.theory_of_computation import toc_diagonalization as dg
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "tm_undecidability_case_files"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
kit = ui.Kit(_NAMESPACE)
O = ui.Option
P = bd.PROBLEMS_15_8

LEVEL_TEXT = {"REGULAR": "regular", "CONTEXT_FREE": "context-free, not regular", "DECIDABLE": "decidable, not context-free", "RECOGNIZABLE": "recognizable, not decidable", "NOT_RECOGNIZABLE": "not recognizable"}
LEVEL_OPTS = [O(k, v) for k, v in LEVEL_TEXT.items()]


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "wall")
    dispatch = {
        "wall": _wall, "decidable": _decidable, "recognizable": _recognizable, "not_recognizable": _not_recognizable, "trace": _trace, "complexity": _complexity,
        "build_map": _build_map, "prepare": _prepare, "sandbox_explore": _sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_undecidability_case_files mode: '{mode}'")
        return
    ui.inject_css()
    case_file.ensure_case(_CASE, arc_label="Arc 15")
    renderer(config)


def _iid(config: dict[str, Any], default: str) -> str:
    return config.get("instance_id", default)


def _title(k: str) -> str:
    return P[k].title


# ---------------------------------------------------------------------------------------------------- 1
def _wall(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc158_wall")
    ui.case_header("Case 015 · The Wall", "Put the known problems on the wall.")
    st.markdown("Four problems you have already met. Say where each belongs on the map of what machines can do: the smallest region that contains it.")
    keys = ["EVEN_ONES", "PALINDROMES", "ANBNCN", "HALT"]
    rows = [(k, _title(k)) for k in keys]
    answers = {k: P[k].level for k in keys}
    if ui.classify_rows(kit, iid, "Place each problem in the smallest region it belongs to.", rows, LEVEL_OPTS[:4], answers,
                        "Regular languages sit inside the context-free ones, those inside the decidable ones, and those inside the recognizable ones. HALT is recognizable and not decidable.", name="c1"):
        vis.show(vis.computability_boundary_map_html({k: P[k].level for k in keys}))
        kit.mark(iid)
    kit.finished(iid, "You placed four known problems on the map.")


# ---------------------------------------------------------------------------------------------------- 2
def _decidable(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc158_decidable")
    ui.case_header("Case 015 · The Wall", "Decidable.")
    st.markdown("Each decidable problem has a procedure that always halts. Match every problem with its procedure.")
    keys = ["EVEN_ONES", "ANBNCN", "A_DFA", "E_DFA"]
    rows = [(k, _title(k)) for k in keys]
    cats = [O(k, P[k].why_in) for k in keys]
    answers = {k: k for k in keys}
    if ui.classify_rows(kit, iid, "Which procedure decides each problem?", rows, cats, answers, "Each procedure takes finitely many steps on every input, so each problem is decidable.", name="c1"):
        kit.mark(iid)
    kit.finished(iid, "You matched four decidable problems with their halting procedures.")


# ---------------------------------------------------------------------------------------------------- 3
def _recognizable(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc158_recognizable")
    ui.case_header("Case 015 · The Wall", "Recognizable but not decidable.")
    keys = ["HALT", "A_TM", "PCP", "NONEMPTY_TM"]
    rows = [(k, _title(k)) for k in keys]
    if not ui.classify_rows(kit, iid, "First: how is each problem RECOGNIZED?", rows, [O(k, P[k].why_in) for k in keys], {k: k for k in keys},
                            "Each recognizer halts and accepts exactly on the yes-instances.", name="c1"):
        return
    if ui.classify_rows(kit, iid, "Second: why is there NO decider for each?", rows, [O(k, P[k].why_not_lower) for k in keys], {k: k for k in keys},
                        "Four different reasons - diagonalization, a reduction from HALT, computation carried by dominoes, and Rice's Theorem - all end in undecidability.", name="c2"):
        kit.mark(iid)
    kit.finished(iid, "You gave both the recognizer and the impossibility for four problems.")


# ---------------------------------------------------------------------------------------------------- 4
def _not_recognizable(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc158_not_recognizable")
    ui.case_header("Case 015 · The Wall", "Not recognizable.")
    st.markdown("Some problems have no recognizer at all. Build the argument for the complement of HALT.")
    pieces = [O(f"s{i}", text) for i, text in enumerate(dg.COMPLEMENT_HALT_ARGUMENT)]
    if not ui.order_steps(kit, iid, "Order the argument that the complement of HALT is not recognizable.", pieces, [f"s{i}" for i in range(len(dg.COMPLEMENT_HALT_ARGUMENT))],
                          "Dovetailing a recognizer for HALT with a recognizer for its complement would decide HALT.", name="o1"):
        return
    if kit.choose(iid, "NONEMPTY_TM (does M accept at least one string?) is recognizable but undecidable. What follows for its complement E_TM?",
                  ui.opts(("not", "E_TM is not recognizable: recognizable together with NONEMPTY_TM it would make NONEMPTY_TM decidable", ""),
                          ("rec", "E_TM is recognizable, because a machine that searches for an accepted string can also report that none exists", "Then NONEMPTY_TM and its complement would both be recognizable, hence decidable."),
                          ("dec", "E_TM is decidable, because deciding the complement of a decidable problem is always possible", "NONEMPTY_TM is undecidable, so its complement is too.")),
                  "not", "The same dovetailing argument, applied to NONEMPTY_TM.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You showed that some problems have no recognizer at all.")


# ---------------------------------------------------------------------------------------------------- 5
def _trace(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc158_trace")
    ui.case_header("Case 015 · Tracing", "Trace a problem through the boundary.")
    st.markdown("Pick a problem and answer the three questions that place it. Trace at least three different problems correctly.")
    stt = ui.state(iid)
    done = stt.setdefault("done", {})
    keys = ["NONEMPTY_TM", "E_TM", "CO_HALT", "EQ_TM", "A_DFA", "PCP"]
    k = st.selectbox("Problem", keys, format_func=_title, key=ui.wkey(iid, "p"))
    qs = bd.placement_questions(k)
    picks = []
    for i, (q, _) in enumerate(qs):
        picks.append(st.selectbox(q, ["—", "yes", "no"], key=ui.wkey(iid, f"q{i}_{k}")))
    if st.button("Check the trace", key=ui.wkey(iid, "check")):
        want = ["yes" if a else "no" for _, a in qs]
        if picks == want:
            done[k] = P[k].level
        else:
            wrong = [i + 1 for i, (a, b) in enumerate(zip(picks, want)) if a != b]
            st.warning("Question(s) " + ", ".join(map(str, wrong)) + " need another look: check the argument for this problem.")
    for d, lvl in done.items():
        ui.evidence(f"{_title(d)} → {LEVEL_TEXT[lvl]}")
    if len(done) < 3:
        st.caption(f"{len(done)}/3 problems traced.")
        return
    if kit.choose(iid, "A problem has a recognizer, and its complement has no recognizer. Where is it?",
                  ui.opts(("rec", "Recognizable but not decidable", ""), ("dec", "Decidable, because it has a recognizer", "A decidable problem and its complement are both recognizable."),
                          ("not", "Not recognizable at all", "It has a recognizer.")),
                  "rec", "Recognizer, no decider (the complement would otherwise be recognizable too).", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You traced three problems through the three questions.")


# ---------------------------------------------------------------------------------------------------- 6
def _human_time(seconds: float) -> str:
    if seconds < 1:
        return "less than a second"
    for unit, size in (("years", 31_557_600), ("days", 86_400), ("hours", 3_600), ("minutes", 60)):
        if seconds >= size:
            return f"about {seconds / size:,.3g} {unit}"
    return f"about {seconds:,.3g} seconds"


def _complexity(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc158_complexity")
    ui.case_header("Case 015 · A Different Question", "Complexity is a different question.")
    st.markdown("Decidable means *some algorithm always halts with the right answer*. It does not say the algorithm is fast. A brute-force decider for a yes/no question over n variables tries all 2ⁿ assignments.")
    n = st.slider("Number of variables n", 1, 60, 10, key=ui.wkey(iid, "n"))
    tries = bd.brute_force_growth(n)
    ui.evidence(f"n = {n}: {tries:,} assignments; IF a machine could try a billion every second (an assumed rate, not a measurement) that would take {_human_time(tries / 1e9)}")
    stt = ui.state(iid)
    if n >= 40:
        stt["big"] = True
    if not stt.get("big"):
        st.caption("Move the slider to at least 40 variables.")
        return
    if not kit.numeric(iid, "How many assignments does the brute-force decider try for 20 variables?", bd.brute_force_growth(20), "2 multiplied by itself 20 times: 1,048,576.", name="n1", hi=10_000_000):
        return
    if kit.choose(iid, "The brute-force procedure is a decider. Which statement is correct?",
                  ui.opts(("diff", "The problem is decidable, and that says nothing yet about whether any fast algorithm exists: speed is a different question", ""),
                          ("fast", "Decidable means practically solvable, because an algorithm that always halts will finish in a time that anyone can afford", "Brute force halts for every n, and for n = 60 it takes longer than anyone can wait."),
                          ("und", "It is undecidable because it is slow: any algorithm that needs 2^n steps cannot be said to decide the problem", "Undecidable means no algorithm at all, however slow.")),
                  "diff", "Computability asks whether an algorithm exists; complexity asks how much time it needs. This course only builds the bridge between the two questions.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You separated 'decidable' from 'fast'.")


# ---------------------------------------------------------------------------------------------------- 7
def _build_map(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc158_build_map")
    ui.case_header("Case 015 · The Map", "Build the boundary map.")
    st.markdown("Part one: place all twelve problems on the computability map. Each placement is checked against the argument for that problem. Part two (after the map is right) adds a second lens, the Chomsky hierarchy.")
    stt = ui.state(iid)
    placed = stt.setdefault("placed", {})
    labels = {o.id: o.text for o in LEVEL_OPTS}
    text_to_id = {v: k for k, v in labels.items()}
    menu = ["—"] + list(labels.values())
    picks = {}
    for k in P:
        v = st.selectbox(_title(k), menu, key=ui.wkey(iid, f"p_{k}"))
        if v != "—":
            picks[k] = text_to_id[v]
    if st.button("Check the map", key=ui.wkey(iid, "check")):
        stt["picks"] = dict(picks)
    shown = stt.get("picks", {})
    if shown:
        vis.show(vis.computability_boundary_map_html(shown))
        wrong = [k for k, v in shown.items() if v != P[k].level]
        if len(shown) < len(P):
            st.warning(f"{len(P) - len(shown)} problem(s) are not placed yet.")
        elif wrong:
            st.warning("These placements do not match their arguments (marked ✘ on the map): " + "; ".join(_title(k) for k in wrong))
        else:
            ui.verdict_box("Every problem is in the region its argument puts it in.")
            case_file.update_arc15_section(_CASE.id, "boundary", **{k: P[k].level for k in P})
            case_file.set_arc15_boundary_classification(_CASE.id, "; ".join(f"{k}: {LEVEL_TEXT[P[k].level]}" for k in P))
            case_file.record_arc15_claim(_CASE.id, "15.8 map", "the twelve catalogue problems are placed on the boundary map as their arguments require", "PROVED")
            if _chomsky_lens(iid):
                kit.mark(iid)
    kit.finished(iid, "Boundary map built, the Chomsky lens added, and both filed.")


CTYPE = [O(c, bd.CHOMSKY_NAMES[c]) for c in bd.CHOMSKY_ORDER]


def _chomsky_lens(iid: str) -> bool:
    """Second half of the synthesis: the Chomsky hierarchy as a DIFFERENT lens on the same languages. Returns True when finished."""
    st.markdown("---")
    st.markdown("### A second lens: the Chomsky hierarchy")
    st.markdown("The map you just built asks what machines can **decide or recognize**. The Chomsky hierarchy asks a different question: what **form of grammar** - and so what memory - "
                "does a language need? Its classes are nested: **" + bd.chomsky_containment_chain() + "** (the empty string is handled by the usual convention and changes nothing here). "
                "The two classifications are related, and they are not the same chain.")
    st.markdown("Here are four grammars you can read from earlier arcs. Uppercase letters are nonterminals.")
    for g in bd.CHOMSKY_GRAMMARS.values():
        st.code(f"{g.title}:  " + ",  ".join(bd._prod_text(p) for p in g.productions), language="text")
    gkeys = list(ui.shown_order(iid + "|g", list(bd.CHOMSKY_GRAMMARS)))
    rows = [(k, bd.CHOMSKY_GRAMMARS[k].title) for k in gkeys]
    answers = {k: bd.classify_grammar_form(bd.CHOMSKY_GRAMMARS[k].productions) for k in gkeys}
    rules_note = "  \n".join(f"- **{bd.CHOMSKY_NAMES[c]}** - rule shape: {bd.CHOMSKY_RULE_SHAPE[c]}" for c in bd.CHOMSKY_ORDER)
    st.markdown("Rule shapes, most restricted first:  \n" + rules_note)
    if not ui.classify_rows(kit, iid, "Step 1. Classify each grammar by the SHAPE OF ITS RULES: the most restricted class whose rule shape it satisfies.", rows, CTYPE, answers,
                            "The form of the rules decides the grammar's type. Check G4: one of its rules erases symbols, so as written it is a Type-0 grammar.", name="g"):
        return False
    lkeys = list(ui.shown_order(iid + "|l", list(bd.CHOMSKY_LANGUAGES)))
    lrows = [(k, bd.CHOMSKY_LANGUAGES[k][0]) for k in lkeys]
    lanswers = {k: bd.CHOMSKY_LANGUAGES[k][1] for k in lkeys}
    st.markdown("A grammar's form is not the same as its language's class. G4 is a Type-0 grammar - yet look at the language it generates. "
                "Evidence from the course: the earlier arcs' automata, the Pumping Lemmas, and the fact that every context-sensitive language is decidable while HALT is not.")
    if not ui.classify_rows(kit, iid, "Step 2. Place each LANGUAGE in the smallest Chomsky class that contains it.", lrows, CTYPE, lanswers,
                            "A language's class is the smallest class that contains it: G4's language is regular (a one-state automaton accepts it) although G4 is written with a Type-0 rule, and HALT needs the full Type-0 power.", name="l"):
        return False
    srows = [(f"s{i}", text) for i, (text, _) in enumerate(bd.LENS_STATEMENTS)]
    order = list(ui.shown_order(iid + "|s", [r for r, _ in srows]))
    srows = [next(x for x in srows if x[0] == r) for r in order]
    sanswers = {f"s{i}": ("yes" if holds else "no") for i, (_, holds) in enumerate(bd.LENS_STATEMENTS)}
    scats = [O("yes", "holds"), O("no", "does not hold")]
    if not ui.classify_rows(kit, iid, "Step 3. Relate the two lenses: which statements hold?", srows, scats, sanswers,
                            "The lenses connect without merging: Type-0 matches 'recognizable', every Type-1 language is decidable, and the decidable languages reach beyond Type-1.", name="s"):
        return False
    place = {k: lanswers[k] for k in bd.CHOMSKY_LANGUAGES}
    st.markdown("Your languages under both lenses:")
    vis.show(vis.computability_boundary_map_html({}, chomsky=place))
    earlier = case_file.get_case(_CASE.id) or {}
    prev = earlier.get("arc13_boundary_classification")
    if prev:
        st.caption(f"From your earlier Case File (Arc 13): {prev.get('language')} - {prev.get('classification')}.")
    case_file.update_arc15_section(_CASE.id, "boundary", **{f"Chomsky: {bd.CHOMSKY_LANGUAGES[k][0]}": bd.CHOMSKY_NAMES[v] for k, v in place.items()})
    case_file.record_arc15_claim(_CASE.id, "15.8 chomsky", "Case #015's language 0^n 1^n 2^n is context-sensitive (Type-1) and not context-free; the Chomsky hierarchy and the computability chain are different lenses", "PROVED")
    return True


# ---------------------------------------------------------------------------------------------------- 8
TOOLS = {"decide": "Give a procedure that always halts (a decider)", "simulate": "Simulate and accept when it halts (a recognizer)", "diag": "Diagonalization: assume a decider and build a machine that opposes it",
         "reduce": "Reduce a known undecidable problem to it", "rice": "Rice's Theorem: a nontrivial property of the language", "dovetail": "Dovetail it with a recognizer for its complement"}


def _prepare(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc158_prepare")
    ui.case_header("Case 015 · Preparation", "Prepare for the unknown case.")
    st.markdown("A new problem will not come labelled. Build the habit: put the questions you will ask, in order.")
    pieces = ui.opts(("dec", "Is there a procedure that always halts and answers correctly? (Try to build one.)"),
                     ("rec", "If not, is there a procedure that at least accepts every yes-instance? (Try to simulate.)"),
                     ("comp", "Is the complement recognizable? (If both are, the problem is decidable.)"),
                     ("hard", "To show undecidability: reduce a known undecidable problem to it, or apply Rice's Theorem if it asks a nontrivial question about a machine's language."),
                     ("scope", "Write down what you have shown and what you have only observed."))
    if not ui.order_steps(kit, iid, "Order the questions.", pieces, ["dec", "rec", "comp", "hard", "scope"], "Each question uses the answer of the previous one.", name="o1"):
        return
    rows = [("A_TM", "A_TM: does M accept w?"), ("NONEMPTY_TM", "Does machine M accept at least one string?"), ("CO_HALT", "Does M run forever on w?"), ("E_DFA", "Does this DFA accept no string?")]
    best = {"A_TM": "reduce", "NONEMPTY_TM": "rice", "CO_HALT": "dovetail", "E_DFA": "decide"}
    cats = [O(k, v) for k, v in TOOLS.items() if k in best.values()]
    if ui.classify_rows(kit, iid, "Which tool settles each problem?", rows, cats, {k: best[k] for k, _ in rows}, "Each problem is settled by the tool that matches what it asks.", name="c1"):
        case_file.set_arc15_proof_strategy(_CASE.id, "ask first for a halting procedure, then a recognizer, then the complement; for undecidability reduce from a known problem or apply Rice's Theorem; record what is shown versus observed")
        case_file.set_arc15_final_conclusion(_CASE.id, "Arc 15: a decider answers every input; HALT is recognizable but not decidable; reductions and Rice's Theorem carry undecidability to other problems; the boundary map places each problem by its argument")
        case_file.record_arc15_claim(_CASE.id, "15.8 prepare", "problems are classified by argument, not by familiarity", "PROVED")
        kit.mark(iid)
    kit.finished(iid, "Computability boundary filed in the Case File.")
    if kit.done(iid):
        st.markdown("**Arc 15 Computational Evidence Dossier** - everything filed so far for this case:")
        vis.show(vis.evidence_dossier_html(case_file.arc15_investigation(_CASE.id)))


# ---------------------------------------------------------------------------------------------------- sandbox
def _sandbox_explore(config: dict[str, Any]) -> None:
    iid = config.get("instance_id", "sandbox_toc15_undecidability")
    st.markdown("#### 🗂️ Undecidability Case Files")
    k = st.selectbox("Problem", list(P), format_func=_title, key=ui.wkey(iid, "p"))
    p = P[k]
    st.markdown(f"**{p.title}** is **{LEVEL_TEXT[p.level]}**.")
    st.markdown(f"Why it is where it is: {p.why_in}")
    st.markdown(f"Why not lower: {p.why_not_lower}")
    vis.show(vis.computability_boundary_map_html({k: p.level}))
