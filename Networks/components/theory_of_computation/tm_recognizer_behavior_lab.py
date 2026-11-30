"""Arc 15, Mission 15.2 ("Recognize, Even When You Cannot Decide") - dispatched by config["mode"]. Also serves the
`toc_recognizer_behavior_lab` Sandbox tool through mode "sandbox_explore" (open experiment; it never completes Learn).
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
from components.theory_of_computation import toc_tm_model as tm

_NAMESPACE = "tm_recognizer_behavior_lab"
_CASE = tpm.CASE_ZERO_N_ONE_N_TWO_N
kit = ui.Kit(_NAMESPACE)
O = ui.Option

DESCRIPTIONS = {
    "contains_one_decider": "Scans right. On a 1 it accepts. On the blank after the input it halts and rejects.",
    "find_one_recognizer": "Scans right. On a 1 it accepts. On a blank it keeps moving right.",
    "no_one_recognizer": "Scans right over 0s. On a blank it accepts. On a 1 it stays on that cell, in the same state, forever.",
    "empty_loops_contains_one": "Accepts on a 1. After reading at least one 0 it halts and rejects at the end of the input. If the very first cell is blank it moves right and keeps going.",
    "accepts_first_one_else_loops": "Accepts if the first symbol is a 1. Otherwise it moves right forever.",
    "contains_11_decider": "Scans for two 1s in a row. At the end of the input it halts and rejects.",
    "only_zero_decider": "Accepts the input 0 and nothing else. Every other input halts and rejects.",
}


def is_complete(instance_id: str) -> bool:
    return interaction_tracking.is_interacted(instance_id, _NAMESPACE)


def render(config: dict[str, Any] | None = None) -> None:
    config = config or {}
    mode = config.get("mode", "never_says_no")
    dispatch = {
        "never_says_no": _never_says_no, "watch_the_loop": _watch_the_loop, "recognizer_behavior": _recognizer_behavior, "decider_vs_recognizer": _decider_vs_recognizer,
        "complement_question": _complement_question, "naive_complement": _naive_complement, "why_swap_fails": _why_swap_fails, "recognizers_cooperate": _recognizers_cooperate,
        "race_preview": _race_preview, "classify_machine": _classify_machine, "recognition_review": _recognition_review, "sandbox_explore": _sandbox_explore,
    }
    renderer = dispatch.get(mode)
    if renderer is None:
        st.error(f"Unknown tm_recognizer_behavior_lab mode: '{mode}'")
        return
    ui.inject_css()
    case_file.ensure_case(_CASE, arc_label="Arc 15")
    renderer(config)


def _iid(config: dict[str, Any], default: str) -> str:
    return config.get("instance_id", default)


def _truth(key: str, w: str) -> str:
    """'acc' | 'rej' | 'run' from the machine's CONSTRUCTION (never from a bounded run)."""
    f = am.MACHINE_FACTS[key]
    if f.language(w):
        return "acc"
    return "run" if (f.loops_on is not None and f.loops_on(w)) else "rej"


def _verdict(machine, w: str, bound: int = 60) -> str:
    o = dm.observe(machine, w, bound)
    return {am.STATUS_ACCEPT: "ACCEPT", am.STATUS_REJECT: "REJECT"}.get(o.ending, f"STEP LIMIT REACHED at {o.steps} (bounded observation)")


# ---------------------------------------------------------------------------------------------------- 1
def _never_says_no(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_never_says_no")
    ui.case_header("Case 015 · Recognizers", "A machine that never says no.")
    machine = am.machine("find_one_recognizer")
    st.markdown("This machine scans for a 1. Run it on at least four different inputs, with and without a 1.")
    ui.show_rules(machine)
    n = kit.tally(iid, "Input to run", lambda w: _verdict(machine, w, 50), need=4, suggestions=("1", "0100", "00", ""))
    runs = ui.state(iid).get("t_runs", {})
    if n < 4 or not any("1" not in w for w in runs) or not any("1" in w for w in runs):
        st.caption(f"{n}/4 distinct inputs run; include at least one input with a 1 and one without.")
        return
    if kit.choose(iid, "On inputs WITH a 1 the machine said ACCEPT. What did it ever say on inputs WITHOUT a 1?",
                  ui.opts(("nothing", "Nothing: it never reached a halting state on those inputs", ""),
                          ("reject", "REJECT, reached after the machine runs off the end of the input", "The table shows no REJECT on those inputs: no rule leads to the reject state."),
                          ("accept", "ACCEPT, because the scan ends without finding a symbol that stops it", "It accepts only after seeing a 1, and these inputs have none.")),
                  "nothing", "This machine accepts every string in its language and gives no answer at all for the others. That is what a recognizer may do.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You ran a recognizer that never says no.")


# ---------------------------------------------------------------------------------------------------- 2
def _watch_the_loop(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_watch_the_loop")
    ui.case_header("Case 015 · Recognizers", "Watch the loop.")
    machine = am.machine("find_one_recognizer")
    w = "00"
    stt = ui.state(iid)
    k = stt.setdefault("k", 0)
    st.markdown(f"Step the machine on the input <code>{w}</code> one step at a time.", unsafe_allow_html=True)
    cols = st.columns(3)
    if cols[0].button("Step ▶", key=ui.wkey(iid, "step")):
        stt["k"] = k = min(k + 1, 20)
    if cols[1].button("Step ×5 ▶▶", key=ui.wkey(iid, "step5")):
        stt["k"] = k = min(k + 5, 20)
    if cols[2].button("Reset", key=ui.wkey(iid, "reset")):
        stt["k"] = k = 0
    cfg = tm.start_configuration(machine, w)
    rows = []
    for i in range(k + 1):
        rows.append(f"step {i:>2}: state {cfg.state}, head at cell {cfg.head}, reads {cfg.read_symbol()!r}")
        res = tm.step_once(machine, cfg)
        if res.status != "stepped":
            break
        cfg = res.configuration
    st.code("\n".join(rows), language="text")
    if k < 12:
        st.caption(f"Step to at least 12 to continue ({k}/12).")
        return
    head12 = tm.start_configuration(machine, w)
    for _ in range(12):
        head12 = tm.step_once(machine, head12).configuration
    if not kit.numeric(iid, "After 12 steps, at which cell is the head?", head12.head, "Right: the head moves one cell right at every step, and nothing ever tells it to stop.", name="n1", hi=200):
        return
    if st.button("Run the loop check", key=ui.wkey(iid, "loopcheck")):
        stt["loopcheck"] = True
    if stt.get("loopcheck"):
        proof = dm.loop_proof(machine, w)
        ui.verdict_box(f"An ARGUMENT, checked mechanically: {proof.reason}.")
        st.caption("This is different from watching 12 or 120 steps: it explains every later step too.")
        if kit.choose(iid, "Which statement is the one that actually shows the machine never halts on 00?",
                      ui.opts(("arg", "From step 2 on, the machine is in q0 reading a blank, and its rule for that situation always repeats it", ""),
                              ("obs", "I watched it for twelve steps and again for twenty, and it never halted in either run, so it is stuck", "A longer watch is still a bounded observation."),
                              ("feel", "It looks like it is going nowhere: the head just keeps walking right over blank cells with nothing to find", "That is an impression, not a reason.")),
                      "arg", "A repeated configuration with no way out is an argument. A long run without a halt is only an observation.", name="q2"):
            kit.mark(iid)
    kit.finished(iid, "You stepped a loop and separated watching from proving.")


# ---------------------------------------------------------------------------------------------------- 3
def _recognizer_behavior(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_recognizer_behavior")
    ui.case_header("Case 015 · Recognizers", "Predict each behavior from the rules.")
    pairs = [("find_one_recognizer", "0100"), ("find_one_recognizer", "000"), ("no_one_recognizer", "01"), ("no_one_recognizer", "000"), ("contains_one_decider", "000")]
    for key in ("find_one_recognizer", "no_one_recognizer", "contains_one_decider"):
        st.markdown(f"**{am.MACHINE_FACTS[key].title}**: {DESCRIPTIONS[key]}")
    rows = [(f"r{i}", f"{am.MACHINE_FACTS[k].title} on {w}") for i, (k, w) in enumerate(pairs)]
    answers = {f"r{i}": _truth(k, w) for i, (k, w) in enumerate(pairs)}
    cats = ui.opts(("acc", "halts and accepts"), ("rej", "halts and rejects"), ("run", "never halts"))
    if ui.classify_rows(kit, iid, "Say what each machine does, using only its rules.", rows, cats, answers, "Each answer follows from the rules: a 1 sends the first machine to accept, a blank sends it to keep going, and the second machine stays on a 1 forever."):
        kit.mark(iid)
    kit.finished(iid, "You predicted three kinds of behavior from the rules.")


# ---------------------------------------------------------------------------------------------------- 4
def _decider_vs_recognizer(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_decider_vs_recognizer")
    ui.case_header("Case 015 · Recognizers", "Decider versus recognizer.")
    st.markdown("Three machines accept exactly the strings with a 1. Their behavior on every string up to length 4:")
    keys = list(ui.shown_order(iid, ["contains_one_decider", "find_one_recognizer", "empty_loops_contains_one"]))
    names = {k: f"Machine {chr(80 + i)}" for i, k in enumerate(keys)}
    inputs = am.all_strings(4)
    vis.show(vis.recognizer_decider_board_html([dm.candidate_row(k, am.is_contains_one, inputs, bound=80) for k in keys], titles=names))
    for k in keys:
        st.markdown(f"**{names[k]}**: {DESCRIPTIONS[k]}")
    rows = [(k, names[k]) for k in keys]
    answers = {k: ("decider" if am.MACHINE_FACTS[k].is_decider else "rec") for k in keys}
    cats = ui.opts(("decider", "a decider"), ("rec", "a recognizer that is not a decider"))
    if ui.classify_rows(kit, iid, "Classify each machine for the language 'contains a 1'.", rows, cats, answers,
                        "A decider halts on every input. The other two accept the language but fail to halt somewhere - one of them on almost every non-member, one on a single input."):
        kit.mark(iid)
    kit.finished(iid, "You separated a decider from two recognizers.")


# ---------------------------------------------------------------------------------------------------- 5
def _complement_question(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_complement_question")
    ui.case_header("Case 015 · Complement", "What happens to the complement?")
    a, b = am.machine("find_one_recognizer"), am.machine("no_one_recognizer")
    st.markdown("L is the language of strings that contain a 1. Its **complement** is every string over {0,1} that does NOT contain a 1. "
                "Machine A recognizes L. Machine B is a different machine. Run both on the same inputs.")
    ui.show_rules(a, "Machine A's rules")
    ui.show_rules(b, "Machine B's rules")
    n = kit.tally(iid, "Input to run on both machines", lambda w: f"A: {_verdict(a, w, 40)}  |  B: {_verdict(b, w, 40)}", need=4, suggestions=("1", "", "000", "0110"))
    if n < 4:
        st.caption(f"{n}/4 distinct inputs run.")
        return
    if kit.choose(iid, "Which strings does machine B accept?",
                  ui.opts(("comp", "Exactly the strings with no 1: the complement of L", ""),
                          ("l", "Exactly L: B accepts the same strings that machine A accepts", "Compare B's ACCEPT lines with the strings that contain a 1."),
                          ("all", "Every string over {0,1}: B eventually accepts whatever you give it", "B did not accept inputs with a 1."),
                          ("none", "No string: B never reached its accept state on any of the inputs run", "B accepted the empty input and strings of 0s.")),
                  "comp", "B accepts the complement. Both languages are recognizable - and neither machine is a decider.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You found a recognizer for the complement as well.")


# ---------------------------------------------------------------------------------------------------- 6
def _naive_complement(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_naive_complement")
    ui.case_header("Case 015 · Complement", "The naive complement trick.")
    a = am.machine("find_one_recognizer")
    swapped = dm.naive_complement_swap(a)
    st.markdown("An idea: to recognize the complement of L, take machine A and **swap its accept and reject states**. Predict what the swapped machine does, then see the real run.")
    opt = ui.opts(("acc", "ACCEPT (it halts in the accept state)"), ("rej", "REJECT (it halts without accepting)"), ("run", "It is still running when the step limit is reached"))
    for i, (w, truth) in enumerate((("1", "rej"), ("000", "run"), ("", "run"))):
        label = "the empty input" if w == "" else w

        def reveal(correct: bool, w=w) -> None:
            vis.show(vis.decision_behavior_trace_html(swapped, w, 30, 10))
            st.success("Matches your prediction.") if correct else st.info("Not what you predicted: compare with what the swapped machine's rules do on this input.")

        res = kit.predict(iid, f"What does the swapped machine do on {label}?", opt, truth, name=f"p{i}", reveal=reveal)
        if res is None:
            return
    kit.mark(iid)
    kit.finished(iid, "You swapped the states and watched what really happened.")


# ---------------------------------------------------------------------------------------------------- 7
def _why_swap_fails(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_why_swap_fails")
    ui.case_header("Case 015 · Complement", "Why the swap fails.")
    a = am.machine("find_one_recognizer")
    swapped = dm.naive_complement_swap(a)
    comp = [w for w in am.all_strings(4) if am.is_no_one(w)]
    accepted = sum(1 for w in comp if am.observe(swapped, w, 80)[0] == am.STATUS_ACCEPT)
    st.markdown(f"The complement of L, restricted to strings up to length 4, has **{len(comp)}** strings: " + ", ".join("ε" if w == "" else w for w in comp) + ". Run the swapped machine on all of them.")
    stt = ui.state(iid)
    if st.button("Run the swapped machine on all of them", key=ui.wkey(iid, "runall")):
        stt["ran"] = True
    if not stt.get("ran"):
        return
    vis.show("<div class='toc15-evidence'>" + "<br>".join(f"{('ε' if w == '' else w)} → {_verdict(swapped, w, 80)}" for w in comp) + "</div>")
    if not kit.numeric(iid, f"How many of those {len(comp)} complement strings does the swapped machine ACCEPT?", accepted, "None: the swapped machine accepts no string at all.", name="n1", hi=50):
        return
    if not kit.choose(iid, "On those strings the swapped machine was still running at the step limit. Why does swapping the labels not make it halt?",
                      ui.opts(("labels", "Swapping the labels changes what a HALT means, but it never changes whether the machine halts", ""),
                              ("slow", "The machine is just slow: with a much larger step limit the swapped machine would reach a halting state", "Its rules move right on a blank at every step: more time changes nothing."),
                              ("bug", "The swap was done wrongly: the accept and reject states were not exchanged in every rule of the machine", "The swap was exactly accept-for-reject.")),
                      "labels", "Swapping labels renames the endings. A run that never ends has no ending to rename.", name="q2"):
        return
    if kit.choose(iid, "What would a correct recognizer for the complement have to do on the input 000?",
                  ui.opts(("accept", "Halt and accept: the string is in the complement", ""), ("reject", "Halt and reject: the string is not in the language", "000 is in the complement, so a recognizer for the complement must accept it."), ("loop", "Run forever: it only has to accept some members", "A recognizer must accept every member of its language.")),
                  "accept", "Members of the complement must be accepted, and the swap cannot do that for 000.", name="q3"):
        kit.mark(iid)
    kit.finished(iid, "You counted exactly where the swap fails.")


# ---------------------------------------------------------------------------------------------------- 8
def _recognizers_cooperate(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_recognizers_cooperate")
    ui.case_header("Case 015 · Cooperation", "Two recognizers can cooperate.")
    a, b = am.machine("find_one_recognizer"), am.machine("no_one_recognizer")
    w = "0000"
    stt = ui.state(iid)
    seq = stt.setdefault("seq", "")
    st.markdown(f"Machine A recognizes L (strings with a 1) and machine B recognizes its complement. On the input <code>{w}</code> exactly one of them will eventually accept. "
                "You are the scheduler: choose which machine takes the next step.", unsafe_allow_html=True)
    cols = st.columns(3)
    if cols[0].button("Step A", key=ui.wkey(iid, "A")):
        stt["seq"] = seq = seq + "A"
    if cols[1].button("Step B", key=ui.wkey(iid, "B")):
        stt["seq"] = seq = seq + "B"
    if cols[2].button("Reset", key=ui.wkey(iid, "R")):
        stt["seq"] = seq = ""
    if not seq:
        st.caption("Take a step to begin.")
        return
    r = dv.race(a, b, w, seq, len(seq))
    vis.show(vis.dovetailing_timeline_html(r))
    if r.outcome == dv.OUTCOME_NO_ANSWER:
        st.caption(f"{len(seq)} steps scheduled; neither machine has accepted yet.")
        return
    who = r.winner
    ui.verdict_box(f"Machine {who} accepted {w} after {r.steps_a} steps of A and {r.steps_b} steps of B.")
    if kit.choose(iid, "You had to decide which machine to step. What is the risk of only ever stepping machine A?",
                  ui.opts(("starve", "If A never halts on this input, B never gets a step and no answer is found", ""),
                          ("slow", "It is merely a little slower, because A eventually gives an answer on every input, member or not", "If A never accepts, there is no end to the slowness."),
                          ("none", "No risk: A is a recognizer, so it always reaches an answer for every input that is given to it", "A recognizes L; on a string outside L it may never halt.")),
                  "starve", "A schedule that can starve one machine can lose the answer. Alternating steps never starves either.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You played the scheduler and found the risk of an unfair schedule.")


# ---------------------------------------------------------------------------------------------------- 9
def _race_preview(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_race_preview")
    ui.case_header("Case 015 · Preview", "A preview of the decision race.")
    a, b = am.machine("find_one_recognizer"), am.machine("no_one_recognizer")
    st.markdown("Now let the machines alternate steps: A, B, A, B, … Run the race on each input below.")
    stt = ui.state(iid)
    done = stt.setdefault("done", {})
    for w in ("0100", "000", "11"):
        if st.button(f"Race on {w}", key=ui.wkey(iid, f"race_{w}")):
            done[w] = True
        if done.get(w):
            member, r = dv.decide_by_race(a, b, w, "AB", 200)
            vis.show(vis.dovetailing_timeline_html(r))
            st.markdown(f"Verdict: **{'in L' if member else 'not in L'}** (found after {r.ticks} steps).")
    if len(done) < 3:
        st.caption(f"{len(done)}/3 races run.")
        return
    if kit.choose(iid, "In every race exactly one machine accepted. Why is that guaranteed for this pair?",
                  ui.opts(("either", "Every string is either in L or in its complement, and each machine accepts its own language", ""),
                          ("luck", "Luck: these three strings happened to be easy ones, and a harder string would leave both machines silent", "The guarantee holds for every string, not these three."),
                          ("both", "Both machines accept every string eventually, and the race simply reports whichever one was first", "Only one accepted in each race.")),
                  "either", "Each string is in exactly one of the two languages, and the matching machine accepts it. The next mission turns this into a theorem.", name="q1"):
        kit.mark(iid)
    kit.finished(iid, "You ran a preview of the decision race.")


# ---------------------------------------------------------------------------------------------------- 10
def _classify_machine(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_classify_machine")
    ui.case_header("Case 015 · Classification", "Classify the machine.")
    keys = ["contains_11_decider", "no_one_recognizer", "accepts_first_one_else_loops", "only_zero_decider", "empty_loops_contains_one", "find_one_recognizer"]
    rows = [(k, f"{am.MACHINE_FACTS[k].title}: {DESCRIPTIONS[k]}") for k in keys]
    answers = {k: ("decider" if am.MACHINE_FACTS[k].is_decider else "rec") for k in keys}
    cats = ui.opts(("decider", "a decider for the language it accepts"), ("rec", "a recognizer for the language it accepts, but not a decider"))
    if ui.classify_rows(kit, iid, "Classify each machine from its rules.", rows, cats, answers, "A machine is a decider only when no input can make it run forever."):
        kit.mark(iid)
    kit.finished(iid, "You classified six machines from their rules.")


# ---------------------------------------------------------------------------------------------------- 11
def _recognition_review(config: dict[str, Any]) -> None:
    iid = _iid(config, "toc152_recognition_review")
    ui.case_header("Case 015 · Review", "Recognition review.")
    stt = ui.state(iid)
    st.markdown("A student's program is the scanner that never says no. They ran it on <code>0000000000</code> with a time limit and then gave up. Re-run it with different limits.", unsafe_allow_html=True)
    tried = stt.setdefault("tried", {})
    limit = st.slider("Step limit", 5, 400, 20, key=ui.wkey(iid, "limit"))
    if st.button("Run with this limit", key=ui.wkey(iid, "run")):
        tried[limit] = _verdict(am.machine("find_one_recognizer"), "0" * 10, limit)
    for k in sorted(tried):
        ui.evidence(f"limit {k}: {tried[k]}")
    if len(tried) < 2:
        st.caption(f"{len(tried)}/2 limits tried.")
        return
    if not kit.choose(iid, "A student says: \"My program printed nothing for an hour, so it is stuck in an infinite loop.\" What is the correct response?",
                      ui.opts(("obs", "An hour without output is a bounded observation; it might still finish. Only a reason that covers every later step shows it never halts", ""),
                              ("proof", "One hour is long enough to be sure: a program that has produced no output for that long is stuck in an infinite loop for good", "No finite time is long enough to be a proof about all later steps."),
                              ("halt", "It must have halted without printing anything, because a program still running would have produced some output by now", "Nothing in the observation shows that.")),
                      "obs", "Transfer: the same distinction you met in the machine runs.", name="q1"):
        return
    if not kit.choose(iid, "A recognizer for a language L exists. Which statement follows?",
                      ui.opts(("not", "Nothing about whether L is decidable: a decider may or may not exist", ""),
                              ("dec", "L is decidable: a recognizer for L can always be turned into a machine that also rejects", "A recognizer may loop on strings outside L."),
                              ("undec", "L is undecidable: a language with only a recognizer has no way of ever being decided", "Recognizers exist for many decidable languages.")),
                      "not", "Recognizable does not mean decidable, and it does not mean undecidable either.", name="q2"):
        return
    if kit.choose(iid, "To recognize the complement of a recognizable language, a colleague swaps the accept and reject states. What must you tell them?",
                  ui.opts(("fail", "The swap changes verdicts but not halting, so it fails on every input where the original machine runs forever", ""),
                          ("ok", "It works whenever the language is recognizable, since swapping is the standard way to recognize a complement", "The failing example in this mission was a recognizable language."),
                          ("slow", "It works but is slow: on inputs where the original runs for a long time the swapped machine answers just as late", "On a looping input it never gives an answer, however long you wait.")),
                      "fail", "Transfer: you saw exactly where the swap leaves the machine running.", name="q3"):
        case_file.set_arc15_section(_CASE.id, "recognizer", {"machine": "find_one_recognizer", "classification": "recognizer, not a decider", "observation": "never halts on strings with no 1; the accept/reject swap does not turn it into a recognizer for the complement"})
        case_file.record_arc15_claim(_CASE.id, "15.2 review", "a recognizer for L need not decide L, and the accept/reject swap does not recognize the complement", "PROVED")
        case_file.set_arc15_recognizability_status(_CASE.id, "recognizer found for L and for its complement; neither is a decider; swapping accept and reject does not recognize the complement")
        kit.mark(iid)
    kit.finished(iid, "Recognition contract filed in the Case File.")


# ---------------------------------------------------------------------------------------------------- sandbox (never completes Learn)
def _sandbox_explore(config: dict[str, Any]) -> None:
    iid = config.get("instance_id", "sandbox_toc15_recognizer")
    st.markdown("#### 🔎 Recognizer Behavior Lab")
    keys = list(am.MACHINE_FACTS)
    key = st.selectbox("Machine", keys, format_func=lambda k: am.MACHINE_FACTS[k].title, key=ui.wkey(iid, "machine"))
    w = st.text_input("Input (binary; empty is allowed)", key=ui.wkey(iid, "input"), max_chars=20)
    bound = st.slider("Step limit", 5, 200, 40, key=ui.wkey(iid, "bound"))
    st.caption(DESCRIPTIONS.get(key, ""))
    if set(w) - {"0", "1"}:
        st.error("An input must use only the symbols 0 and 1.")
        return
    machine = am.machine(key)
    vis.show(vis.decision_behavior_trace_html(machine, w, bound))
    st.caption("A run that reaches the step limit is a bounded observation, not a proof that the machine never halts.")
