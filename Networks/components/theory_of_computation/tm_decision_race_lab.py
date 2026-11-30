"""Arc 15, Mission 15.3 ("The Decision Race") - dispatched by config["mode"]. Also serves the `toc_decision_race_lab` Sandbox tool
through mode "sandbox_explore" (open experiment; it never completes Learn).

The learner BUILDS the scheduler, predicts races, compares schedules, breaks the race in two different ways and repairs it. The race is
`toc_dovetailing.race`: two independent configurations, one step of whoever the schedule names, nothing shared.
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
from components.theory_of_computation import toc_dovetailing as dv
from components.theory_of_computation import toc_pumping_model as tpm

_NAMESPACE = "tm_decision_race_lab"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
_SHARED = "toc153_shared"
kit = ui.Kit(_NAMESPACE)
O = ui.Option

CANDIDATES = {
    "find_one_recognizer": "Machine F: scans for a 1; accepts on a 1; otherwise runs on",
    "no_one_recognizer": "Machine N: accepts at the end if it saw no 1; stays forever on a 1",
    "contains_one_decider": "Machine D: accepts on a 1; halts and rejects at the end",
    "empty_loops_contains_one": "Machine E: accepts on a 1; halts and rejects after a 0; runs on from an empty input",
}
TEST_INPUTS = ("", "0", "1", "000", "0100", "0000", "11", "1010")


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "one_machine_stuck")
    dispatch = {
        "one_machine_stuck": _one_machine_stuck, "two_machines": _two_machines, "build_scheduler": _build_scheduler, "round_one": _round_one, "round_two": _round_two,
        "who_first": _who_first, "acceptance_evidence": _acceptance_evidence, "one_answer_enough": _one_answer_enough, "race_terminates": _race_terminates,
        "sequential_vs_dovetailed": _sequential_vs_dovetailed, "generalize_theorem": _generalize_theorem, "break_race": _break_race, "repair_scheduler": _repair_scheduler,
        "sandbox_explore": _sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_decision_race_lab mode: '{mode}'")
        return
    ui.inject_css()
    case_file.ensure_case(_CASE, arc_label="Arc 15")
    renderer(config)


def _iid(config: dict[str, Any], default: str) -> str:
    return config.get("instance_id", default)


def _shared() -> dict:
    return ui.state(_SHARED)


def _pattern() -> str:
    return _shared().get("pattern", "AB")


def _machines():
    return am.machine("find_one_recognizer"), am.machine("no_one_recognizer")


def _verdict(machine, w: str, bound: int = 60) -> str:
    o = dm.observe(machine, w, bound)
    return {am.STATUS_ACCEPT: "ACCEPT", am.STATUS_REJECT: "REJECT"}.get(o.ending, f"no answer by step {o.steps} (bounded observation)")


def _complementary(ka: str, kb: str, max_len: int = 6) -> tuple[bool, str | None]:
    """Do machines ka and kb accept complementary languages? Returns (yes, a witness string where they agree)."""
    fa, fb = am.MACHINE_FACTS[ka].language, am.MACHINE_FACTS[kb].language
    for w in am.all_strings(max_len):
        if bool(fa(w)) == bool(fb(w)):
            return False, w
    return True, None


def _label(w: str) -> str:
    return "the empty input" if w == "" else w


# ---------------------------------------------------------------------------------------------------- 1
def _one_machine_stuck(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_one_machine_stuck")
    ui.case_header("Case 015 · Race", "One machine can get stuck.")
    a, _ = _machines()
    st.markdown("Machine F accepts strings with a 1. You must DECIDE whether a string contains a 1 using only F. Find an input where F gives you no answer.")
    kit.tally(iid, "Input to run on F", lambda w: _verdict(a, w, 40), need=1, suggestions=("0100", "000"))
    runs = ui.state(iid).get("t_runs", {})
    stuck = [w for w, v in runs.items() if v.startswith("no answer")]
    if not stuck:
        st.caption("Keep going: find an input where F has not answered by the step limit.")
        return
    ui.verdict_box(f"F had not answered on {_label(stuck[0])} by the step limit (a bounded observation).", bounded=True)
    if kit.choose(iid, f"F gave no answer on {_label(stuck[0])}. What would settle the question for this input?",
                  ui.opts(("other", "A second machine that accepts exactly the strings F cannot answer about, running alongside F", ""),
                          ("wait", "Waiting longer on F, because F will give an answer for this input if it is given enough steps", "F has no rule that ever answers for a string with no 1."),
                          ("guess", "Answering NO because F is silent: if F has not accepted by the step limit the string is not in L", "Silence is not an answer: F is also silent when it would eventually accept a very long string.")),
                  "other", "That is the idea of the race: put a recognizer for the complement next to it.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You found an input where one machine alone cannot answer.")


# ---------------------------------------------------------------------------------------------------- 2
def _two_machines(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_two_machines")
    ui.case_header("Case 015 · Race", "Two machines, one question.")
    st.markdown("Pick machine A and machine B so that **A accepts L** and **B accepts the complement of L** - then every string is accepted by exactly one of them.")
    keys = list(CANDIDATES)
    ka = st.selectbox("Machine A", keys, format_func=lambda k: CANDIDATES[k], key=ui.wkey(iid, "A"))
    kb = st.selectbox("Machine B", keys, format_func=lambda k: CANDIDATES[k], index=1, key=ui.wkey(iid, "B"))
    stt = ui.state(iid)
    if st.button("Test this pairing", key=ui.wkey(iid, "test")):
        ok, witness = _complementary(ka, kb)
        stt["last"] = (ka, kb, ok, witness)
        if ok:
            _shared()["pair"] = (ka, kb)
    last = stt.get("last")
    if not last:
        return
    ka2, kb2, ok, witness = last
    if not ok:
        fa = am.MACHINE_FACTS[ka2].language(witness)
        ui.verdict_box(f"Not complementary: on {_label(witness)} the two machines {'both accept' if fa else 'both fail to accept'} - so the race would "
                       f"{'have two winners' if fa else 'have no winner'}.", bounded=True)
        return
    ui.verdict_box("Complementary on every string up to length 6: each string is accepted by exactly one machine.")
    if kit.choose(iid, "Is testing strings up to length 6 enough to be sure the pairing is complementary for EVERY string?",
                  ui.opts(("no", "No: it is evidence; the pairing is justified by what each machine's rules accept", ""),
                          ("yes", "Yes: 127 strings is plenty, since a longer counterexample would have shown up among the shorter ones", "A finite sample cannot rule out a longer counterexample."),
                          ("more", "Only if the same test is repeated on strings up to length 12 instead of length 6", "Any finite length leaves longer strings untested.")),
                  "no", "The rules justify it: one machine accepts a string iff it contains a 1, the other iff it does not.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You chose two machines with complementary languages.")


# ---------------------------------------------------------------------------------------------------- 3
def _build_scheduler(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_build_scheduler")
    ui.case_header("Case 015 · Race", "Build the alternating scheduler.")
    a, b = _machines()
    st.markdown("A schedule is a pattern that repeats forever: each slot says which machine takes the next step. Build one (up to 4 slots) and test it on eight inputs.")
    cols = st.columns(4)
    slots = []
    for i in range(4):
        v = cols[i].selectbox(f"Slot {i + 1}", ["—", "A", "B"], index=(1 if i == 0 else 2 if i == 1 else 0), key=ui.wkey(iid, f"slot{i}"))
        if v != "—":
            slots.append(v)
    pattern = "".join(slots)
    stt = ui.state(iid)
    if st.button("Test the schedule", key=ui.wkey(iid, "test")):
        if not pattern:
            st.error("Choose at least one slot.")
        else:
            stt["pattern"] = pattern
    pat = stt.get("pattern")
    if not pat:
        return
    rows, solved = [], True
    for w in TEST_INPUTS:
        member, r = dv.decide_by_race(a, b, w, pat, 300)
        truth = am.is_contains_one(w)
        ok = member is not None and member == truth
        solved &= ok
        rows.append(f"{_label(w):>16}: " + (("in L" if member else "not in L") + f" after {r.ticks} steps" if member is not None else "NO ANSWER within 300 steps"))
    ui.evidence("schedule " + pat + " (" + ("fair" if dv.schedule_is_fair(pat) else "UNFAIR: one machine is never stepped") + ")<br>" + "<br>".join(rows))
    if solved and dv.schedule_is_fair(pat):
        _shared()["pattern"] = pat
        ui.verdict_box("This schedule decided every test input correctly.")
        if kit.choose(iid, "Which property of your schedule made it work?",
                      ui.opts(("fair", "Both machines are guaranteed to keep getting steps, however long the race lasts", ""),
                              ("ab", "It alternates exactly one step each, and every working schedule has to do exactly that", "Other patterns also work; what they share is something weaker and exact."),
                              ("first", "Machine A goes first, so the machine that recognizes the language gets to accept earlier", "The order of the first step does not decide whether the race ends.")),
                      "fair", "Fairness is the property: nobody is starved. Exact alternation is one fair schedule.", name="q1"):
            kit.mark(iid)
    else:
        st.caption("Not yet: some input got no answer, or one machine is never stepped.")
    kit.finished(iid, "You built a fair scheduler.")


# ---------------------------------------------------------------------------------------------------- 4 / 5
def _round(config: dict[str, Any], default_iid: str, w: str, label: str) -> None:
    iid = _iid(config, default_iid)
    ui.case_header("Case 015 · Race", label)
    a, b = _machines()
    pat = _pattern()
    st.markdown(f"Machine A recognizes the strings with a 1; machine B the strings without. Schedule: <code>{pat}</code> (repeating). Input: <code>{_label(w)}</code>.", unsafe_allow_html=True)
    member, r = dv.decide_by_race(a, b, w, pat, 300)
    truth_winner = "A" if am.is_contains_one(w) else "B"
    stt = ui.state(iid)

    def reveal(correct: bool) -> None:
        vis.show(vis.dovetailing_timeline_html(r))

    res = kit.predict(iid, "Which machine accepts first?", ui.opts(("A", "Machine A"), ("B", "Machine B")), truth_winner, name="p1", reveal=reveal)
    if res is None:
        return
    if not kit.numeric(iid, "How many machine steps were taken in total when the race ended?", r.ticks, "That count is the number of ticks on the timeline.", name="n1", hi=500):
        return
    if kit.numeric(iid, "How many of those steps were machine A's?", r.steps_a, "Counted from the A lane of the timeline.", name="n2", hi=500):
        kit.mark(iid)
    kit.finished(iid, "You predicted and checked a real race.")


def _round_one(config: dict[str, Any]) -> None:
    _round(config, "toc153_round_one", "0100", "Race round one.")


def _round_two(config: dict[str, Any]) -> None:
    _round(config, "toc153_round_two", "0000", "Race round two.")


# ---------------------------------------------------------------------------------------------------- 6
def _who_first(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_who_first")
    ui.case_header("Case 015 · Race", "Who gets to speak first?")
    a, b = _machines()
    st.markdown("Compare the schedule <code>AB</code> (A first) with <code>BA</code> (B first). Pick inputs and run both.", unsafe_allow_html=True)
    stt = ui.state(iid)
    done = stt.setdefault("done", {})
    w = st.selectbox("Input", list(TEST_INPUTS), format_func=_label, key=ui.wkey(iid, "w"))
    if st.button("Run both schedules", key=ui.wkey(iid, "go")):
        m1, r1 = dv.decide_by_race(a, b, w, "AB", 300)
        m2, r2 = dv.decide_by_race(a, b, w, "BA", 300)
        done[w] = (m1, r1.ticks, m2, r2.ticks)
    for k, (m1, t1, m2, t2) in done.items():
        ui.evidence(f"{_label(k)}: AB → {'in L' if m1 else 'not in L'} after {t1} steps; BA → {'in L' if m2 else 'not in L'} after {t2} steps")
    if len(done) < 3:
        st.caption(f"{len(done)}/3 inputs compared.")
        return
    if not any(t1 != t2 for (_, t1, _, t2) in done.values()):
        st.caption("Find an input where the two schedules need a different number of steps.")
        return
    if kit.choose(iid, "What does changing who speaks first change?",
                  ui.opts(("steps", "How many steps are needed; never the verdict", ""),
                          ("verdict", "The verdict itself: the machine that goes first wins", "In every row the two schedules agree on the verdict."),
                          ("nothing", "Nothing: both schedules need the same number of steps", "In at least one row the step counts differ.")),
                  "steps", "The verdict comes from the languages; the schedule only affects how soon it is found.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You compared two schedules and saw that the verdict does not depend on who goes first.")


# ---------------------------------------------------------------------------------------------------- 7
def _acceptance_evidence(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_acceptance_evidence")
    ui.case_header("Case 015 · Race", "Acceptance is evidence.")
    st.markdown("An acceptance is a halt: it is a fact about the whole run. Silence is not. Classify what each observation lets you conclude about the string w.")
    rows = [("a", "Machine A has accepted w."), ("b", "Machine B has accepted w."), ("c", "Neither machine has accepted w after 100 steps each."),
            ("d", "Machine A has not accepted w after 100 steps."), ("e", "Machine B has not accepted w after 100 steps.")]
    cats = ui.opts(("in_l", "w is in L (certain)"), ("not_l", "w is not in L (certain)"), ("open", "nothing is settled yet"))
    answers = {"a": "in_l", "b": "not_l", "c": "open", "d": "open", "e": "open"}
    if ui.classify_rows(kit, iid, "What follows from each observation? (A recognizes L, B recognizes the complement.)", rows, cats, answers,
                        "Only an acceptance settles anything: it is a halt, which a finite run can show. Silence from one or both machines leaves the question open."):
        kit.mark(iid)
    kit.finished(iid, "You separated what an acceptance shows from what silence shows.")


# ---------------------------------------------------------------------------------------------------- 8
def _one_answer_enough(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_one_answer_enough")
    ui.case_header("Case 015 · Race", "Why one answer is enough.")
    st.markdown("Put the argument that the race DECIDES L in order. (A recognizes L, B recognizes the complement of L.)")
    pieces = ui.opts(
        ("given", "Given: a recognizer A for L and a recognizer B for the complement of L."),
        ("run", "On input w, run A and B alternately, one step each."),
        ("one", "Every w is in L or in its complement, so A or B accepts w."),
        ("fin", "The machine that accepts does so after finitely many of its own steps."),
        ("halts", "So the alternating run reaches that acceptance and halts."),
        ("out", "Answer yes if A was the one that accepted, no if B was."))
    order = ["given", "run", "one", "fin", "halts", "out"]
    if ui.order_steps(kit, iid, "Order the argument.", pieces, order, "Each step uses the one before: the race halts because one machine must accept, and the answer is read from which one did."):
        kit.mark(iid)
    kit.finished(iid, "You ordered the argument that the race decides L.")


# ---------------------------------------------------------------------------------------------------- 9
def _race_terminates(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_race_terminates")
    ui.case_header("Case 015 · Race", "Why the race terminates.")
    a, b = _machines()
    st.markdown("For each input the race ends. Slide the maximum input length and see how many steps the slowest race took.")
    stt = ui.state(iid)
    seen = stt.setdefault("seen", {})
    n = st.slider("Longest input length", 1, 9, 3, key=ui.wkey(iid, "N"))
    if st.button("Find the slowest race", key=ui.wkey(iid, "go")):
        worst, worst_w = 0, ""
        for w in am.all_strings(n):
            _, r = dv.decide_by_race(a, b, w, "AB", 400)
            if r.ticks > worst:
                worst, worst_w = r.ticks, w
        seen[n] = (worst, worst_w)
    for k in sorted(seen):
        ui.evidence(f"inputs up to length {k}: the slowest race took {seen[k][0]} steps, on {_label(seen[k][1])}")
    if len(seen) < 3:
        st.caption(f"{len(seen)}/3 lengths tried.")
        return
    if kit.choose(iid, "Is there one number T such that EVERY input's race finishes within T steps?",
                  ui.opts(("no", "No: each race is finite, but longer inputs can need more steps, so no single T covers all inputs", ""),
                          ("yes", "Yes: the slowest races above took only a handful of steps, so a small T will cover every input", "They grow with the input length."),
                          ("unknown", "The table cannot tell either way, because only finitely many inputs have been tried so far", "The rules show why: the machine scans one cell per step.")),
                  "no", "Termination means every input finishes; it does not mean a single bound holds for all inputs. Deciding needs the first, not the second.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You separated 'every race ends' from 'one bound for all races'.")


# ---------------------------------------------------------------------------------------------------- 10
def _sequential_vs_dovetailed(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_sequential_vs_dovetailed")
    ui.case_header("Case 015 · Race", "Sequential or dovetailed?")
    a, b = _machines()
    st.markdown("Sequential: run A to the end, then B. Dovetailed: alternate. Run both plans on inputs of your choice.")
    stt = ui.state(iid)
    done = stt.setdefault("done", {})
    w = st.selectbox("Input", list(TEST_INPUTS), format_func=_label, key=ui.wkey(iid, "w"))
    if st.button("Run both plans", key=ui.wkey(iid, "go")):
        s = dv.sequential(a, b, w, 300)
        m, d = dv.decide_by_race(a, b, w, "AB", 300)
        done[w] = (s.outcome, m is not None)
    for k, (so, dok) in done.items():
        ui.evidence(f"{_label(k)}: sequential → {'answer found' if so != dv.OUTCOME_NO_ANSWER else 'NO ANSWER within 300 steps'}; dovetailed → {'answer found' if dok else 'no answer'}")
    if len(done) < 3 or not any(so == dv.OUTCOME_NO_ANSWER for so, _ in done.values()):
        st.caption("Run at least three inputs, including one where the sequential plan gives no answer.")
        return
    if kit.choose(iid, "Why does the sequential plan fail where the dovetailed plan succeeds?",
                  ui.opts(("stuck", "Machine A can run forever on an input outside L, so B never gets a turn", ""),
                          ("slow", "Dovetailing is faster: it finishes the same race in about half as many steps as running A first", "On those inputs the sequential plan never answers at all."),
                          ("bug", "The sequential plan is badly written: it forgets to start machine B once machine A has used its steps", "It does exactly what it says: A to the end, then B.")),
                  "stuck", "Dovetailing guarantees every machine keeps moving. Sequential execution lets one stuck machine block the other forever.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You compared the two plans on real runs.")


# ---------------------------------------------------------------------------------------------------- 11
def _generalize_theorem(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_generalize_theorem")
    ui.case_header("Case 015 · Theorem", "Generalize the theorem.")
    if not kit.choose(iid, "Complete the statement: a language L is decidable if and only if…",
                      ui.opts(("both", "L and the complement of L are both recognizable", ""),
                              ("l", "L is recognizable by a machine that halts on every member of L", "Recognizable languages need not be decidable."),
                              ("comp", "the complement of L is recognizable by a machine that halts on its members", "That alone does not decide L either.")),
                      "both", "The race gives one direction; the other direction is: a decider for L is a recognizer for L, and with the answers swapped it is a recognizer for the complement.", name="q1"):
        return
    rows = [("a", "L and its complement are both recognizable"), ("b", "L is recognizable and its complement is NOT recognizable"), ("c", "L is recognizable"),
            ("d", "L has a decider"), ("e", "the complement of L is recognizable")]
    cats = ui.opts(("dec", "L is decidable"), ("notdec", "L is not decidable"), ("open", "cannot tell from this alone"))
    answers = {"a": "dec", "b": "notdec", "c": "open", "d": "dec", "e": "open"}
    if ui.classify_rows(kit, iid, "For each situation, what follows about L?", rows, cats, answers,
                        "Both recognizable means decidable. A recognizable L with an unrecognizable complement cannot be decidable, because a decider would also give a recognizer for the complement.", name="c1"):
        kit.mark(iid)
    kit.finished(iid, "You stated the theorem and applied it to five situations.")


# ---------------------------------------------------------------------------------------------------- 12
def _break_race(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_break_race")
    ui.case_header("Case 015 · Race", "Break the race.")
    st.markdown("Build a race and make it fail. Find **two different ways** it can end with no answer: one by changing the schedule, one by changing the machines.")
    stt = ui.state(iid)
    broke = stt.setdefault("broke", {})
    keys = list(CANDIDATES)
    ka = st.selectbox("Machine A", keys, format_func=lambda k: CANDIDATES[k], key=ui.wkey(iid, "A"))
    kb = st.selectbox("Machine B", keys, format_func=lambda k: CANDIDATES[k], index=1, key=ui.wkey(iid, "B"))
    pat = st.text_input("Schedule (letters A and B, repeating)", value="AB", max_chars=6, key=ui.wkey(iid, "pat"))
    w = st.selectbox("Input", list(TEST_INPUTS), format_func=_label, key=ui.wkey(iid, "w"))
    if st.button("Run the race", key=ui.wkey(iid, "go")):
        if not pat or set(pat) - {"A", "B"}:
            st.error("The schedule must be made of the letters A and B.")
        else:
            r = dv.race(am.machine(ka), am.machine(kb), w, pat, 300)
            comp, _ = _complementary(ka, kb)
            stt["last"] = (r.outcome, r.winner, r.ticks, dv.schedule_is_fair(pat), comp, pat, ka, kb, w)
            if r.outcome == dv.OUTCOME_NO_ANSWER:
                broke["unfair" if not dv.schedule_is_fair(pat) else ("not_complementary" if not comp else "other")] = True
    last = stt.get("last")
    if last:
        outcome, winner, ticks, fair, comp, p, a_, b_, w_ = last
        r = dv.race(am.machine(a_), am.machine(b_), w_, p, 300)
        vis.show(vis.dovetailing_timeline_html(r))
        if outcome == dv.OUTCOME_NO_ANSWER:
            why = "the schedule never steps one of the machines" if not fair else ("the machines are not complementary: both stay silent on this input" if not comp else "neither machine accepted within the budget")
            st.warning(f"No answer, because {why}.")
        else:
            st.info(f"The race ended: machine {winner} accepted after {ticks} steps.")
    st.caption("Broken so far: " + (", ".join(sorted(k.replace("_", " ") for k in broke)) or "nothing yet"))
    if "unfair" in broke and "not_complementary" in broke:
        if kit.choose(iid, "Both failures ended with no answer. What do they have in common?",
                      ui.opts(("one", "In each, some machine that would have accepted never got to accept", ""),
                              ("rare", "They only fail on inputs of odd length, which are rare in practice", "The failures were produced by the schedule or by the pair of machines, not by the input."),
                              ("same", "They are the same failure, since in both cases the schedule is the thing that is broken", "One is about the schedule, one about the pair of languages.")),
                      "one", "Two different causes: an unfair schedule, and machines that do not cover every string. The theorem needs both a fair schedule and complementary languages.", name="q1"):
            kit.mark(iid)
    kit.finished(iid, "You broke the race in two different ways.")


# ---------------------------------------------------------------------------------------------------- 13
def _repair_scheduler(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc153_repair_scheduler")
    ui.case_header("Case 015 · Race", "Repair the scheduler.")
    st.markdown("The race below is broken: it uses the schedule <code>A</code> and two machines that recognize the same language. Repair it so it decides 'contains a 1' on every string up to length 5.", unsafe_allow_html=True)
    keys = list(CANDIDATES)
    ka = st.selectbox("Machine A", keys, format_func=lambda k: CANDIDATES[k], index=0, key=ui.wkey(iid, "A"))
    kb = st.selectbox("Machine B", keys, format_func=lambda k: CANDIDATES[k], index=0, key=ui.wkey(iid, "B"))
    pat = st.text_input("Schedule", value="A", max_chars=6, key=ui.wkey(iid, "pat"))
    stt = ui.state(iid)
    if st.button("Verify the repaired race", key=ui.wkey(iid, "go")):
        if not pat or set(pat) - {"A", "B"}:
            st.error("The schedule must be made of the letters A and B.")
        else:
            wrong, none = [], []
            for w in am.all_strings(5):
                m, r = dv.decide_by_race(am.machine(ka), am.machine(kb), w, pat, 300)
                if m is None:
                    none.append(w)
                elif m != (bool(am.MACHINE_FACTS[ka].language(w))):
                    wrong.append(w)
            stt["report"] = {"none": len(none), "wrong": len(wrong), "first_none": none[0] if none else None, "pat": pat, "ka": ka, "kb": kb}
    rep = stt.get("report")
    if not rep:
        return
    if rep["none"] or rep["wrong"]:
        bits = []
        if rep["none"]:
            bits.append(f"{rep['none']} input(s) got no answer, for example {_label(rep['first_none'])}")
        if rep["wrong"]:
            bits.append(f"{rep['wrong']} input(s) got a wrong verdict")
        ui.verdict_box("Still broken: " + "; ".join(bits) + ".", bounded=True)
        return
    ui.verdict_box("Repaired: all 63 strings up to length 5 got an answer, and every answer is right.")
    fair, comp = dv.schedule_is_fair(rep["pat"]), _complementary(rep["ka"], rep["kb"])[0]
    ui.evidence(f"schedule fair: {fair}; machines complementary on every string up to length 6: {comp}")
    if st.button("File the dovetailing proof", key=ui.wkey(iid, "file")):
        case_file.set_arc15_section(_CASE.id, "race", {"schedule": rep["pat"], "pair": f"{rep['ka']} / {rep['kb']}", "winner": "decides every tested input", "ticks": "finite for each input", "note": "fair schedule and complementary languages"})
        case_file.record_arc15_claim(_CASE.id, "15.3 repair", "a fair race between a recognizer for L and a recognizer for its complement decides L", "PROVED")
        kit.mark(iid)
    kit.finished(iid, "Dovetailing filed in the Case File.")


# ---------------------------------------------------------------------------------------------------- sandbox
def _sandbox_explore(config: dict[str, Any]) -> None:
    iid = config.get("instance_id", "sandbox_toc15_race")
    st.markdown("#### 🏁 Decision Race Lab")
    keys = list(CANDIDATES)
    ka = st.selectbox("Machine A", keys, format_func=lambda k: CANDIDATES[k], key=ui.wkey(iid, "A"))
    kb = st.selectbox("Machine B", keys, format_func=lambda k: CANDIDATES[k], index=1, key=ui.wkey(iid, "B"))
    pat = st.text_input("Schedule (letters A and B)", value="AB", max_chars=8, key=ui.wkey(iid, "pat"))
    w = st.text_input("Input (binary)", key=ui.wkey(iid, "w"), max_chars=20)
    budget = st.slider("Budget (steps)", 10, 400, 100, key=ui.wkey(iid, "budget"))
    if set(w) - {"0", "1"}:
        st.error("An input must use only the symbols 0 and 1.")
        return
    if not pat or set(pat) - {"A", "B"}:
        st.error("The schedule must be made of the letters A and B.")
        return
    r = dv.race(am.machine(ka), am.machine(kb), w, pat, budget)
    vis.show(vis.dovetailing_timeline_html(r))
