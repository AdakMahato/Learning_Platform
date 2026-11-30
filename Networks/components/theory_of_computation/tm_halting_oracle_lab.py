"""Arc 15, Mission 15.4 ("Outsmart the Halting Oracle") - the flagship. Dispatched by config["mode"]. Also serves the
`toc_halting_oracle_lab` and `toc_diagonal_machine_lab` Sandbox tools through mode "sandbox_explore" (never completes Learn).

The learner tests candidate oracles on real machines, treats one as a black box, builds the reversal rule and the diagonal machine D, and
assembles the proof piece by piece. Every piece is derived (`toc_diagonalization.build_diagonal_proof`): the contradiction is never a stored
string, and the theorem is shown only after the pieces of the proof are correct.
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
from components.theory_of_computation import toc_tm_encoding as enc

_NAMESPACE = "tm_halting_oracle_lab"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
kit = ui.Kit(_NAMESPACE)
O = ui.Option
H, N = dg.HALTS, dg.DOES_NOT_HALT
ORACLE = {dg.oracle_id(o): o for o in dg.ORACLES}


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "dream_machine")
    dispatch = {
        "dream_machine": _dream_machine, "test_oracle": _test_oracle, "black_box": _black_box, "ask_about_machine": _ask_about_machine, "reversal_rule": _reversal_rule,
        "construct_diagonal": _construct_diagonal, "own_description": _own_description, "branch_one": lambda c: _branch(c, "toc154_branch_one", H),
        "branch_two": lambda c: _branch(c, "toc154_branch_two", N), "compare": _compare, "locate_contradiction": _locate_contradiction, "not_a_bug": _not_a_bug,
        "state_theorem": _state_theorem, "theorem_limits": _theorem_limits, "reconstruct_proof": _reconstruct_proof, "sandbox_explore": _sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_halting_oracle_lab mode: '{mode}'")
        return
    ui.inject_css()
    case_file.ensure_case(_CASE, arc_label="Arc 15")
    renderer(config)


def _iid(config: dict[str, Any], default: str) -> str:
    return config.get("instance_id", default)


def _probe_label(key: str, w: str) -> str:
    return f"{am.MACHINE_FACTS[key].title} on {'the empty input' if w == '' else w}"


PROBES = list(dg.PROBE_SUITE)


# ---------------------------------------------------------------------------------------------------- 1
def _dream_machine(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_dream_machine")
    ui.case_header("Case 015 · The Oracle", "The dream machine.")
    st.markdown("Imagine a machine **H** that takes any program and any input and, without ever running forever itself, answers **HALTS** or **DOES NOT HALT** - correctly, every time. "
                "You can ask it about the programs below. (Here its answers come from what is known about each machine by its construction - an *imagined* H. Whether a real one can exist is the question of this mission.)")
    stt = ui.state(iid)
    asked = stt.setdefault("asked", {})
    idx = st.selectbox("Ask H about", range(len(PROBES)), format_func=lambda i: _probe_label(*PROBES[i]), key=ui.wkey(iid, "q"))
    if st.button("Ask H", key=ui.wkey(iid, "ask")):
        asked[idx] = dg.halts_truth(*PROBES[idx])
    for i, ans in asked.items():
        ui.evidence(f"H({_probe_label(*PROBES[i])}) = {ans}")
    if len(asked) < 4:
        st.caption(f"{len(asked)}/4 questions asked.")
        return
    if kit.choose(iid, "What would a PERFECT H have to promise?",
                  ui.opts(("all", "For every program and every input: it stops, and its answer is correct", ""),
                          ("most", "It answers correctly on the programs that people normally write, and may fail on strange ones", "The promise must cover every program and input."),
                          ("halt", "It answers correctly whenever it stops, though it is allowed to run on forever for some programs", "It must also always stop: a halting-checker that can run forever answers nothing."),
                          ("run", "It simply runs the given program on the given input and reports what happened when it was done", "That fails on programs that never stop.")),
                  "all", "Total and correct on every program and input. Those are the two promises the rest of the mission puts under pressure.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You stated exactly what a perfect halting oracle would promise.")


# ---------------------------------------------------------------------------------------------------- 2
def _test_oracle(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_test_oracle")
    ui.case_header("Case 015 · The Oracle", "Test the oracle.")
    st.markdown("Five candidate oracles are on the bench. Test each on the 14 real (machine, input) probes and compare its answers with what the machines actually do.")
    stt = ui.state(iid)
    tested = stt.setdefault("tested", {})
    for o in dg.ORACLES:
        oid = dg.oracle_id(o)
        if st.button(f"Test: {o.title}", key=ui.wkey(iid, f"t_{oid}")):
            rep = dg.oracle_report(o)
            tested[oid] = sum(r["correct"] for r in rep)
        if oid in tested:
            rep = dg.oracle_report(o)
            wrong = [r for r in rep if not r["correct"]]
            ui.evidence(f"{o.title} ({o.description}): right on {tested[oid]}/{len(rep)} probes" + ("; wrong on: " + "; ".join(_probe_label(r['machine'], r['input']) for r in wrong[:3]) if wrong else ""))
    if len(tested) < len(dg.ORACLES):
        st.caption(f"{len(tested)}/{len(dg.ORACLES)} oracles tested.")
        return
    survivors = [dg.oracle_id(o) for o in dg.ORACLES if all(r["correct"] for r in dg.oracle_report(o))]
    st.markdown(f"**{len(survivors)}** of the five oracles were right on every probe.")
    if kit.choose(iid, "Two oracles passed every probe. What does that show?",
                  ui.opts(("ev", "Only that they pass these 14 probes: it is evidence, and says nothing yet about every program", ""),
                          ("proof", "They are correct halting oracles, because passing every probe leaves no case where they are wrong", "A finite set of tests cannot establish a statement about all programs."),
                          ("same", "They must be the same oracle underneath, because two different ones cannot agree on 14 probes", "Two different oracles can agree on a finite set of tests.")),
                  "ev", "Passing tests is evidence. The next stages ask whether ANY oracle can pass every test.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You tested five oracles and saw that passing tests is not a proof.")


# ---------------------------------------------------------------------------------------------------- 3
def _black_box(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_black_box")
    ui.case_header("Case 015 · The Oracle", "Treat the oracle as a black box.")
    hidden_id = ui.shown_order(iid, ["always_halts", "never_halts", "budget_5"])[0]
    hidden = ORACLE[hidden_id]
    st.markdown("A sealed oracle answers any probe. You may only look at its answers. Ask it questions, then say which of the five candidate oracles it is.")
    stt = ui.state(iid)
    asked = stt.setdefault("asked", {})
    idx = st.selectbox("Ask the sealed oracle about", range(len(PROBES)), format_func=lambda i: _probe_label(*PROBES[i]), key=ui.wkey(iid, "q"))
    if st.button("Ask the sealed oracle", key=ui.wkey(iid, "ask")):
        asked[idx] = dg.oracle_predict(hidden, *PROBES[idx])
    for i, ans in asked.items():
        ui.evidence(f"sealed oracle({_probe_label(*PROBES[i])}) = {ans}")
    if not asked:
        return
    cand = list(dg.ORACLES)
    order = ui.shown_order(iid + "|g", [dg.oracle_id(o) for o in cand])
    pick = st.radio("Which candidate is it?", range(len(order)), format_func=lambda i: ORACLE[order[i]].title + " - " + ORACLE[order[i]].description, index=None, key=ui.wkey(iid, "guess"))
    if st.button("Name the oracle", key=ui.wkey(iid, "name")) and pick is not None:
        guess = ORACLE[order[pick]]
        clash = next((i for i in asked if dg.oracle_predict(guess, *PROBES[i]) != asked[i]), None)
        if clash is not None:
            st.warning(f"{guess.title} would not have answered {_probe_label(*PROBES[clash])} the way the sealed oracle did.")
        elif dg.oracle_id(guess) == hidden_id:
            stt["solved"] = True
        else:
            st.warning("Every answer so far is consistent with that candidate - and with the sealed oracle, which is a different one. Ask a question that tells them apart.")
    if stt.get("solved"):
        st.success("Identified. Notice what you used: only the oracle's answers. Nothing about how it works inside was ever visible - and the proof will need nothing more.")
        kit.mark(iid)
    kit.finished(iid, "You identified an oracle from its answers alone.")


# ---------------------------------------------------------------------------------------------------- 4
def _ask_about_machine(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_ask_about_machine")
    ui.case_header("Case 015 · The Oracle", "Ask the oracle about a machine.")
    st.markdown("An oracle receives a program as DATA: the machine's description and its input, as one object <M,w>. Build a query.")
    keys = ["contains_one_decider", "find_one_recognizer", "scan_accept_ones"]
    key = st.selectbox("Machine M", keys, format_func=lambda k: am.MACHINE_FACTS[k].title, key=ui.wkey(iid, "m"))
    w = st.text_input("Input w (binary)", key=ui.wkey(iid, "w"), max_chars=12)
    if set(w) - {"0", "1"}:
        st.error("An input must use only the symbols 0 and 1.")
        return
    stt = ui.state(iid)
    if st.button("Encode the query", key=ui.wkey(iid, "enc")):
        stt["query"] = (key, w)
    q = stt.get("query")
    if not q:
        return
    code = enc.encode(am.machine(q[0]))
    st.code(f"<M>  = {code}\n<w>  = {q[1] or '(empty)'}\nquery <M,w> = ⟨ <M> , <w> ⟩   ({len(code) + len(q[1])} symbols)", language="text")
    back = enc.decode(code)
    st.caption(f"Decoding <M> gives back a machine with {len(back.states)} states and {len(back.transitions)} rules: the description loses nothing.")
    if kit.choose(iid, "What does the oracle receive when you ask about M and w?",
                  ui.opts(("data", "One finite string that describes M together with w - a program is data", ""),
                          ("run", "A running copy of M, which the oracle steps forward until it can decide the answer", "It receives a description, not a running machine."),
                          ("verdict", "The answer to the question, which the asker has already worked out before the query is posed", "The answer is what the oracle must produce."),
                          ("tape", "Only the tape contents of M on w, since the rules of M are not needed to answer the question", "M's rules are part of the query.")),
                  "data", "A program written down is just a string, which is exactly why a machine can be given to another machine - and, later, to itself.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You encoded a program as data for the oracle.")


# ---------------------------------------------------------------------------------------------------- 5
def _reversal_rule(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_reversal_rule")
    ui.case_header("Case 015 · The Construction", "Build the reversal rule.")
    st.markdown("From a halting oracle H we will build a machine D that **does the opposite** of what H predicts about a machine run on its own description. Choose D's action for each possible answer.")
    c1, c2 = st.columns(2)
    acts = ["—", "D halts", "D loops forever"]
    when_h = c1.selectbox("If H says <M,M> HALTS …", acts, key=ui.wkey(iid, "h"))
    when_n = c2.selectbox("If H says <M,M> DOES NOT HALT …", acts, key=ui.wkey(iid, "n"))
    stt = ui.state(iid)
    if st.button("Test the rule", key=ui.wkey(iid, "test")):
        stt["tested"] = (when_h, when_n)
    t = stt.get("tested")
    if not t:
        return
    h_action, n_action = t
    if "—" in t:
        st.warning("Both answers need an action.")
        return
    behaves = {"D halts": H, "D loops forever": N}
    agrees = [behaves[h_action] == H, behaves[n_action] == N]
    ui.evidence(f"if H says HALTS then D {'halts' if behaves[h_action] == H else 'does not halt'} - {'agrees with' if agrees[0] else 'opposes'} H<br>"
                f"if H says DOES NOT HALT then D {'halts' if behaves[n_action] == H else 'does not halt'} - {'agrees with' if agrees[1] else 'opposes'} H")
    if agrees[0] or agrees[1]:
        st.warning("A rule that agrees with H on some answer can never catch H being wrong on that answer. The rule must oppose H in BOTH cases.")
        return
    ui.verdict_box("The rule opposes H on both answers.")
    kit.mark(iid)
    kit.finished(iid, "You built the reversal rule.")


# ---------------------------------------------------------------------------------------------------- 6
def _construct_diagonal(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_construct_diagonal")
    ui.case_header("Case 015 · The Construction", "Construct the diagonal machine.")
    st.markdown("Assemble the machine **D** from its four instructions, in the order D executes them.")
    pieces = ui.opts(("read", "Read the input <M>: the description of some machine M."),
                     ("pair", "Form the pair <M,M>: M's description given to itself as its own input."),
                     ("ask", "Run H on <M,M> and read its answer."),
                     ("flip", "If H answered HALTS, loop forever; if H answered DOES NOT HALT, halt."))
    if ui.order_steps(kit, iid, "Put D's instructions in order.", pieces, ["read", "pair", "ask", "flip"], "D is an ordinary program built from H and a loop: if H exists, D exists."):
        kit.mark(iid)
    kit.finished(iid, "You assembled the diagonal machine.")


# ---------------------------------------------------------------------------------------------------- 7
def _own_description(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_own_description")
    ui.case_header("Case 015 · The Construction", "Put the machine on its own description.")
    st.markdown("Run D on three inputs. For the first two, the answer of H is known. For the third, D is given **its own description** <D>.")
    stt = ui.state(iid)
    ran = stt.setdefault("ran", {})
    rows = [("p1", "<P1>: a machine that halts on every input", H), ("p2", "<P2>: a machine that runs forever on every input", N), ("d", "<D>: the diagonal machine itself", None)]
    for key, label, ans in rows:
        if st.button(f"Run D on {label.split(':')[0]}", key=ui.wkey(iid, key)):
            ran[key] = True
        if ran.get(key):
            if ans is None:
                st.markdown("H's answer about <D,D> must be one of the two. **Assume H says:**")
                pred = st.radio(" ", [H, N], key=ui.wkey(iid, "pred"), horizontal=True, label_visibility="collapsed")
                proof = dg.build_diagonal_proof(pred)
                ui.evidence(f"{label}<br>H(<D,D>) = {pred} → D {'halts' if proof.actual_behavior == H else 'loops forever'}")
            else:
                proof = dg.build_diagonal_proof(ans)
                ui.evidence(f"{label}<br>H(<M,M>) = {ans} → D {'halts' if proof.actual_behavior == H else 'loops forever'}")
    if len(ran) < 3:
        st.caption(f"{len(ran)}/3 inputs run.")
        return
    if kit.choose(iid, "Feeding D its own description is not a trick. What makes it legitimate?",
                  ui.opts(("any", "D is a program, and programs can be given any input - including a description of themselves", ""),
                          ("special", "D is a special machine, and only machines built like D are allowed to receive their own description", "D follows the same rule for every input, including its own description."),
                          ("bug", "It is a bug in the construction: a machine should never be asked about its own behavior", "Nothing in the construction forbids it.")),
                  "any", "The same rule that handled <P1> and <P2> handles <D>: nothing was special-cased.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You ran D on its own description.")


# ---------------------------------------------------------------------------------------------------- 8 / 9
def _branch(config: dict[str, Any], default_iid: str, prediction: str) -> None:
    iid = _iid(config, default_iid)
    ui.case_header("Case 015 · The Branches", f"Prediction branch: H says D(D) {prediction}.")
    st.markdown(f"Suppose H answers that D on its own description **{prediction}**. Work out what D really does.")
    stt = ui.state(iid)
    c1, c2 = st.columns(2)
    rule = c1.selectbox("By D's rule, given that answer, D is built to…", ["—", "halt", "loop forever"], key=ui.wkey(iid, "rule"))
    actual = c2.selectbox("So D(D) actually…", ["—", "halts", "does not halt"], key=ui.wkey(iid, "actual"))
    contra = st.selectbox("Compare H's answer with D(D)'s actual behavior:", ["—", "H's prediction differs from D's actual behavior", "no contradiction"], key=ui.wkey(iid, "contra"))
    if st.button("Check the branch", key=ui.wkey(iid, "check")):
        claimed = {"oracle_prediction": prediction, "construction_rule": {"halt": H, "loop forever": N}.get(rule), "actual_behavior": {"halts": H, "does not halt": N}.get(actual), "contradiction": contra}
        res = dg.check_proof_pieces(prediction, claimed)
        stt["res"] = {k: v for k, v in res.items() if k in ("construction_rule", "actual_behavior", "contradiction")}
    res = stt.get("res")
    if not res:
        return
    if not all(res.values()):
        bad = [name for name, ok in res.items() if not ok]
        nice = {"construction_rule": "D's rule", "actual_behavior": "D(D)'s actual behavior", "contradiction": "the comparison"}
        st.warning("Look again at: " + ", ".join(nice[b] for b in bad) + ".")
        return
    vis.show(vis.oracle_contradiction_map_html([dg.build_diagonal_proof(prediction)]))
    ui.verdict_box(f"On this branch H is wrong about D(D): it said {prediction}, and D really {'halts' if dg.build_diagonal_proof(prediction).actual_behavior == H else 'does not halt'}.")
    case_file.update_arc15_section(_CASE.id, "oracle", **{f"branch_{'halts' if prediction == H else 'does_not_halt'}": "contradiction derived"})
    kit.mark(iid)
    kit.finished(iid, "You derived the contradiction on this branch.")


# ---------------------------------------------------------------------------------------------------- 10
def _compare(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_compare")
    ui.case_header("Case 015 · The Branches", "Compare prediction and construction.")
    vis.show(vis.oracle_contradiction_map_html([dg.build_diagonal_proof(H), dg.build_diagonal_proof(N)]))
    rows = [("a", "Branch: H says D(D) HALTS"), ("b", "Branch: H says D(D) DOES NOT HALT")]
    cats = ui.opts(("right", "H is right about D(D)"), ("wrong", "H is wrong about D(D)"))
    answers = {k: ("wrong" if dg.build_diagonal_proof(p).contradiction else "right") for k, p in (("a", H), ("b", N))}
    if not ui.classify_rows(kit, iid, "On each branch, is H right?", rows, cats, answers, "On both branches the actual behavior is the opposite of the prediction.", name="c1"):
        return
    if kit.choose(iid, "Could H avoid the problem by giving some third answer about D(D)?",
                  ui.opts(("no", "No: H is promised to answer HALTS or DOES NOT HALT, and both are wrong", ""),
                          ("yes", "Yes: it could answer 'unknown' for D(D), and then it would not be wrong about it", "A perfect H must always answer one of the two; that was its promise."),
                          ("maybe", "Only for a smarter H, whose answer about D(D) would depend on information the first one lacked", "The two branches cover every answer H is allowed to give.")),
                  "no", "Every allowed answer is wrong about D(D). So no machine can keep the promise.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You compared both branches side by side.")


# ---------------------------------------------------------------------------------------------------- 11
def _locate_contradiction(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_locate_contradiction")
    ui.case_header("Case 015 · The Branches", "Locate the contradiction.")
    st.markdown("Something in the argument must be false. Test each part for a flaw.")
    stt = ui.state(iid)
    tested = stt.setdefault("tested", {})
    parts = [("answer", "H's answer about <D,D>", "Whatever H answers, the branches above show it is wrong. This part is not at fault: H must answer something."),
             ("build", "D's construction from H", "Given H, D is built from H and a loop: every step is an ordinary computation. If H exists, so does D."),
             ("self", "Giving D its own description", "Any program can be given any input. This step is allowed."),
             ("assume", "The assumption that a perfect H exists", "This is the only thing the argument assumed. Everything else followed from it.")]
    for key, label, text in parts:
        if st.button(f"Test: {label}", key=ui.wkey(iid, key)):
            tested[key] = True
        if tested.get(key):
            ui.evidence(f"{label}: {text}")
    if len(tested) < 4:
        st.caption(f"{len(tested)}/4 parts tested.")
        return
    if kit.choose(iid, "Which part is the one that cannot be true?",
                  ui.opts(("assume", "The assumption that a perfect halting oracle H exists", ""),
                          ("build", "The construction of D from H, which must contain a hidden mistake", "You saw that D is an ordinary program built from H."),
                          ("self", "Running D on its own description, which no machine should be given", "That step is allowed for any program."),
                          ("answer", "H's answer, which must be wrong for some other reason", "H must give an answer; the contradiction is about every answer.")),
                  "assume", "Only the assumption was never justified. A proof by contradiction ends exactly here: the assumption must be false.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You tested each part and located the false assumption.")


# ---------------------------------------------------------------------------------------------------- 12
def _not_a_bug(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_not_a_bug")
    ui.case_header("Case 015 · The Branches", "Why this is not a bug.")
    st.markdown("Maybe the oracles on the bench are just not clever enough. For each one, build the diagonal machine D from it and look at D(D).")
    stt = ui.state(iid)
    built = stt.setdefault("built", {})
    for o in dg.ORACLES:
        oid = dg.oracle_id(o)
        if st.button(f"Build D from: {o.title}", key=ui.wkey(iid, oid)):
            built[oid] = True
        if built.get(oid):
            p = dg.diagonal_for_oracle(o)
            ui.evidence(f"{o.title}: H(<D,D>) = {p.oracle_prediction}; but D(D) actually {'halts' if p.actual_behavior == H else 'does not halt'} - this oracle is wrong about D")
    if len(built) < len(dg.ORACLES):
        st.caption(f"{len(built)}/{len(dg.ORACLES)} diagonal machines built.")
        return
    if kit.choose(iid, "Every oracle is wrong about its own D. Would a smarter oracle escape?",
                  ui.opts(("no", "No: the construction works for ANY oracle, because D is built from that oracle and opposes it", ""),
                          ("yes", "Yes: a bigger step budget or a better loop detector would make the new oracle right about its own D", "A better oracle gets a different D, and D opposes it again."),
                          ("some", "Only oracles that are not total, since a total oracle is the one kind D cannot be built from", "A non-total oracle is not a perfect one; the claim is about total, correct oracles.")),
                  "no", "D is rebuilt from whichever oracle you give it. That is why the failure is not about these five oracles.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You built a diagonal machine from every candidate oracle.")


# ---------------------------------------------------------------------------------------------------- 13
def _state_theorem(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_state_theorem")
    ui.case_header("Case 015 · The Theorem", "State the theorem.")
    st.markdown("Build the statement of the theorem from its parts, then check it.")
    c1, c2 = st.columns(2)
    who = c1.selectbox("No …", ["—", "single algorithm", "human mathematician working on one program", "machine built for one particular program"], key=ui.wkey(iid, "who"))
    scope = c2.selectbox("… decides whether a program halts, for", ["—", "every program and every input", "some programs", "one particular program"], key=ui.wkey(iid, "scope"))
    stt = ui.state(iid)
    if st.button("Check my statement", key=ui.wkey(iid, "check_stmt")):
        if "—" in (who, scope):
            st.warning("Both parts of the statement need a choice.")
        elif (who, scope) == ("single algorithm", "every program and every input"):
            stt["stmt"] = True
        else:
            st.warning("As stated, that is not what the proof shows (or it is not even true): the diagonal machine defeats ONE algorithm that claims to cover EVERY program and input.")
    if not stt.get("stmt"):
        return
    st.success("No single algorithm decides, for every program and every input, whether the program halts: HALT is undecidable.")
    if kit.choose(iid, "Which pair of facts about HALT is correct?",
                  ui.opts(("ok", "recognizable, and not decidable", ""), ("both", "decidable, and so also recognizable", "The theorem says it is not decidable."),
                          ("none", "neither recognizable nor decidable", "Simulating M on w accepts exactly the halting pairs."),
                          ("dec", "decidable but not recognizable", "Every decidable language is recognizable.")),
                  "ok", "Run it and accept if it halts: that recognizes HALT. The theorem is that no machine can also answer NO.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You stated the theorem precisely.")


# ---------------------------------------------------------------------------------------------------- 14
def _theorem_limits(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_theorem_limits")
    ui.case_header("Case 015 · The Theorem", "What the theorem does not say.")
    rows = [("a", "Some particular programs can be proved to halt."), ("b", "One algorithm decides halting for every program in a restricted class, such as programs without loops."),
            ("c", "One algorithm correctly decides halting for all programs and inputs."), ("d", "A halting program can be recognized by running it."),
            ("e", "One algorithm correctly decides whether a program does NOT halt, for all programs and inputs."), ("f", "A cleverer oracle with unlimited memory decides halting for all programs.")]
    cats = ui.opts(("ok", "consistent with the theorem"), ("bad", "contradicts the theorem"))
    answers = {"a": "ok", "b": "ok", "c": "bad", "d": "ok", "e": "bad", "f": "bad"}
    if ui.classify_rows(kit, iid, "Sort the statements.", rows, cats, answers,
                        "The theorem rules out ONE algorithm for ALL programs. Individual programs, restricted classes and recognition are untouched; deciding the complement or adding memory would still decide halting."):
        kit.mark(iid)
    kit.finished(iid, "You marked what the theorem rules out and what it leaves alone.")


# ---------------------------------------------------------------------------------------------------- 15
def _reconstruct_proof(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc154_reconstruct_proof")
    ui.case_header("Case 015 · The Proof", "Reconstruct the proof.")
    st.markdown("Put the seven steps of the proof in order.")
    pieces = [O(step, dg.PROOF_STEP_DESCRIPTIONS[step]) for step in dg.PROOF_STEPS]
    if not ui.order_steps(kit, iid, "Order the proof.", pieces, list(dg.PROOF_STEPS), "That is the proof: assume, construct, self-apply, two branches, contradiction, conclusion.", name="o1"):
        return
    st.markdown("---")
    ui.verdict_box("Theorem: no machine decides HALT. The assumption that a perfect H exists is false.")
    if st.button("File the oracle contradiction", key=ui.wkey(iid, "file")):
        case_file.set_arc15_section(_CASE.id, "oracle", {"oracle": "any candidate", "prediction": "HALTS / DOES NOT HALT", "actual": "the opposite on each branch", "contradiction": True,
                                                         "theorem_stated": True, "branch_halts": "contradiction derived", "branch_does_not_halt": "contradiction derived"})
        case_file.record_arc15_claim(_CASE.id, "15.4 proof", "a halting oracle exists", "COUNTEREXAMPLE FOUND")
        case_file.record_arc15_claim(_CASE.id, "15.4 proof", "HALT is undecidable", "PROVED")
        case_file.set_arc15_diagonal_argument(_CASE.id, "assume a perfect halting oracle H; build D that opposes H on <M,M>; D(D) is the opposite of H's answer on both branches; so H does not exist")
        case_file.set_arc15_proof_strategy(_CASE.id, "proof by contradiction: diagonalization")
        kit.mark(iid)
    kit.finished(iid, "Oracle contradiction filed in the Case File.")


# ---------------------------------------------------------------------------------------------------- sandbox
def _sandbox_explore(config: dict[str, Any]) -> None:
    iid = config.get("instance_id", "sandbox_toc15_oracle")
    st.markdown("#### ♻️ Halting Oracle Lab")
    o = st.selectbox("Candidate oracle", dg.ORACLES, format_func=lambda o: o.title, key=ui.wkey(iid, "oracle"))
    rep = dg.oracle_report(o)
    ui.evidence(f"{o.title}: right on {sum(r['correct'] for r in rep)}/{len(rep)} probes")
    pred = st.radio("Assume the oracle's answer about D(D) is", [H, N], key=ui.wkey(iid, "pred"), horizontal=True)
    vis.show(vis.oracle_contradiction_map_html([dg.build_diagonal_proof(pred)]))
    p = dg.diagonal_for_oracle(o)
    st.caption(f"Built from this oracle, D(D) opposes the oracle's own answer ({p.oracle_prediction}).")
