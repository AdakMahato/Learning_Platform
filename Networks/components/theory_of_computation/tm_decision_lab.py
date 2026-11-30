"""Arc 15, Mission 15.1 ("When Does a Machine Decide?") - dispatched by config["mode"].

Ten guided stages (the last one files the decision procedure). Every stage runs REAL machines (`toc_arc15_machines`, executed by the frozen Arc 14
engine) or builds one (the rule-table workshop), and separates three kinds of statement: a VERDICT (the machine halted), a
BOUNDED OBSERVATION (it had not halted when the step limit was reached), and an ARGUMENT (a statement about every input).
"""

from __future__ import annotations

from typing import Any

import streamlit as st

from components import interaction_tracking
from components.theory_of_computation import case_file
from components.theory_of_computation import toc_arc15_machines as am
from components.theory_of_computation import toc_arc15_ui as ui
from components.theory_of_computation import toc_arc15_visuals as vis
from components.theory_of_computation import toc_decidability_model as dm
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "tm_decision_lab"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SHARED = "toc151_shared"
kit = ui.Kit(_NAMESPACE)
O = ui.Option


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "trust_to_finish")
    dispatch = {
        "trust_to_finish": _trust_to_finish, "question_is_language": _question_is_language, "three_endings": _three_endings,
        "what_makes_decider": _what_makes_decider, "wait_longer": _wait_longer, "build_decider": _build_decider,
        "evidence_board": _evidence_board, "total_every_input": _total_every_input, "procedure_or_simulation": _procedure_or_simulation,
        "forge_decider": _forge_decider,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_decision_lab mode: '{mode}'")
        return
    ui.inject_css()
    case_file.ensure_case(_CASE, arc_label="Arc 15")
    renderer(config)


def _iid(config: dict[str, Any], default: str) -> str:
    return config.get("instance_id", default)


def _verdict_text(machine, w: str, bound: int = 60) -> str:
    o = dm.observe(machine, w, bound)
    return {am.STATUS_ACCEPT: f"ACCEPT after {o.steps} steps (a verdict)", am.STATUS_REJECT: f"REJECT after {o.steps} steps (a verdict)"}.get(o.ending, f"STEP LIMIT REACHED after {o.steps} steps (bounded observation: not a verdict)")


# ---------------------------------------------------------------------------------------------------- 1
def _trust_to_finish(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_trust_to_finish")
    ui.case_header("Case 015 · Intake", "You can run a machine. Can you trust it to finish?")
    st.markdown("In Arc 14 the Universal Machine ran any machine on any input. Running is not the same as knowing: a run you start may or may not ever finish. "
                "A scanner machine reads a binary string. You can run it on any input you like and watch what it does. "
                "Try at least three different inputs - include the empty input and a string with no 1 in it.")
    machine = am.machine("find_one_recognizer")
    st.code("scan right; on a 1 → accept; on 0 → keep scanning; on a blank → keep scanning", language="text")
    n = kit.tally(iid, "Input to run", lambda w: _verdict_text(machine, w, 40), need=3, suggestions=("1", "", "000"))
    if n < 3:
        st.caption(f"{n}/3 distinct inputs run.")
        return
    st.markdown("Look at the step table of one run:")
    vis.show(vis.decision_behavior_trace_html(machine, "000", 40))
    if kit.choose(iid, "The run on 000 had not stopped when the step limit was reached. What can you conclude?",
                  ui.opts(("not_proved", "Nothing yet about step 41 and beyond: it may halt later or run forever", "That reads a statement about the future off a finite run."),
                          ("never", "It never halts, because 40 steps is long enough to be confident that it is stuck", "A step limit stopping the run is a fact about the limit, not about the machine."),
                          ("halts_soon", "It must be about to halt, because machines that run this long usually finish soon", "Nothing in the run says it is close to halting."),
                          ("reject", "It rejects 000, because a run that fails to accept within the limit has been refused", "A rejection is a halt: the run never reached one.")),
                  "not_proved", "Right. A finite observation is a bounded observation: it cannot, by itself, say what happens on a longer run.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You ran the machine and separated what you saw from what you can prove.")


def state_runs(iid: str) -> dict:
    return ui.state(iid).get("t_runs", {})


# ---------------------------------------------------------------------------------------------------- 2
def _question_is_language(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_question_is_language")
    ui.case_header("Case 015 · Intake", "A yes/no question about strings is a language.")
    st.markdown("**Question:** *Does the string contain a 1?*  The set of strings whose answer is **yes** is a language L.")
    probes = ["", "0", "1", "0100", "000", "0110"]
    st.markdown("Which of these strings are in L?")
    answers = {p for p in probes if am.is_contains_one(p)}
    labels = [O(f"s{i}", "ε (the empty string)" if p == "" else p) for i, p in enumerate(probes)]
    ans_ids = {f"s{i}" for i, p in enumerate(probes) if p in answers}
    if not kit.choose_many(iid, "Select every string whose answer is yes.", labels, ans_ids, "Those are exactly the strings with a 1. The empty string has none, so it is not in L.", name="m1"):
        return
    if kit.choose(iid, "Which sentence says what it means to DECIDE this question?",
                  ui.opts(("always", "A machine that, on every input, halts and says yes exactly when the string is in L", ""),
                          ("some", "A machine that halts and says yes on every string in L, and may run on forever on the others", "That is recognizing: it says nothing about the other inputs."),
                          ("most", "A machine that gave the right yes-or-no answer on every string I tested, however many that was", "Trying is evidence; the definition speaks about every input."),
                          ("fast", "A machine that answers within a fixed number of steps on the strings of any given length", "Speed is not what the definition requires.")),
                  "always", "Every input, a halt, and a correct yes/no. Those three parts are the definition.", name="q2"):
        kit.mark(iid)
    kit.finished(iid, "You turned a question into a language and stated what deciding it requires.")


# ---------------------------------------------------------------------------------------------------- 3
_ENDINGS = (("contains_one_decider", "0010"), ("contains_one_decider", "000"), ("find_one_recognizer", "000"))


def _three_endings(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_three_endings")
    ui.case_header("Case 015 · Behavior", "Every run ends in one of three ways.")
    st.markdown("Predict, lock your prediction, and only then watch the real run. Machine **A** scans for a 1 and answers at the end; "
                "machine **B** scans for a 1 and never stops looking.")
    opt = ui.opts(("acc", "ACCEPT (it halts in the accept state)"), ("rej", "REJECT (it halts without accepting)"), ("run", "It is still running when the step limit is reached"))
    got = 0
    for i, (key, w) in enumerate(_ENDINGS):
        machine = am.machine(key)
        name = f"p{i}"
        fact = am.MACHINE_FACTS[key]
        truth = "acc" if fact.language(w) else ("run" if fact.loops_on and fact.loops_on(w) else "rej")
        label = {"contains_one_decider": "A", "find_one_recognizer": "B"}[key]
        st.markdown(f"---\n**Run {i + 1}: machine {label} on {w}**")

        def reveal(correct: bool, machine=machine, w=w) -> None:
            vis.show(vis.decision_behavior_trace_html(machine, w, 40))
            st.success("Your prediction matched the run.") if correct else st.info("The run differs from your prediction - compare the ending with the rules of the machine.")

        res = kit.predict(iid, f"What does machine {label} do on {w}?", opt, truth, name=name, reveal=reveal)
        if res is None:
            return
        got += 1
    if kit.choose(iid, "Machine B on 000 only ever reached the step limit. Which statement is an ARGUMENT, not an observation?",
                  ui.opts(("arg", "On 000 the machine moves right forever: after the last 0 every cell is blank and the rule for a blank is 'move right'", ""),
                          ("obs", "The table shows 40 steps in a row, each one moving the head a cell to the right, and no halt", "That is the observation."),
                          ("both", "Reaching the step limit is itself the proof: a machine still running at the limit would never have stopped", "A limit cannot prove anything about the future.")),
                  "arg", "A reason that covers every step is an argument. Here it is the rule for the blank cell.", name="q3"):
        kit.mark(iid)
    kit.finished(iid, "You predicted three endings and met the difference between accept, reject, and still running.")


# ---------------------------------------------------------------------------------------------------- 4
def _what_makes_decider(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_what_makes_decider")
    ui.case_header("Case 015 · Behavior", "Two machines, one language. Which is a decider?")
    st.markdown("Both machines accept exactly the strings that contain a 1. Each was run on every string up to length 4.")
    inputs = am.all_strings(4)
    keys = list(ui.shown_order(iid, ["contains_one_decider", "find_one_recognizer"]))
    labels = {keys[0]: "P", keys[1]: "Q"}
    st.markdown("First run both machines on inputs of your own, side by side. Try at least two, one of them a string with no 1.")
    machines = {labels[k]: am.machine(k) for k in keys}
    n = kit.tally(iid, "Input to run on P and on Q", lambda w: "P: " + _verdict_text(machines["P"], w, 50) + "  |  Q: " + _verdict_text(machines["Q"], w, 50), need=2, suggestions=("1", "000"))
    runs = ui.state(iid).get("t_runs", {})
    if n < 2 or not any("1" not in w for w in runs):
        st.caption(f"{n}/2 inputs run; include a string with no 1.")
        return
    rows = [dm.candidate_row(k, am.is_contains_one, inputs, bound=80) for k in keys]
    vis.show(vis.recognizer_decider_board_html(rows, titles={k: f"Machine {labels[k]}" for k in keys}))
    decider_label = labels["contains_one_decider"]
    other_label = labels["find_one_recognizer"]
    if kit.choose(iid, "Which machine is a decider for 'contains a 1'?",
                  ui.opts((decider_label, f"Machine {decider_label}", ""),
                          (other_label, f"Machine {other_label}", "Both machines accept every member; look at what each did on the nonmembers."),
                          ("both", "Both: each accepts every member", "A decider also has to halt on the strings that are NOT in the language.")),
                  decider_label, "A decider halts on every input. A nonzero 'no halt observed' means the machine gave no answer on some input.", name="q4"):
        kit.mark(iid)
    kit.finished(iid, "You read a decider off its behavior on nonmembers, not only on members.")


# ---------------------------------------------------------------------------------------------------- 5
def _wait_longer(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_wait_longer")
    ui.case_header("Case 015 · Strategy", "“Just wait longer.”")
    st.markdown("A colleague proposes a way to turn the scanner that never says no (machine B) into a decider: *run it for N steps. "
                "If it has accepted, answer YES. Otherwise answer NO.* Pick N and look for a string where this strategy gives the wrong answer.")
    stt = ui.state(iid)
    tried = stt.setdefault("tried", {})
    n = st.number_input("N (steps)", min_value=1, max_value=60, value=5, step=1, key=ui.wkey(iid, "N"))
    if st.button("Search for a counterexample", key=ui.wkey(iid, "search")):
        machine = am.machine("find_one_recognizer")
        w = dm.find_strategy_counterexample(machine, am.is_contains_one, int(n), 70)
        tried[int(n)] = w
    for k in sorted(tried):
        w = tried[k]
        ui.evidence(f"N = {k}: the strategy answers NO on <code>{w}</code> ({len(w)} symbols), but <code>{w}</code> contains a 1 - it IS in the language")
    if len(tried) < 2:
        st.caption(f"Try {2 - len(tried)} more value(s) of N.")
        return
    if kit.choose(iid, "What do the counterexamples show about repairing the strategy by choosing a bigger N?",
                  ui.opts(("never", "Whatever N is chosen, a longer string needs more than N steps: no fixed N makes the strategy a decider", ""),
                          ("big", "A large enough N works: pick N bigger than the longest input you expect to meet and every answer is right", "Each N you tried had a counterexample just longer than N."),
                          ("rare", "The counterexamples are rare, so the strategy is right on almost every input and is good enough in practice", "A decider has to be right on every input, not almost every.")),
                  "never", "The machine needs about as many steps as the string is long. Any fixed budget is beaten by a longer input.", name="q5"):
        kit.mark(iid)
    kit.finished(iid, "You tested a fixed time budget and saw that it cannot turn a recognizer into a decider.")


# ---------------------------------------------------------------------------------------------------- 6
def _build_decider(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_build_decider")
    ui.case_header("Case 015 · Workshop", "Build the decision machine.")
    st.markdown("Build a machine that decides **w contains a 1**. It must halt on every input, and say yes exactly when the string has a 1.")
    if ui.rule_table_builder(kit, iid, "contains_1", name="rt"):
        ui.state(_SHARED)["built_contains_1"] = True
        case_file.update_arc15_section(_CASE.id, "decision_contract", language="w contains a 1", machine="built in the workshop", verified_decider=True, tested=511)
        case_file.record_arc15_claim(_CASE.id, "15.1 build", "the workshop machine decides 'w contains a 1'", "TESTED")
        kit.mark(iid)
    kit.finished(iid, "You built a machine and it passed as a decider.")


# ---------------------------------------------------------------------------------------------------- 7
def _evidence_board(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_evidence_board")
    ui.case_header("Case 015 · Evidence", "What kind of evidence is each statement?")
    st.markdown("A report about a machine M for the language 'contains a 1' makes five statements. Say what kind of evidence each one is.")
    rows = [("a", "M halts on every input, because every reachable rule either stops or moves right and the blank-cell rule stops"),
            ("b", "M gave the right answer on all 511 strings up to length 8"),
            ("c", "M was run on 000 for 40 steps and had not halted"),
            ("d", "M accepted every member string that was tried"),
            ("e", "M reached the reject state on 000")]
    cats = ui.opts(("arg", "an argument about every input"), ("sample", "evidence from the strings tried"), ("bounded", "a bounded observation of one run"), ("verdict", "a verdict for one input"))
    answers = {"a": "arg", "b": "sample", "c": "bounded", "d": "sample", "e": "verdict"}
    if ui.classify_rows(kit, iid, "Classify each statement.", rows, cats, answers, "An argument covers every input; tested strings are evidence; a stopped run is a bounded observation; a halt is a verdict."):
        kit.mark(iid)
    kit.finished(iid, "You sorted arguments, evidence, bounded observations and verdicts.")


# ---------------------------------------------------------------------------------------------------- 8
def _total_every_input(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_total_every_input")
    ui.case_header("Case 015 · Totality", "A decider must halt on EVERY input.")
    st.markdown("This machine accepts exactly the strings that contain a 1, and it gives the right answer on almost every string. "
                "Find an input where it does not halt.")
    machine = am.machine("empty_loops_contains_one")
    stt = ui.state(iid)
    n = kit.tally(iid, "Input to run", lambda w: _verdict_text(machine, w, 60), need=1, suggestions=("0", "01", "11"))
    runs = stt.get("t_runs", {})
    stuck = [w for w, v in runs.items() if v.startswith("STEP LIMIT")]
    if not stuck:
        st.caption("Keep looking: every input you tried so far got an answer.")
        return
    ui.verdict_box(f"Found it: the machine had not halted on {'the empty input' if stuck[0] == '' else stuck[0]} when the step limit was reached.", bounded=True)
    if kit.choose(iid, "Does this machine DECIDE 'contains a 1'?",
                  ui.opts(("no", "No: it is right wherever it halts, but it does not halt on every input", ""),
                          ("yes", "Yes: it gives a correct answer on every input where it stops, and that is all a decider has to do", "A decider must halt everywhere, including on the input you found."),
                          ("depends", "Only if the step limit is raised high enough for the empty input to finish its scan of the tape", "Waiting does not help: the rule for a blank on the first cell moves right forever.")),
                  "no", "Totality is part of deciding. This machine recognizes the language, and it is not a decider.", name="q8"):
        kit.mark(iid)
    kit.finished(iid, "You found the input that makes a machine non-total.")


# ---------------------------------------------------------------------------------------------------- 9
def _procedure_or_simulation(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_procedure_or_simulation")
    ui.case_header("Case 015 · Terms", "Decision procedure, or just a simulation?")
    rows = [("a", "Scan a string once and answer yes if its length is even"),
            ("b", "Run M on w and answer yes if M halts (no answer is ever given otherwise)"),
            ("c", "Run M on w for 1000 steps; answer no if it has not stopped"),
            ("d", "Check whether a DFA reaches an accept state by running it on w"),
            ("e", "Try every string in order until one is accepted by M; answer yes when found")]
    cats = ui.opts(("decides", "a decision procedure (always halts, always right)"), ("semi", "may run forever when the answer is no"), ("wrong", "always halts but can give the wrong answer"))
    answers = {"a": "decides", "b": "semi", "c": "wrong", "d": "decides", "e": "semi"}
    if ui.classify_rows(kit, iid, "Classify each procedure for the question it is meant to answer.", rows, cats, answers,
                        "Deciding needs both: halting on every input and being right. 'b' and 'e' may never answer; 'c' always answers and is sometimes wrong."):
        kit.mark(iid)
    kit.finished(iid, "You told decision procedures from simulations.")


# ---------------------------------------------------------------------------------------------------- 10
_FORGE_LANGS = {"even_length": "w has even length", "ends_with_1": "w ends with a 1"}


def _forge_decider(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc151_forge_decider")
    ui.case_header("Case 015 · Workshop", "Forge your own decider.")
    key = st.radio("Choose a language to decide", list(_FORGE_LANGS), format_func=lambda k: _FORGE_LANGS[k], key=ui.wkey(iid, "lang"), horizontal=True)
    if ui.rule_table_builder(kit, iid, key, name=f"rt_{key}"):
        shared = ui.state(_SHARED)
        shared["forged"] = key
        shared["forged_label"] = _FORGE_LANGS[key]
        case_file.update_arc15_section(_CASE.id, "decision_contract", language=_FORGE_LANGS[key], machine="forged by the learner", verified_decider=True, tested=511, note="halts on every input by a static argument")
        case_file.record_arc15_claim(_CASE.id, "15.1 forge", f"the forged machine decides '{_FORGE_LANGS[key]}'", "TESTED")
        case_file.record_arc15_claim(_CASE.id, "15.1 forge", "the forged machine halts on every input", "PROVED")
        st.markdown(f"Ready to file: a verified decider for **{_FORGE_LANGS[key]}**: halts on every input (an argument), correct on all 511 strings up to length 8 (evidence).")
        if st.button("File the decision procedure", key=ui.wkey(iid, "file")):
            case_file.update_arc15_section(_CASE.id, "decision_contract", filed=True)
            case_file.set_arc15_decision_status(_CASE.id, f"decider forged for '{_FORGE_LANGS[key]}': halts on every input (argument); tested on 511 strings (evidence)")
            kit.mark(iid)
    kit.finished(iid, "Decision procedure filed in the Case File.")
