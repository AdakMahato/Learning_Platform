"""Arc 15, Mission 15.5 ("Build the Reduction") - dispatched by config["mode"]. Also serves the `toc_reduction_forge` Sandbox tool through
mode "sandbox_explore" (open experiment; it never completes Learn).

Reductions are built, checked and broken as STRUCTURED objects: `toc_reduction_model.evaluate_reduction` reports the FIRST failing check
(INVALID_DIRECTION, NONCOMPUTABLE_MAPPING, MEMBERSHIP_NOT_PRESERVED, VALID_REDUCTION). The last stages build a real HALT <=m A_TM machine
and verify it against real machines, including one that halts only through an undefined transition.
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc15_machines as am
from components.theory_of_computation import toc_arc15_ui as ui
from components.theory_of_computation import toc_arc15_visuals as vis
from components.theory_of_computation import toc_diagonalization as dg
from components.theory_of_computation import toc_pumping_model as tpm
from components.theory_of_computation import toc_reduction_model as red
from components.theory_of_computation import toc_tm_model as tm

_NAMESPACE = "tm_reduction_forge"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
kit = ui.Kit(_NAMESPACE)
O = ui.Option
PROBES = list(dg.PROBE_SUITE)

CONCLUSIONS = {"target_undecidable": "the target problem B is undecidable", "source_undecidable": "the source problem A is undecidable", "target_decidable": "A is decidable, because B is decidable"}


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "hides_inside")
    dispatch = {
        "hides_inside": _hides_inside, "what_is_reduction": _what_is_reduction, "direction_matters": _direction_matters, "build_mapping": _build_mapping,
        "preserve_membership": _preserve_membership, "must_be_computable": _must_be_computable, "break_fake": _break_fake, "repair_direction": _repair_direction,
        "repair_membership": _repair_membership, "compose": _compose, "start_from_halt": _start_from_halt, "build_halt_to_atm": _build_halt_to_atm,
        "verify_construction": _verify_construction, "sandbox_explore": _sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_reduction_forge mode: '{mode}'")
        return
    ui.inject_css()
    case_file.ensure_case(_CASE, arc_label="Arc 15")
    renderer(config)


def _iid(config: dict[str, Any], default: str) -> str:
    return config.get("instance_id", default)


def _probe(i: int) -> str:
    key, w = PROBES[i]
    return f"{am.MACHINE_FACTS[key].title} on {'the empty input' if w == '' else w}"


def _lbl(w) -> str:
    return "the empty string" if w == "" else repr(w)


# ---------------------------------------------------------------------------------------------------- 1
def _hides_inside(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_hides_inside")
    ui.case_header("Case 015 · Reductions", "One problem hides inside another.")
    st.markdown("**A** = *is the length of w even?*  **B** = *does w end with 0?*  A solver for B can answer A if you first transform w with a mapping f: "
                "**f(w) = 0 if |w| is even, otherwise 1**. Transform strings and compare the two answers.")
    stt = ui.state(iid)
    seen = stt.setdefault("seen", {})
    w = st.text_input("A string w (binary; empty allowed)", key=ui.wkey(iid, "w"), max_chars=10)
    if st.button("Transform and compare", key=ui.wkey(iid, "go")):
        if set(w) - {"0", "1"}:
            st.error("A string must use only the symbols 0 and 1.")
        else:
            seen[w] = True
    for x in seen:
        vis.show(vis.reduction_chain_html("parity_to_last", x))
    members = [x for x in seen if red.PROBLEMS["EVEN_LEN"].member(x)]
    if len(seen) < 4 or not members or len(members) == len(seen):
        st.caption("Try at least four strings, including one in A (even length) and one not in A.")
        return
    if kit.choose(iid, "What did the transformation let you do?",
                  ui.opts(("solve", "Answer the question A by asking the question B about f(w): the two answers always agree", ""),
                          ("same", "Show that A and B are really the same problem written in two different ways, so each answers the other", "A and B are different questions; the mapping only connects their answers."),
                          ("fast", "Make the answer faster, because testing the last symbol of f(w) is quicker than counting all of w", "The point is the relationship between the problems, not speed.")),
                  "solve", "That is a reduction: a way to turn instances of A into instances of B with the same answer.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You used one problem to solve another.")


# ---------------------------------------------------------------------------------------------------- 2
def _what_is_reduction(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_what_is_reduction")
    ui.case_header("Case 015 · Reductions", "What does a reduction actually mean?")
    st.markdown("Test candidate mappings against the requirements before naming them. Each one is checked on real instances.")
    cands = {"parity_to_last": ("EVEN_LEN", "ENDS_0", "target_decidable", "output 0 if |w| is even, otherwise 1"),
             "append_zero": ("EVEN_LEN", "ENDS_0", "target_decidable", "output w followed by 0"),
             "ask_halt_oracle": ("HALT_PROBE", "ENDS_0", "target_undecidable", "output 0 if M halts on w, otherwise 1")}
    stt = ui.state(iid)
    tested = stt.setdefault("tested", {})
    pick = st.selectbox("Candidate mapping", list(cands), format_func=lambda k: cands[k][3], key=ui.wkey(iid, "cand"))
    if st.button("Check against the requirements", key=ui.wkey(iid, "cand_go")):
        a_, b_, c_, _ = cands[pick]
        tested[pick] = red.evaluate_reduction(pick, a_, b_, c_)
    for k, v in tested.items():
        st.markdown(f"**{cands[k][3]}**")
        vis.show(vis.reduction_direction_checker_html(v, cands[k][0], cands[k][1], cands[k][2]))
    if len(tested) < 2:
        st.caption(f"{len(tested)}/2 candidates tested.")
        return
    opts = ui.opts(("comp", "f can be computed by a machine that always halts"), ("iff", "w is in A exactly when f(w) is in B, for EVERY w"),
                   ("one", "f is one-to-one (different inputs give different outputs)"), ("id", "f(w) = w"), ("dec", "A and B are both decidable"),
                   ("mem", "f sends members of A to members of B (and nothing is required of non-members)"))
    if not kit.choose_many(iid, "Select every requirement of a mapping reduction A ≤m B.", opts, {"comp", "iff"},
                           "Computable, and membership preserved in BOTH directions: members to members and non-members to non-members.", name="m1"):
        return
    if kit.choose(iid, "Suppose A ≤m B and B is decidable. What follows?",
                  ui.opts(("adec", "A is decidable: compute f(w) and run the decider for B", ""),
                          ("bdec", "Nothing: B being decidable says nothing at all about whether A is decidable", "The mapping gives a decider for A from one for B."),
                          ("aund", "A is undecidable, because a decider for B has to be at least as hard to build", "A decider for B would give one for A.")),
                  "adec", "Compute f(w), then ask B's decider: its answer is A's answer.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You stated the definition and its first consequence.")


# ---------------------------------------------------------------------------------------------------- 3
def _direction_matters(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_direction_matters")
    ui.case_header("Case 015 · Reductions", "Direction matters.")
    st.markdown("Make a claim about a reduction and see which check fails first. Hardness flows **from the problem you know is hard to the one you want to show hard**.")
    maps = {"parity_to_last": "parity_to_last: EVEN_LEN → ENDS_0", "reverse": "reverse: ENDS_0 → STARTS_0", "ask_halt_oracle": "ask_halt_oracle: HALT → ENDS_0"}
    mk = st.selectbox("Mapping", list(maps), format_func=lambda k: maps[k], key=ui.wkey(iid, "m"))
    probs = list(red.PROBLEMS)
    a = st.selectbox("Claimed source A", probs, key=ui.wkey(iid, "a"))
    b = st.selectbox("Claimed target B", probs, index=1, key=ui.wkey(iid, "b"))
    concl = st.selectbox("Conclusion", list(CONCLUSIONS), format_func=lambda k: CONCLUSIONS[k], key=ui.wkey(iid, "c"))
    stt = ui.state(iid)
    seen = stt.setdefault("seen", {})
    if st.button("Evaluate the claim", key=ui.wkey(iid, "go")):
        v = red.evaluate_reduction(mk, a, b, concl)
        seen[v.status] = (a, b, concl)
        stt["last"] = (mk, a, b, concl)
    last = stt.get("last")
    if last:
        v = red.evaluate_reduction(*last)
        vis.show(vis.reduction_direction_checker_html(v, last[1], last[2], last[3]))
    st.caption("Statuses seen: " + (", ".join(sorted(seen)) or "none yet"))
    if red.INVALID_DIRECTION not in seen or red.VALID_REDUCTION not in seen:
        st.caption("Find a claim that is VALID_REDUCTION and a claim that is INVALID_DIRECTION.")
        return
    if kit.choose(iid, "You want to prove a NEW problem P undecidable, and you know HALT is undecidable. Which reduction do you build?",
                  ui.opts(("halt_to_p", "HALT ≤m P: turn HALT instances into P instances", ""),
                          ("p_to_halt", "P ≤m HALT: turn P instances into HALT instances", "That would show P is no harder than HALT, which says nothing about P being hard."),
                          ("either", "Either one works", "Only one direction carries hardness onto P.")),
                  "halt_to_p", "If P were decidable, then HALT ≤m P would give a decider for HALT. That is the direction that transfers undecidability.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You found that only one direction of a reduction carries hardness.")


# ---------------------------------------------------------------------------------------------------- 4
def _build_mapping(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_build_mapping")
    ui.case_header("Case 015 · Reductions", "Build the mapping.")
    st.markdown("Goal: reduce **EVEN_LEN** (is |w| even?) to **ENDS_0** (does w end with 0?). Choose a mapping and test it against every string up to length 6.")
    cands = {"identity": "output w unchanged", "constant_zero": "always output 0", "append_zero": "output w followed by 0", "parity_to_last": "output 0 if |w| is even, otherwise 1"}
    key = st.radio("Mapping f", list(ui.shown_order(iid, list(cands))), format_func=lambda k: cands[k], key=ui.wkey(iid, "f"))
    stt = ui.state(iid)
    if st.button("Test the mapping", key=ui.wkey(iid, "test")):
        stt["tested"] = key
    t = stt.get("tested")
    if not t:
        return
    m = red.MAPPINGS[t]
    bad = red.first_failure(m)
    if bad is not None:
        fx = m.apply(bad)
        ui.verdict_box(f"Not a reduction: for w = {_lbl(bad)} the answer to A is {'yes' if red.PROBLEMS['EVEN_LEN'].member(bad) else 'no'}, "
                       f"but f(w) = {_lbl(fx)} and the answer to B is {'yes' if red.PROBLEMS['ENDS_0'].member(fx) else 'no'}.", bounded=True)
        return
    ui.verdict_box("Every string up to length 6 keeps its answer under f (evidence), and the rule explains why for every string: f writes 0 exactly when the length is even.")
    kit.mark(iid)
    kit.finished(iid, "You built a mapping that preserves membership.")


# ---------------------------------------------------------------------------------------------------- 5
def _preserve_membership(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_preserve_membership")
    ui.case_header("Case 015 · Reductions", "Preserve membership.")
    st.markdown("With f(w) = 0 if |w| is even, otherwise 1, say for each string whether **f(w) is in B** (does it end with 0?). Then compare with whether w is in A.")
    strings = ["", "1", "01", "111", "0101", "00100"]
    m = red.MAPPINGS["parity_to_last"]
    rows = [(f"r{i}", f"f({'the empty string' if w == '' else w}) = {m.apply(w)}") for i, w in enumerate(strings)]
    answers = {f"r{i}": ("yes" if red.PROBLEMS["ENDS_0"].member(m.apply(w)) else "no") for i, w in enumerate(strings)}
    cats = ui.opts(("yes", "f(w) is in B"), ("no", "f(w) is not in B"))
    if not ui.classify_rows(kit, iid, "Is f(w) in B?", rows, cats, answers, "Compute whether f(w) ends with 0 for each row.", name="c1"):
        return
    ui.evidence("<br>".join(f"{('ε' if w == '' else w):>6}: w in A = {red.PROBLEMS['EVEN_LEN'].member(w)}, f(w) in B = {red.PROBLEMS['ENDS_0'].member(m.apply(w))}" for w in strings))
    if kit.choose(iid, "Compare the two columns. What is true for every row?",
                  ui.opts(("same", "w is in A exactly when f(w) is in B: the two answers agree in every row", ""),
                          ("up", "Whenever w is in A, f(w) is in B, and that is all that is needed", "Non-members of A must also go to non-members of B."),
                          ("diff", "The columns are opposites: wherever w is in A, f(w) is not in B", "Look at the rows again.")),
                  "same", "Preservation runs both ways: yes-instances to yes-instances and no-instances to no-instances.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You checked membership preservation row by row.")


# ---------------------------------------------------------------------------------------------------- 6
def _must_be_computable(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_must_be_computable")
    ui.case_header("Case 015 · Reductions", "The mapping must be computable.")
    st.markdown("Here is a mapping from HALT instances to ENDS_0 instances: **f(M, w) = 0 if M halts on w, otherwise 1**. It preserves membership: (M, w) is in HALT exactly when f(M, w) ends with 0.")
    ui.evidence("<br>".join(f"{_probe(i)} → f = {red.MAPPINGS['ask_halt_oracle'].apply(PROBES[i])}" for i in range(0, len(PROBES), 3)))

    def reveal(correct: bool) -> None:
        v = red.evaluate_reduction("ask_halt_oracle", "HALT_PROBE", "ENDS_0", "target_undecidable")
        vis.show(vis.reduction_direction_checker_html(v, "HALT_PROBE", "ENDS_0", "target_undecidable"))

    res = kit.predict(iid, "Is this a valid reduction of HALT to ENDS_0?", ui.opts(("yes", "Yes: membership is preserved"), ("no", "No")), "no", name="p1", reveal=reveal)
    if res is None:
        return
    if kit.choose(iid, "Why does this f fail even though membership is preserved?",
                  ui.opts(("comp", "To compute f(M, w) you would have to know whether M halts on w - computing f would decide HALT", ""),
                          ("slow", "It is too slow: computing f(M, w) takes longer than any machine is allowed to run", "The problem is not speed: no algorithm computes it at all."),
                          ("wrong", "It sends some members of HALT to non-members of ENDS_0, so membership is not preserved", "Membership IS preserved here.")),
                  "comp", "A reduction must be an algorithm. An f that needs the answer to be computed proves nothing.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You met a mapping that preserves membership and is still not a reduction.")


# ---------------------------------------------------------------------------------------------------- 7
def _break_fake(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_break_fake")
    ui.case_header("Case 015 · Reductions", "Break the fake reduction.")
    claims = [("a", "ask_halt_oracle", "HALT_PROBE", "ENDS_0", "target_undecidable", "Claim 1: HALT ≤m ENDS_0 by 'output 0 if M halts on w'; so ENDS_0 is undecidable."),
              ("b", "append_zero", "EVEN_LEN", "ENDS_0", "target_decidable", "Claim 2: EVEN_LEN ≤m ENDS_0 by 'append 0'; so EVEN_LEN is decidable."),
              ("c", "reverse", "STARTS_0", "ENDS_0", "target_undecidable", "Claim 3: STARTS_0 ≤m ENDS_0 by 'reverse the string'; so ENDS_0 is undecidable."),
              ("d", "parity_to_last", "EVEN_LEN", "ENDS_0", "source_undecidable", "Claim 4: EVEN_LEN ≤m ENDS_0 by 'output 0 if |w| is even'; so EVEN_LEN is undecidable.")]
    rows = [(k, text) for k, _, _, _, _, text in claims]
    answers = {k: red.evaluate_reduction(m, s, t, c).status for k, m, s, t, c, _ in claims}
    cats = ui.opts((red.INVALID_DIRECTION, "the direction is wrong"), (red.NONCOMPUTABLE_MAPPING, "the mapping cannot be computed"),
                   (red.MEMBERSHIP_NOT_PRESERVED, "membership is not preserved"), (red.VALID_REDUCTION, "a valid reduction"))
    if ui.classify_rows(kit, iid, "Find the first thing that is wrong with each claim.", rows, cats, answers,
                        "Direction, computability and membership are checked in that order, and each claim fails at a different one.", name="c1"):
        kit.mark(iid)
    kit.finished(iid, "You diagnosed four fake reductions.")


# ---------------------------------------------------------------------------------------------------- 8
def _repair_direction(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_repair_direction")
    ui.case_header("Case 015 · Reductions", "Repair the direction.")
    st.markdown("A student wants to show that **A_TM** is undecidable and writes: *\"I reduce A_TM to HALT, so A_TM is as hard as HALT.\"* Repair the claim.")
    probs = ["HALT", "A_TM", "EVEN_LEN", "ENDS_0"]
    c1, c2 = st.columns(2)
    src = c1.selectbox("Reduce …", probs, index=1, key=ui.wkey(iid, "s"))
    tgt = c2.selectbox("… to", probs, index=0, key=ui.wkey(iid, "t"))
    st.caption("Known: HALT is undecidable. EVEN_LEN and ENDS_0 are decidable. A_TM is the problem to classify.")
    stt = ui.state(iid)
    if st.button("Check the repaired claim", key=ui.wkey(iid, "go")):
        stt["last"] = (src, tgt)
    last = stt.get("last")
    if not last:
        return
    s, t = last
    if t != "A_TM":
        st.warning("The goal is to show something about A_TM: it must be the target of the reduction, because hardness flows into the target.")
        return
    if s == "A_TM":
        st.warning("A_TM cannot be reduced to itself: that proves nothing.")
        return
    if s in ("EVEN_LEN", "ENDS_0"):
        st.warning(f"{s} is decidable, so a reduction from it would not transfer any hardness.")
        return
    ui.verdict_box("HALT ≤m A_TM: if A_TM had a decider, composing it with the mapping would decide HALT. So A_TM is undecidable - once the mapping is built.")
    kit.mark(iid)
    kit.finished(iid, "You repaired the direction of the claim.")


# ---------------------------------------------------------------------------------------------------- 9
def _repair_membership(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_repair_membership")
    ui.case_header("Case 015 · Reductions", "Repair the membership claim.")
    st.markdown("This mapping from EVEN_LEN to ENDS_0 is broken: it outputs **0** for even lengths and **0** for odd lengths. Repair it by changing its outputs.")
    c1, c2 = st.columns(2)
    e = c1.selectbox("Output for even length", ["0", "1"], key=ui.wkey(iid, "e"))
    o = c2.selectbox("Output for odd length", ["0", "1"], index=0, key=ui.wkey(iid, "o"))
    stt = ui.state(iid)
    if st.button("Test the repaired mapping", key=ui.wkey(iid, "go")):
        stt["last"] = (e, o)
    last = stt.get("last")
    if not last:
        return
    m = red.parity_mapping(*last)
    bad = red.first_failure(m)
    if bad is not None:
        fx = m.apply(bad)
        ui.verdict_box(f"Still broken: w = {_lbl(bad)} has {'even' if len(bad) % 2 == 0 else 'odd'} length, so it is {'in' if len(bad) % 2 == 0 else 'not in'} A, but f(w) = {fx} is {'in' if fx.endswith('0') else 'not in'} B.", bounded=True)
        return
    ui.verdict_box("Repaired: every string up to length 6 keeps its answer.")
    kit.mark(iid)
    kit.finished(iid, "You repaired the mapping so that both members and non-members are preserved.")


# ---------------------------------------------------------------------------------------------------- 10
def _compose(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_compose")
    ui.case_header("Case 015 · Reductions", "Compose two reductions.")
    st.markdown("Chain two mappings: first f, then g. Choose them and check the composite.")
    keys = ["parity_to_last", "reverse", "append_zero"]
    names = {k: f"{k}: {red.MAPPINGS[k].source} → {red.MAPPINGS[k].target}" for k in keys}
    f = st.selectbox("First mapping f", keys, format_func=lambda k: names[k], key=ui.wkey(iid, "f"))
    g = st.selectbox("Second mapping g", keys, index=1, format_func=lambda k: names[k], key=ui.wkey(iid, "g"))
    stt = ui.state(iid)
    if st.button("Compose", key=ui.wkey(iid, "go")):
        stt["last"] = (f, g)
    last = stt.get("last")
    if not last:
        return
    try:
        comp = red.compose_mappings(*last)
    except ValueError as exc:
        st.warning(str(exc))
        return
    bad = red.first_failure(comp)
    if bad is not None:
        ui.verdict_box(f"The composite is not a reduction: it fails on {_lbl(bad)} (one of the two mappings already failed).", bounded=True)
        return
    ui.evidence(f"{comp.source} ≤m {comp.target} by: {comp.description}; computable: {comp.computable}")
    vis.show(vis.reduction_chain_html("parity_to_last", "01") if last == ("parity_to_last", "reverse") else "")
    if kit.choose(iid, "If A ≤m B and B ≤m C, both by computable mappings that preserve membership, what follows?",
                  ui.opts(("ac", "A ≤m C: run f, then g; the composite is computable and preserves membership", ""),
                          ("ca", "C ≤m A: reductions can be chained, and the chain runs from the last problem back to the first", "Reductions chain in the direction they were built."),
                          ("none", "Nothing follows: the composite of two mappings is not a mapping and needs a new proof", "You just chained two.")),
                  "ac", "Chains of reductions carry hardness along: if A is hard and A ≤m B ≤m C, then C is hard too.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You composed two reductions.")


# ---------------------------------------------------------------------------------------------------- 11
def _start_from_halt(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_start_from_halt")
    ui.case_header("Case 015 · From HALT", "Start from HALT.")
    st.markdown("**HALT** = {<M, w> : M halts on w, accepting or rejecting}. **A_TM** = {<M, w> : M ACCEPTS w}. They are different problems. "
                "Say, for three behaviors of M on w, which problem the pair <M, w> belongs to.")
    rows = [("a", "M accepts w"), ("b", "M halts on w by rejecting"), ("c", "M runs forever on w")]
    cats = ui.opts(("both", "in HALT and in A_TM"), ("halt", "in HALT but not in A_TM"), ("neither", "in neither"))
    if not ui.classify_rows(kit, iid, "Which problem does <M, w> belong to?", rows, cats, {"a": "both", "b": "halt", "c": "neither"},
                            "Accepting is a way of halting, so every pair in A_TM is in HALT - but a machine that halts by rejecting is in HALT only.", name="c1"):
        return
    st.markdown("Plan the proof that **A_TM is undecidable** by reduction from HALT. Order the steps.")
    pieces = ui.opts(("known", "Start from a problem known to be undecidable: HALT."), ("assume", "Assume, for contradiction, that A_TM has a decider."),
                     ("map", "Build a computable mapping f from HALT instances to A_TM instances with <M,w> in HALT iff f(<M,w>) in A_TM."),
                     ("decide", "Decide HALT: compute f(<M,w>) and run the A_TM decider on it."), ("contra", "That decides HALT, which is impossible; so A_TM has no decider."))
    if ui.order_steps(kit, iid, "Order the plan.", pieces, ["known", "assume", "map", "decide", "contra"], "The next two stages build and check the mapping f.", name="o1"):
        kit.mark(iid)
    kit.finished(iid, "You planned the reduction from HALT.")


# ---------------------------------------------------------------------------------------------------- 12
def _build_halt_to_atm(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_build_halt_to_atm")
    ui.case_header("Case 015 · From HALT", "Build HALT ≤m A_TM.")
    st.markdown("Given <M, w>, the mapping builds a REAL machine **N** that ignores its input, writes w onto its tape, runs M, and accepts as soon as M halts - whether M accepts or rejects. "
                "Build N for at least four pairs (include one where M never halts) and run it.")
    stt = ui.state(iid)
    built = stt.setdefault("built", {})
    idx = st.selectbox("Pair <M, w>", range(len(PROBES)), format_func=_probe, key=ui.wkey(iid, "p"))
    if st.button("Build and run N", key=ui.wkey(iid, "go")):
        key, w = PROBES[idx]
        n = red.build_halt_to_atm_machine(am.machine(key), w)
        run = tm.run_deterministic(n, "0", 400)
        built[idx] = {"states": len(n.states), "rules": len(n.transitions), "status": run.status, "halts": dg.halts_truth(key, w) == dg.HALTS}
    for i, b in built.items():
        verdict = "ACCEPTED (so M halts on w)" if b["status"] == tm.STATUS_ACCEPTED else "STEP LIMIT REACHED (bounded observation)"
        ui.evidence(f"{_probe(i)}: N has {b['states']} states and {b['rules']} rules; run on 0 → {verdict}")
    if len(built) < 4 or not any(not b["halts"] for b in built.values()):
        st.caption("Build at least four, including a pair where M never halts.")
        return
    if kit.choose(iid, "N accepts when M halts - even when M halts by REJECTING. Why is that the right design?",
                  ui.opts(("halt", "The question is whether M HALTS, not whether it accepts; N's accept state stands for 'M halted'", ""),
                          ("acc", "So that N accepts exactly the strings M accepts, which is what the mapping for HALT has to preserve", "The mapping is for HALT, which asks only whether M halts."),
                          ("rej", "Rejection and acceptance are the same thing for the purposes of the question, so either one will do", "They differ; both count as halting, which is what HALT asks about.")),
                  "halt", "Both of M's halting states are redirected into N's single accept state.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You built the HALT ≤m A_TM machine for real pairs.")


# ---------------------------------------------------------------------------------------------------- 13
def _undefined_machine() -> tm.TM:
    """A machine whose only rule moves right over 0s; on a blank there is NO rule, so it halts by the implicit-reject convention."""
    return tm.TM(states=["q0", "q_acc", "q_rej"], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"], blank="_", start="q0", accept_state="q_acc", reject_state="q_rej",
                 transitions=[tm.TMTransition("q0", "0", "0", tm.RIGHT, "q0")])


def _verify_construction(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc155_verify_construction")
    ui.case_header("Case 015 · From HALT", "Verify the construction.")
    st.markdown("A construction is not verified by building it once. Run the constructed machine N for every real pair and compare it with what M actually does; then test the awkward case, a machine that halts only because a rule is missing.")
    stt = ui.state(iid)
    if st.button("Verify on all 14 real pairs", key=ui.wkey(iid, "all")):
        stt["rows"] = red.halt_reduction_table(PROBES)
    rows = stt.get("rows")
    if not rows:
        return
    lines = []
    for r in rows:
        lines.append(f"{am.MACHINE_FACTS[r['machine']].title} on {r['input'] or 'ε'}: M {'halts' if r['halts'] else 'never halts'}; N → {r['n_status'] if r['n_status'] == 'ACCEPTED' else 'STEP LIMIT REACHED'} {'✔ agree' if r['agree'] else '✘ DISAGREE'}")
    ui.evidence("<br>".join(lines))
    ok = all(r["agree"] for r in rows)
    st.markdown(f"**{sum(r['agree'] for r in rows)}/{len(rows)}** pairs agree." + (" On the pairs where M never halts, N reached the step limit - a bounded observation; the construction explains why: N never leaves M's run." if ok else ""))
    if not ok:
        return
    if st.button("Also test a machine that halts through an undefined transition", key=ui.wkey(iid, "undef")):
        n = red.build_halt_to_atm_machine(_undefined_machine(), "0")
        stt["undef"] = tm.run_deterministic(n, "1", 400).status
    if stt.get("undef") is None:
        return
    ui.evidence(f"Machine with no rule for a blank, input 0: N → {stt['undef']}")
    if kit.choose(iid, "M has no rule for a blank and so halts there. Why must the construction send such a missing rule to N's accept state?",
                  ui.opts(("halt", "An undefined rule halts M, and HALT counts every halt: if N got stuck there it would reject and the mapping would fail", ""),
                          ("ignore", "Undefined rules never matter, because a machine that reaches a missing rule has not halted but merely run out of instructions", "This M halts exactly because of one."),
                          ("loop", "An undefined rule makes M run forever, because without a rule the machine has nothing to do on that cell", "By this course's convention an undefined transition halts and rejects.")),
                  "halt", "Without that redirection N would reject on this input while M halts: membership would not be preserved.", name="q1"):
        case_file.add_arc15_record(_CASE.id, "reductions", {"source": "HALT", "target": "A_TM", "status": red.VALID_REDUCTION, "verified_on": f"{len(rows)} real pairs and an undefined-transition halt"}, key="source")
        case_file.record_arc15_claim(_CASE.id, "15.5 verify", "HALT ≤m A_TM by the constructed machine N", "TESTED")
        case_file.set_arc15_reduction(_CASE.id, "HALT", "A_TM", "N accepts exactly when M halts on w (either verdict, including an undefined transition)")
        kit.mark(iid)
    kit.finished(iid, "Reduction filed in the Case File.")


# ---------------------------------------------------------------------------------------------------- sandbox
def _sandbox_explore(config: dict[str, Any]) -> None:
    iid = config.get("instance_id", "sandbox_toc15_reduction")
    st.markdown("#### 🔗 Reduction Forge")
    keys = list(am.MACHINE_FACTS)
    key = st.selectbox("Machine M", keys, format_func=lambda k: am.MACHINE_FACTS[k].title, key=ui.wkey(iid, "m"))
    w = st.text_input("Input w (binary)", key=ui.wkey(iid, "w"), max_chars=12)
    if set(w) - {"0", "1"}:
        st.error("An input must use only the symbols 0 and 1.")
        return
    n = red.build_halt_to_atm_machine(am.machine(key), w)
    run = tm.run_deterministic(n, "0", 400)
    truth = dg.halts_truth(key, w) == dg.HALTS
    st.markdown(f"N has {len(n.states)} states and {len(n.transitions)} rules. Running N on `0`: **{run.status}**. M {'halts' if truth else 'never halts'} on w (by its construction).")
    if run.status == tm.STATUS_TRUNCATED:
        st.caption("STEP LIMIT REACHED is a bounded observation, not a proof that N never accepts.")
