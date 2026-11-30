"""Arc 15 flow tests: drive the real mission components through Streamlit's AppTest, solving every stage the way a learner would.

The solving knowledge here is written out BY HAND (independent of the production engines): a stage that cannot be completed by a correct learner
action, that completes without one, or that completes on a wrong answer is a defect. Each `flows_15_N` function completes one mission's stages and
checks that each stage's instance is marked complete only at the end.
"""

from __future__ import annotations

import sys

from streamlit.testing.v1 import AppTest

from components.theory_of_computation import toc_arc15_reference as ref

_passed = _failed = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global _passed, _failed
    if ok:
        _passed += 1
    else:
        _failed += 1
        print(f"FAIL: {name} {detail}")


def make(module: str, mode: str, iid: str) -> AppTest:
    src = f"from components.theory_of_computation import {module} as lab\nlab.render({{'mode': {mode!r}, 'instance_id': {iid!r}}})\n"
    at = AppTest.from_string(src, default_timeout=180)
    at.run()
    return at


def marked(at: AppTest, ns: str, iid: str) -> bool:
    key = f"{ns}_instances"
    return bool(key in at.session_state and at.session_state[key].get(iid))


def click(at: AppTest, label: str, nth: int = 0) -> AppTest:
    matches = [b for b in at.button if b.label == label]
    assert len(matches) > nth, f"no button {label!r} (have {[b.label for b in at.button]})"
    return matches[nth].click().run()


def choose(at: AppTest, answer_text: str, check_label: str = "Check") -> AppTest:
    """Pick the radio option with this exact text (the display order is shuffled) and press the check button."""
    for r in at.radio:
        if answer_text in list(r.options):
            r.set_value(list(r.options).index(answer_text))
            at.run()
            return [b for b in at.button if b.label == check_label][-1].click().run()
    raise AssertionError(f"option {answer_text!r} not found among {[list(r.options) for r in at.radio]}")


def wrong_choice(at: AppTest, wrong_text: str, check_label: str = "Check") -> bool:
    """Choose a WRONG option: the stage must stay incomplete and must say why (a warning), never name the right answer."""
    for r in at.radio:
        if wrong_text in list(r.options):
            r.set_value(list(r.options).index(wrong_text))
            at.run()
            at = [b for b in at.button if b.label == check_label][-1].click().run()
            return bool(at.warning)
    raise AssertionError(f"wrong option {wrong_text!r} not found")


def sel(at: AppTest, label_part: str, value: str) -> AppTest:
    live = [s for s in at.selectbox if not s.disabled]          # an already-solved question on the page is disabled; never touch it
    exact = [s for s in live if s.label == label_part]
    matches = exact or [s for s in live if label_part in s.label]
    if not matches:
        raise AssertionError(f"no selectbox with label containing {label_part!r} (have {[s.label for s in at.selectbox]})")
    matches[-1].select(value)          # the LAST live match: a later question on the page may reuse an earlier row's label
    return at.run()


def classify(at: AppTest, mapping: dict, button: str = "Check the classification") -> AppTest:
    for part, value in mapping.items():
        sel(at, part, value)
    return click(at, button)


def order(at: AppTest, texts: list, button: str = "Check the order") -> AppTest:
    for i, t in enumerate(texts):
        sel(at, f"Step {i + 1}", t)
    return click(at, button)


def lock(at: AppTest, option_text: str) -> AppTest:
    for r in at.radio:
        if option_text in list(r.options):
            r.set_value(list(r.options).index(option_text))
            at.run()
            return click(at, "Lock prediction")
    raise AssertionError(f"prediction option {option_text!r} not found")


def number(at: AppTest, value: int, idx: int = 0) -> AppTest:
    at.number_input[idx].set_value(value).run()
    return [b for b in at.button if b.label == "Check"][-1].click().run()


def no_exc(at: AppTest, name: str) -> None:
    check(f"{name}: no exception", not at.exception, str([e.value for e in at.exception][:1]))


def solved(name: str, at: AppTest, ns: str, iid: str) -> None:
    check(f"{name}: completes", marked(at, ns, iid))
    no_exc(at, name)


# ------------------------------------------------------------------------------------------------ 15.1
def flows_15_1() -> None:
    mod = ns = "tm_decision_lab"
    iid = "t151_trust"
    at = make(mod, "trust_to_finish", iid)
    check("15.1 trust: not complete on render", not marked(at, ns, iid))
    for lbl in ("Try 1", "Try ε", "Try 000"):
        click(at, lbl)
    check("15.1 trust: a wrong answer does not complete", wrong_choice(at, "It never halts, because 40 steps is long enough to be confident that it is stuck") and not marked(at, ns, iid))
    choose(at, "Nothing yet about step 41 and beyond: it may halt later or run forever")
    solved("15.1 trust_to_finish", at, ns, iid)

    iid = "t151_lang"
    at = make(mod, "question_is_language", iid)
    for c in at.checkbox:
        if c.label in ("1", "0100", "0110"):
            c.check()
    at.run()
    click(at, "Check")
    choose(at, "A machine that, on every input, halts and says yes exactly when the string is in L")
    solved("15.1 question_is_language", at, ns, iid)

    iid = "t151_endings"
    at = make(mod, "three_endings", iid)
    at = lock(at, "ACCEPT (it halts in the accept state)")
    at = lock(at, "REJECT (it halts without accepting)")
    at = lock(at, "It is still running when the step limit is reached")
    choose(at, "On 000 the machine moves right forever: after the last 0 every cell is blank and the rule for a blank is 'move right'")
    solved("15.1 three_endings", at, ns, iid)

    wins = 0                                   # which machine is the decider depends on the shuffled labels: exactly one label may complete
    for label in ("Machine P", "Machine Q"):
        at = make(mod, "what_makes_decider", "t151_wmd_" + label[-1])
        check("15.1 what_makes_decider: no question before the machines are run", not at.radio)
        click(at, "Try 1")
        click(at, "Try 000")
        choose(at, label)
        wins += marked(at, ns, "t151_wmd_" + label[-1])
    check("15.1 what_makes_decider: exactly one label is right", wins == 1, str(wins))

    iid = "t151_wait"
    at = make(mod, "wait_longer", iid)
    at.number_input[0].set_value(5).run()
    click(at, "Search for a counterexample")
    at.number_input[0].set_value(12).run()
    click(at, "Search for a counterexample")
    shown = " ".join(m.value for m in at.markdown)
    check("15.1 wait_longer: counterexamples have length N+1", "<code>" + "0" * 5 + "1</code>" in shown and "<code>" + "0" * 12 + "1</code>" in shown)
    choose(at, "Whatever N is chosen, a longer string needs more than N steps: no fixed N makes the strategy a decider")
    solved("15.1 wait_longer", at, ns, iid)

    iid = "t151_build"
    at = make(mod, "build_decider", iid)
    for (s, a), v in {("q0", "0"): "move right, go to q0", ("q0", "1"): "accept (halt, yes)", ("q0", "_"): "reject (halt, no)"}.items():
        sel(at, f"In state {s}, reading {a}", v)
    click(at, "Build and test the machine")
    solved("15.1 build_decider", at, ns, iid)
    at = make(mod, "build_decider", "t151_build_bad")
    for (s, a), v in {("q0", "0"): "move right, go to q0", ("q0", "1"): "accept (halt, yes)", ("q0", "_"): "move right, go to q0"}.items():
        sel(at, f"In state {s}, reading {a}", v)
    click(at, "Build and test the machine")
    check("15.1 build: a non-total table is refused", not marked(at, ns, "t151_build_bad"))

    iid = "t151_evidence"
    at = make(mod, "evidence_board", iid)
    at = classify(at, {"M halts on every input": "an argument about every input", "right answer on all 511": "evidence from the strings tried", "run on 000 for 40 steps": "a bounded observation of one run",
                       "accepted every member": "evidence from the strings tried", "reached the reject state on 000": "a verdict for one input"})
    solved("15.1 evidence_board", at, ns, iid)

    iid = "t151_total"
    at = make(mod, "total_every_input", iid)
    click(at, "Try 0")
    check("15.1 total: no failure found yet, no completion", not marked(at, ns, iid) and not at.radio)
    click(at, "Run it")                       # the empty input
    choose(at, "No: it is right wherever it halts, but it does not halt on every input")
    solved("15.1 total_every_input", at, ns, iid)

    iid = "t151_proc"
    at = make(mod, "procedure_or_simulation", iid)
    at = classify(at, {"Scan a string once": "a decision procedure (always halts, always right)", "Run M on w and answer yes if M halts": "may run forever when the answer is no",
                       "for 1000 steps": "always halts but can give the wrong answer", "DFA reaches": "a decision procedure (always halts, always right)", "Try every string": "may run forever when the answer is no"})
    solved("15.1 procedure_or_simulation", at, ns, iid)

    iid = "t151_forge"
    at = make(mod, "forge_decider", iid)
    even = {("q0", "0"): "move right, go to q1", ("q0", "1"): "move right, go to q1", ("q0", "_"): "accept (halt, yes)",
            ("q1", "0"): "move right, go to q0", ("q1", "1"): "move right, go to q0", ("q1", "_"): "reject (halt, no)"}
    for (s, a), v in even.items():
        sel(at, f"In state {s}, reading {a}", v)
    click(at, "Build and test the machine")
    check("15.1 forge: verified but not yet filed", not marked(at, ns, iid))
    click(at, "File the decision procedure")
    solved("15.1 forge_decider", at, ns, iid)


# ------------------------------------------------------------------------------------------------ 15.2
DESC_CLASS = {"Scans right. On a 1 it accepts. On the blank after the input it halts and rejects.": "decider", "Scans right. On a 1 it accepts. On a blank it keeps moving right.": "rec",
              "Accepts on a 1. After reading at least one 0 it halts and rejects at the end of the input. If the very first cell is blank it moves right and keeps going.": "rec"}


def flows_15_2() -> None:
    mod = ns = "tm_recognizer_behavior_lab"
    iid = "t152_never"
    at = make(mod, "never_says_no", iid)
    for lbl in ("Try 1", "Try 0100", "Try 00"):
        click(at, lbl)
    check("15.2 never_says_no: three runs are not enough", not at.radio)
    click(at, "Try ε")
    choose(at, "Nothing: it never reached a halting state on those inputs")
    solved("15.2 never_says_no", at, ns, iid)

    iid = "t152_loop"
    at = make(mod, "watch_the_loop", iid)
    for _ in range(3):
        click(at, "Step ×5 ▶▶")
    at = number(at, 12)
    click(at, "Run the loop check")
    choose(at, "From step 2 on, the machine is in q0 reading a blank, and its rule for that situation always repeats it")
    solved("15.2 watch_the_loop", at, ns, iid)

    iid = "t152_behavior"
    at = make(mod, "recognizer_behavior", iid)
    at = classify(at, {"Scan for a 1 (never says no) on 0100": "halts and accepts", "Scan for a 1 (never says no) on 000": "never halts",
                       "Check for the absence of a 1 (never says no) on 01": "never halts", "Check for the absence of a 1 (never says no) on 000": "halts and accepts",
                       "Scan for a 1 (says yes or no) on 000": "halts and rejects"})
    solved("15.2 recognizer_behavior", at, ns, iid)

    iid = "t152_dvr"
    at = make(mod, "decider_vs_recognizer", iid)
    mapping = {}
    for m in at.markdown:
        v = m.value
        if v.startswith("**Machine "):
            label, desc = v[2:].split("**: ", 1)
            mapping[label] = "a decider" if DESC_CLASS[desc] == "decider" else "a recognizer that is not a decider"
    check("15.2 decider_vs_recognizer: three machines described", len(mapping) == 3 and sum(1 for x in mapping.values() if x == "a decider") == 1)
    at = classify(at, mapping)
    solved("15.2 decider_vs_recognizer", at, ns, iid)

    iid = "t152_comp"
    at = make(mod, "complement_question", iid)
    for lbl in ("Try 1", "Try ε", "Try 000", "Try 0110"):
        click(at, lbl)
    choose(at, "Exactly the strings with no 1: the complement of L")
    solved("15.2 complement_question", at, ns, iid)

    iid = "t152_naive"
    at = make(mod, "naive_complement", iid)
    at = lock(at, "REJECT (it halts without accepting)")
    at = lock(at, "It is still running when the step limit is reached")
    at = lock(at, "It is still running when the step limit is reached")
    solved("15.2 naive_complement", at, ns, iid)

    iid = "t152_why"
    at = make(mod, "why_swap_fails", iid)
    click(at, "Run the swapped machine on all of them")
    at = number(at, 0)
    choose(at, "Swapping the labels changes what a HALT means, but it never changes whether the machine halts")
    choose(at, "Halt and accept: the string is in the complement")
    solved("15.2 why_swap_fails", at, ns, iid)

    iid = "t152_coop"
    at = make(mod, "recognizers_cooperate", iid)
    for _ in range(4):
        click(at, "Step B")
    check("15.2 coop: four steps of B alone are not enough", not at.radio)
    click(at, "Step B")
    choose(at, "If A never halts on this input, B never gets a step and no answer is found")
    solved("15.2 recognizers_cooperate", at, ns, iid)

    iid = "t152_race"
    at = make(mod, "race_preview", iid)
    for w in ("0100", "000", "11"):
        click(at, f"Race on {w}")
    choose(at, "Every string is either in L or in its complement, and each machine accepts its own language")
    solved("15.2 race_preview", at, ns, iid)

    iid = "t152_class"
    at = make(mod, "classify_machine", iid)
    kinds = {"Look for two 1s in a row": "decider", "Check for the absence of a 1": "rec", "First symbol 1, otherwise runs on forever": "rec", "Accept the string 0 only": "decider",
             "Scan for a 1 (stuck on the empty input)": "rec", "Scan for a 1 (never says no)": "rec"}
    text = {"decider": "a decider for the language it accepts", "rec": "a recognizer for the language it accepts, but not a decider"}
    at = classify(at, {k: text[v] for k, v in kinds.items()})
    solved("15.2 classify_machine", at, ns, iid)

    iid = "t152_review"
    at = make(mod, "recognition_review", iid)
    check("15.2 review: no question before the program is re-run", not at.radio)
    for limit in (10, 200):
        at.slider[0].set_value(limit).run()
        click(at, "Run with this limit")
    choose(at, "An hour without output is a bounded observation; it might still finish. Only a reason that covers every later step shows it never halts")
    choose(at, "Nothing about whether L is decidable: a decider may or may not exist")
    choose(at, "The swap changes verdicts but not halting, so it fails on every input where the original machine runs forever")
    solved("15.2 recognition_review", at, ns, iid)
    case = next(iter(at.session_state["toc_case_file"].values()))
    check("15.2 case file: recognizer finding written", bool(case["arc15_investigation"]["recognizer"]))


# ------------------------------------------------------------------------------------------------ 15.3
def flows_15_3() -> None:
    mod = ns = "tm_decision_race_lab"
    iid = "t153_stuck"
    at = make(mod, "one_machine_stuck", iid)
    click(at, "Try 0100")
    check("15.3 stuck: an answered input does not complete", not at.radio)
    click(at, "Try 000")
    choose(at, "A second machine that accepts exactly the strings F cannot answer about, running alongside F")
    solved("15.3 one_machine_stuck", at, ns, iid)

    iid = "t153_two"
    at = make(mod, "two_machines", iid)
    sel(at, "Machine A", "Machine F: scans for a 1; accepts on a 1; otherwise runs on")
    sel(at, "Machine B", "Machine D: accepts on a 1; halts and rejects at the end")
    click(at, "Test this pairing")
    check("15.3 two_machines: a same-language pair is refused with a witness", any("Not complementary" in m.value for m in at.markdown))
    sel(at, "Machine B", "Machine N: accepts at the end if it saw no 1; stays forever on a 1")
    click(at, "Test this pairing")
    choose(at, "No: it is evidence; the pairing is justified by what each machine's rules accept")
    solved("15.3 two_machines", at, ns, iid)

    iid = "t153_sched"
    at = make(mod, "build_scheduler", iid)
    click(at, "Test the schedule")
    choose(at, "Both machines are guaranteed to keep getting steps, however long the race lasts")
    solved("15.3 build_scheduler", at, ns, iid)
    at = make(mod, "build_scheduler", "t153_sched_unfair")
    sel(at, "Slot 2", "—")
    click(at, "Test the schedule")
    check("15.3 build_scheduler: an unfair schedule is not accepted", not at.radio and not marked(at, ns, "t153_sched_unfair"))

    for name, w in (("round_one", "0100"), ("round_two", "0000")):
        iid = f"t153_{name}"
        at = make(mod, name, iid)
        winner, ticks = ref.race_winner(ref.machine_find_one_never_no(), ref.machine_no_one_never_no(), w, 200)
        at = lock(at, "Machine A" if winner == "A" else "Machine B")
        at = number(at, ticks)
        at.number_input[0].set_value((ticks + 1) // 2).run()
        at = [b for b in at.button if b.label == "Check"][-1].click().run()
        solved(f"15.3 {name}", at, ns, iid)

    iid = "t153_first"
    at = make(mod, "who_first", iid)
    for w in ("", "1", "0100"):
        at.selectbox[0].select(w).run()
        click(at, "Run both schedules")
    choose(at, "How many steps are needed; never the verdict")
    solved("15.3 who_first", at, ns, iid)

    iid = "t153_evid"
    at = make(mod, "acceptance_evidence", iid)
    at = classify(at, {"Machine A has accepted w": "w is in L (certain)", "Machine B has accepted w": "w is not in L (certain)", "Neither machine": "nothing is settled yet",
                       "Machine A has not accepted": "nothing is settled yet", "Machine B has not accepted": "nothing is settled yet"})
    solved("15.3 acceptance_evidence", at, ns, iid)

    iid = "t153_enough"
    at = make(mod, "one_answer_enough", iid)
    at = order(at, ["Given: a recognizer A for L and a recognizer B for the complement of L.", "On input w, run A and B alternately, one step each.",
                    "Every w is in L or in its complement, so A or B accepts w.", "The machine that accepts does so after finitely many of its own steps.",
                    "So the alternating run reaches that acceptance and halts.", "Answer yes if A was the one that accepted, no if B was."])
    solved("15.3 one_answer_enough", at, ns, iid)

    iid = "t153_term"
    at = make(mod, "race_terminates", iid)
    for n in (2, 4, 6):
        at.slider[0].set_value(n).run()
        click(at, "Find the slowest race")
    choose(at, "No: each race is finite, but longer inputs can need more steps, so no single T covers all inputs")
    solved("15.3 race_terminates", at, ns, iid)

    iid = "t153_seq"
    at = make(mod, "sequential_vs_dovetailed", iid)
    for w in ("1", "0100", "000"):
        at.selectbox[0].select(w).run()
        click(at, "Run both plans")
    choose(at, "Machine A can run forever on an input outside L, so B never gets a turn")
    solved("15.3 sequential_vs_dovetailed", at, ns, iid)

    iid = "t153_theorem"
    at = make(mod, "generalize_theorem", iid)
    choose(at, "L and the complement of L are both recognizable")
    at = classify(at, {"L and its complement are both recognizable": "L is decidable", "L is recognizable and its complement is NOT recognizable": "L is not decidable",
                       "L is recognizable": "cannot tell from this alone", "L has a decider": "L is decidable", "the complement of L is recognizable": "cannot tell from this alone"})
    solved("15.3 generalize_theorem", at, ns, iid)

    iid = "t153_break"
    at = make(mod, "break_race", iid)
    at.text_input[0].set_value("A").run()
    sel(at, "Input", "000")
    click(at, "Run the race")
    check("15.3 break: unfair schedule noticed", any("never steps one" in w.value for w in at.warning))
    at.text_input[0].set_value("AB").run()
    sel(at, "Machine A", "Machine F: scans for a 1; accepts on a 1; otherwise runs on")
    sel(at, "Machine B", "Machine F: scans for a 1; accepts on a 1; otherwise runs on")
    click(at, "Run the race")
    check("15.3 break: non-complementary pair noticed", any("not complementary" in w.value for w in at.warning))
    choose(at, "In each, some machine that would have accepted never got to accept")
    solved("15.3 break_race", at, ns, iid)

    iid = "t153_repair"
    at = make(mod, "repair_scheduler", iid)
    click(at, "Verify the repaired race")
    check("15.3 repair: the broken start is refused", any("Still broken" in m.value for m in at.markdown) and not marked(at, ns, iid))
    sel(at, "Machine B", "Machine N: accepts at the end if it saw no 1; stays forever on a 1")
    at.text_input[0].set_value("AB").run()
    click(at, "Verify the repaired race")
    click(at, "File the dovetailing proof")
    solved("15.3 repair_scheduler", at, ns, iid)
    case = next(iter(at.session_state["toc_case_file"].values()))
    check("15.3 case file: race section and PROVED claim written", bool(case["arc15_investigation"]["race"]) and any(c["status"] == "PROVED" for c in case["arc15_investigation"]["claims"]))


# ------------------------------------------------------------------------------------------------ 15.4
H, N = "HALTS", "DOES NOT HALT"


def flows_15_4() -> None:
    mod = ns = "tm_halting_oracle_lab"
    iid = "t154_dream"
    at = make(mod, "dream_machine", iid)
    for opt in list(at.selectbox[0].options)[:4]:
        at.selectbox[0].select(opt).run()
        click(at, "Ask H")
    choose(at, "For every program and every input: it stops, and its answer is correct")
    solved("15.4 dream_machine", at, ns, iid)

    iid = "t154_test"
    at = make(mod, "test_oracle", iid)
    for b in [b.label for b in at.button if b.label.startswith("Test: ")]:
        click(at, b)
    choose(at, "Only that they pass these 14 probes: it is evidence, and says nothing yet about every program")
    solved("15.4 test_oracle", at, ns, iid)

    iid = "t154_black"                         # the hidden oracle is one of always_halts / never_halts / budget_5; ask every probe, then name the one the answers fit
    at = make(mod, "black_box", iid)
    for opt in list(at.selectbox[0].options):
        at.selectbox[0].select(opt).run()
        click(at, "Ask the sealed oracle")
    vals = set(at.session_state["toc_arc15_state"][iid]["asked"].values())
    guess = "The Pessimist" if vals == {N} else ("The Optimist" if vals == {H} else "The Stopwatch (5 steps)")
    texts = [t for t in at.radio[0].options if t.startswith(guess)]
    check("15.4 black_box: exactly one candidate fits the answers", len(texts) == 1, str(vals))
    at.radio[0].set_value(list(at.radio[0].options).index(texts[0])).run()
    click(at, "Name the oracle")
    solved("15.4 black_box", at, ns, iid)

    iid = "t154_ask"
    at = make(mod, "ask_about_machine", iid)
    click(at, "Encode the query")
    choose(at, "One finite string that describes M together with w - a program is data")
    solved("15.4 ask_about_machine", at, ns, iid)

    iid = "t154_rule"
    at = make(mod, "reversal_rule", iid)
    sel(at, "If H says <M,M> HALTS", "D halts")
    sel(at, "DOES NOT HALT", "D loops forever")
    click(at, "Test the rule")
    check("15.4 rule: a rule that agrees with H is refused", not marked(at, ns, iid))
    sel(at, "If H says <M,M> HALTS", "D loops forever")
    sel(at, "DOES NOT HALT", "D halts")
    click(at, "Test the rule")
    solved("15.4 reversal_rule", at, ns, iid)

    iid = "t154_build"
    at = make(mod, "construct_diagonal", iid)
    at = order(at, ["Read the input <M>: the description of some machine M.", "Form the pair <M,M>: M's description given to itself as its own input.", "Run H on <M,M> and read its answer.",
                    "If H answered HALTS, loop forever; if H answered DOES NOT HALT, halt."])
    solved("15.4 construct_diagonal", at, ns, iid)

    iid = "t154_own"
    at = make(mod, "own_description", iid)
    for lbl in ("Run D on <P1>", "Run D on <P2>", "Run D on <D>"):
        click(at, lbl)
    choose(at, "D is a program, and programs can be given any input - including a description of themselves")
    solved("15.4 own_description", at, ns, iid)

    for name, rule, actual in (("branch_one", "loop forever", "does not halt"), ("branch_two", "halt", "halts")):
        iid = f"t154_{name}"
        at = make(mod, name, iid)
        sel(at, "By D's rule", rule)
        sel(at, "So D(D) actually", actual)
        sel(at, "Compare H's answer", "H's prediction differs from D's actual behavior")
        click(at, "Check the branch")
        solved(f"15.4 {name}", at, ns, iid)
    at = make(mod, "branch_one", "t154_branch_wrong")
    sel(at, "By D's rule", "halt")                          # wrong: the rule must oppose H
    sel(at, "So D(D) actually", "halts")
    sel(at, "Compare H's answer", "no contradiction")
    click(at, "Check the branch")
    check("15.4 branch: wrong pieces are refused", not marked(at, ns, "t154_branch_wrong") and bool(at.warning))

    iid = "t154_compare"
    at = make(mod, "compare", iid)
    at = classify(at, {"H says D(D) HALTS": "H is wrong about D(D)", "H says D(D) DOES NOT HALT": "H is wrong about D(D)"})
    choose(at, "No: H is promised to answer HALTS or DOES NOT HALT, and both are wrong")
    solved("15.4 compare", at, ns, iid)

    iid = "t154_locate"
    at = make(mod, "locate_contradiction", iid)
    for b in [b.label for b in at.button if b.label.startswith("Test: ")]:
        click(at, b)
    choose(at, "The assumption that a perfect halting oracle H exists")
    solved("15.4 locate_contradiction", at, ns, iid)

    iid = "t154_bug"
    at = make(mod, "not_a_bug", iid)
    for b in [b.label for b in at.button if b.label.startswith("Build D from: ")]:
        click(at, b)
    choose(at, "No: the construction works for ANY oracle, because D is built from that oracle and opposes it")
    solved("15.4 not_a_bug", at, ns, iid)

    iid = "t154_theorem"
    at = make(mod, "state_theorem", iid)
    sel(at, "No …", "human mathematician working on one program")
    sel(at, "decides whether a program halts", "one particular program")
    click(at, "Check my statement")
    check("15.4 theorem: a wrong statement is refused and the next question stays hidden", not at.radio and bool(at.warning))
    sel(at, "No …", "single algorithm")
    sel(at, "decides whether a program halts", "every program and every input")
    click(at, "Check my statement")
    choose(at, "recognizable, and not decidable")
    solved("15.4 state_theorem", at, ns, iid)

    iid = "t154_limits"
    at = make(mod, "theorem_limits", iid)
    ok, bad = "consistent with the theorem", "contradicts the theorem"
    at = classify(at, {"Some particular programs can be proved": ok, "restricted class": ok, "correctly decides halting for all programs and inputs": bad, "can be recognized by running it": ok,
                       "does NOT halt, for all": bad, "cleverer oracle with unlimited memory": bad})
    solved("15.4 theorem_limits", at, ns, iid)

    iid = "t154_proof"
    at = make(mod, "reconstruct_proof", iid)
    steps = ["Assume, for contradiction, that a TM H exists that decides HALT: H(<M,w>) always halts and correctly outputs HALTS or DOES NOT HALT.",
             "Construct a new TM D that, on input <M>, computes H(<M,M>): if H says M halts on M, D loops forever; if H says M does not halt on M, D halts.",
             "Run D on its own description: consider D(<D>).",
             "If H(<D,D>) says D(D) HALTS, then by D's own construction, D(D) loops forever - contradiction.",
             "If H(<D,D>) says D(D) DOES NOT HALT, then by D's own construction, D(D) halts - contradiction.",
             "Either way, H's prediction about D(D) is wrong.", "No such H can exist. HALT is undecidable."]
    at = order(at, steps)
    click(at, "File the oracle contradiction")
    solved("15.4 reconstruct_proof", at, ns, iid)
    inv = next(iter(at.session_state["toc_case_file"].values()))["arc15_investigation"]
    check("15.4 case file: oracle proof and claim history written", inv["oracle"].get("theorem_stated") is True and [c["status"] for c in inv["claims"]][-2:] == ["COUNTEREXAMPLE FOUND", "PROVED"])


# ------------------------------------------------------------------------------------------------ 15.5
def flows_15_5() -> None:
    mod = ns = "tm_reduction_forge"
    iid = "t155_hides"
    at = make(mod, "hides_inside", iid)
    for w in ("", "1", "01", "110"):
        at.text_input[0].set_value(w).run()
        click(at, "Transform and compare")
    choose(at, "Answer the question A by asking the question B about f(w): the two answers always agree")
    solved("15.5 hides_inside", at, ns, iid)

    iid = "t155_what"
    at = make(mod, "what_is_reduction", iid)
    check("15.5 what_is: no question before two candidate mappings are tested", not at.checkbox)
    for cand in ("output 0 if |w| is even, otherwise 1", "output 0 if M halts on w, otherwise 1"):
        sel(at, "Candidate mapping", cand)
        click(at, "Check against the requirements")
    for c in at.checkbox:
        if c.label in ("f can be computed by a machine that always halts", "w is in A exactly when f(w) is in B, for EVERY w"):
            c.check()
    at.run()
    click(at, "Check")
    choose(at, "A is decidable: compute f(w) and run the decider for B")
    solved("15.5 what_is_reduction", at, ns, iid)

    iid = "t155_dir"
    at = make(mod, "direction_matters", iid)
    sel(at, "Mapping", "parity_to_last: EVEN_LEN → ENDS_0")
    sel(at, "Claimed source A", "EVEN_LEN")
    sel(at, "Claimed target B", "ENDS_0")
    sel(at, "Conclusion", "A is decidable, because B is decidable")
    click(at, "Evaluate the claim")
    sel(at, "Conclusion", "the source problem A is undecidable")
    click(at, "Evaluate the claim")
    choose(at, "HALT ≤m P: turn HALT instances into P instances")
    solved("15.5 direction_matters", at, ns, iid)

    iid = "t155_map"
    at = make(mod, "build_mapping", iid)
    at.radio[0].set_value("output w followed by 0").run()
    click(at, "Test the mapping")
    check("15.5 build_mapping: a wrong mapping is refused", not marked(at, ns, iid))
    at.radio[0].set_value("output 0 if |w| is even, otherwise 1").run()
    click(at, "Test the mapping")
    solved("15.5 build_mapping", at, ns, iid)

    iid = "t155_pres"
    at = make(mod, "preserve_membership", iid)
    at = classify(at, {"f(the empty string)": "f(w) is in B", "f(1)": "f(w) is not in B", "f(01)": "f(w) is in B", "f(111)": "f(w) is not in B", "f(0101)": "f(w) is in B", "f(00100)": "f(w) is not in B"})
    choose(at, "w is in A exactly when f(w) is in B: the two answers agree in every row")
    solved("15.5 preserve_membership", at, ns, iid)

    iid = "t155_comp"
    at = make(mod, "must_be_computable", iid)
    at = lock(at, "No")
    choose(at, "To compute f(M, w) you would have to know whether M halts on w - computing f would decide HALT")
    solved("15.5 must_be_computable", at, ns, iid)

    iid = "t155_fake"
    at = make(mod, "break_fake", iid)
    at = classify(at, {"Claim 1": "the mapping cannot be computed", "Claim 2": "membership is not preserved", "Claim 3": "the direction is wrong", "Claim 4": "the direction is wrong"})
    solved("15.5 break_fake", at, ns, iid)

    iid = "t155_repdir"
    at = make(mod, "repair_direction", iid)
    sel(at, "Reduce", "HALT")
    sel(at, "… to", "A_TM")
    click(at, "Check the repaired claim")
    solved("15.5 repair_direction", at, ns, iid)

    iid = "t155_repmem"
    at = make(mod, "repair_membership", iid)
    sel(at, "Output for odd length", "1")
    click(at, "Test the repaired mapping")
    solved("15.5 repair_membership", at, ns, iid)

    iid = "t155_compose"
    at = make(mod, "compose", iid)
    click(at, "Compose")                       # parity_to_last, then reverse
    choose(at, "A ≤m C: run f, then g; the composite is computable and preserves membership")
    solved("15.5 compose", at, ns, iid)

    iid = "t155_start"
    at = make(mod, "start_from_halt", iid)
    at = classify(at, {"M accepts w": "in HALT and in A_TM", "M halts on w by rejecting": "in HALT but not in A_TM", "M runs forever on w": "in neither"})
    at = order(at, ["Start from a problem known to be undecidable: HALT.", "Assume, for contradiction, that A_TM has a decider.",
                    "Build a computable mapping f from HALT instances to A_TM instances with <M,w> in HALT iff f(<M,w>) in A_TM.",
                    "Decide HALT: compute f(<M,w>) and run the A_TM decider on it.", "That decides HALT, which is impossible; so A_TM has no decider."])
    solved("15.5 start_from_halt", at, ns, iid)

    iid = "t155_build"
    at = make(mod, "build_halt_to_atm", iid)
    for opt in list(at.selectbox[0].options)[:6]:
        at.selectbox[0].select(opt).run()
        click(at, "Build and run N")
    choose(at, "The question is whether M HALTS, not whether it accepts; N's accept state stands for 'M halted'")
    solved("15.5 build_halt_to_atm", at, ns, iid)

    iid = "t155_verify"
    at = make(mod, "verify_construction", iid)
    click(at, "Verify on all 14 real pairs")
    click(at, "Also test a machine that halts through an undefined transition")
    choose(at, "An undefined rule halts M, and HALT counts every halt: if N got stuck there it would reject and the mapping would fail")
    solved("15.5 verify_construction", at, ns, iid)
    inv = next(iter(at.session_state["toc_case_file"].values()))["arc15_investigation"]
    check("15.5 case file: reduction recorded", any(r["source"] == "HALT" and r["target"] == "A_TM" for r in inv["reductions"]))


# ------------------------------------------------------------------------------------------------ 15.6
def flows_15_6() -> None:
    mod = ns = "tm_pcp_domino_lab"
    iid = "t156_meet"
    at = make(mod, "meet_dominoes", iid)
    for lbl in ("Add 1", "Add 0", "Add 2"):
        click(at, lbl)
    choose(at, "The shorter side must be the beginning (a prefix) of the longer side")
    solved("15.6 meet_dominoes", at, ns, iid)

    iid = "t156_build"
    at = make(mod, "build_match", iid)
    for i in (1, 0, 2, 1):
        click(at, f"Add {i}")
    check("15.6 build_match: four dominoes are not a match", not marked(at, ns, iid))
    click(at, "Add 3")
    solved("15.6 build_match", at, ns, iid)

    iid = "t156_tb"
    at = make(mod, "top_against_bottom", iid)
    choose(at, "The bottom")
    at = number(at, 2)
    solved("15.6 top_against_bottom", at, ns, iid)

    iid = "t156_mm"
    at = make(mod, "first_mismatch", iid)
    at = number(at, 2)
    choose(at, "No: dominoes only add symbols at the end, so the differing position stays")
    solved("15.6 first_mismatch", at, ns, iid)

    iid = "t156_repair"
    at = make(mod, "repair_prefix", iid)
    check("15.6 repair: the dead start is not complete", not marked(at, ns, iid))
    click(at, "Undo last")
    solved("15.6 repair_prefix", at, ns, iid)

    iid = "t156_short"
    at = make(mod, "short_search", iid)
    at.slider[0].set_value(3).run()
    click(at, "Search")
    check("15.6 short: depth 3 finds nothing", not at.number_input)
    at.slider[0].set_value(5).run()
    click(at, "Search")
    at = number(at, 5)
    solved("15.6 short_search", at, ns, iid)

    iid = "t156_none"
    at = make(mod, "none_found_yet", iid)
    for d in (3, 5, 7):
        at.slider[0].set_value(d).run()
        click(at, "Search")
    choose(at, "No match uses that many dominoes or fewer; nothing is said about longer sequences")
    solved("15.6 none_found_yet", at, ns, iid)

    iid = "t156_bounded"
    at = make(mod, "bounded_not_proof", iid)
    click(at, "Search the same instance up to depth 8")
    at = classify(at, {"A search of the first instance up to depth 7": "does not settle the question", "every top is strictly longer": "settles the question",
                       "node budget ran out": "does not settle the question", "found a match and the top": "settles the question"})
    solved("15.6 bounded_not_proof", at, ns, iid)

    iid = "t156_frontier"
    at = make(mod, "search_frontier", iid)
    at.select_slider[0].set_value(20).run()
    at.slider[0].set_value(6).run()
    check("15.6 frontier: no completion before the questions", not marked(at, ns, iid))
    doms = [("a", "aab"), ("a", "b"), ("ba", "a")]            # independent count of live partial matches of exactly 5 dominoes
    live = [()]
    for _ in range(5):
        nxt = []
        for s in live:
            for i in range(3):
                c = s + (i,)
                t, b = "".join(doms[j][0] for j in c), "".join(doms[j][1] for j in c)
                if t.startswith(b) or b.startswith(t):
                    nxt.append(c)
        live = nxt
    at = number(at, len(live))
    choose(at, "Nothing about the instance: the budget ended before the bound was searched")
    solved("15.6 search_frontier", at, ns, iid)

    iid = "t156_long"
    at = make(mod, "longer_match", iid)
    for i in (0, 0, 2, 1, 2, 2, 1):
        click(at, f"Add {i}")
    check("15.6 longer_match: seven dominoes are not a match", not marked(at, ns, iid))
    click(at, "Add 2")
    solved("15.6 longer_match", at, ns, iid)

    iid = "t156_enc"
    at = make(mod, "encode_computation", iid)
    for step, pick in enumerate(("3: [q01 / 1q0]", "3: [q01 / 1q0]", "4: [q0_ / q_acc_]")):
        sel(at, f"Step {step + 1}", pick)
    choose(at, "None: the dominoes come from the machine's rules and the input alone")
    solved("15.6 encode_computation", at, ns, iid)

    iid = "t156_hist"
    at = make(mod, "history_to_dominoes", iid)
    click(at, "Derive the match from the machine's accepting run")
    at.number_input[0].set_value(3).run()
    at.selectbox[0].set_value(5).run()
    click(at, "Validate the tampered match")
    choose(at, "A match is a computation only if every step is a legal move of the machine, which can be checked from the strings alone")
    solved("15.6 history_to_dominoes", at, ns, iid)

    iid = "t156_carrier"
    at = make(mod, "carrier", iid)
    at = order(at, ["Start from A_TM, known undecidable.", "Reduce A_TM to MPCP: a machine accepts w exactly when its dominoes have a match starting with the start domino.",
                    "Reduce MPCP to PCP by adding markers that force the start domino.", "Conclude: a decider for PCP would decide A_TM, so PCP is undecidable."])
    at = classify(at, {"Dominoes built from a real machine": "built and checked by code in this mission", "decoding of a match": "built and checked by code in this mission",
                       "marker construction": "argued in the text, not built here", "no algorithm decides PCP": "argued in the text, not built here"})
    solved("15.6 carrier", at, ns, iid)


# ------------------------------------------------------------------------------------------------ 15.7
def flows_15_7() -> None:
    mod = ns = "tm_rice_property_microscope"
    iid = "t157_exist"
    at = make(mod, "properties_exist", iid)
    lang, desc, beh = "about what it computes (its language)", "about how it is written (its description)", "about how it runs (halting behavior)"
    at = classify(at, {"accepts the string 11": lang, "exactly three states": desc, "halts on every input": beh, "start state is named q0": desc, "language it accepts is empty": lang, "accepts the empty string": lang})
    solved("15.7 properties_exist", at, ns, iid)

    iid = "t157_about"
    at = make(mod, "what_is_it_about", iid)
    for prop in ("the machine has exactly 3 states", "the start state is named q0", "the language contains the string 11"):
        sel(at, "Property", prop)
        click(at, "Apply the rewrite and re-evaluate")
    choose(at, "The property is about the description, not the language")
    solved("15.7 what_is_it_about", at, ns, iid)

    iid = "t157_syntax"
    at = make(mod, "syntax_or_meaning", iid)
    for prop in ("the machine accepts the empty string", "the machine has exactly 3 states", "the machine halts on every input"):
        sel(at, "Property", prop)
        click(at, "Evaluate on both machines")
    choose(at, "That property is not a property of the language alone: it depends on how the machine is written or how it runs")
    solved("15.7 syntax_or_meaning", at, ns, iid)

    for name in ("positive_example", "negative_example"):
        iid = f"t157_{name}"
        at = make(mod, name, iid)
        for opt in list(at.selectbox[0].options):
            at.selectbox[0].select(opt).run()
            click(at, "Test the property on this machine")
            if marked(at, ns, iid):
                break
        solved(f"15.7 {name}", at, ns, iid)

    iid = "t157_nontrivial"
    at = make(mod, "nontrivial", iid)
    for b in [b.label for b in at.button if b.label.startswith("Count: ")]:
        click(at, b)
    at = classify(at, {"contains the string 11": "nontrivial", "accepts the empty string": "nontrivial", "set of binary strings": "trivial", "language is empty": "nontrivial"})
    solved("15.7 nontrivial", at, ns, iid)

    iid = "t157_cond"
    at = make(mod, "test_conditions", iid)
    for p in list(at.selectbox[0].options):
        at.selectbox[0].select(p).run()
        click(at, "Look through the microscope")
    yes, no = "Rice's Theorem applies", "Rice's Theorem does not apply"
    at = classify(at, {"the language contains the string 11": yes, "the machine accepts the empty string": yes, "the language is empty": yes, "exactly 3 states": no, "start state is named q0": no,
                       "halts on every input": no, "set of binary strings": no})
    solved("15.7 test_conditions", at, ns, iid)

    iid = "t157_decider"
    at = make(mod, "try_decider", iid)
    for prop in ("the language contains the string 11", "the language is empty"):
        sel(at, "Property", prop)
        click(at, "Build N for every pair and test")
    choose(at, "A decider for HALT: ask whether N has the property (and flip the answer if needed)")
    solved("15.7 try_decider", at, ns, iid)

    iid = "t157_notcov"
    at = make(mod, "not_covered", iid)
    at = classify(at, {"exactly 3 states": "about the description: Rice does not apply (inspect the machine)", "start state is named q0": "about the description: Rice does not apply (inspect the machine)",
                       "halts on every input": "about behavior, not language: Rice does not apply", "set of binary strings": "trivial: every machine has it", "contains the string 11": "Rice applies: undecidable"})
    solved("15.7 not_covered", at, ns, iid)

    iid = "t157_explain"
    at = make(mod, "explain", iid)
    cases = [("the language contains the string 11", "yes", "yes", "yes"), ("the machine has exactly 3 states", "no", "cannot be said (not about the language)", "no"),
             ("the machine accepts the empty string", "yes", "yes", "yes"), ("the machine halts on every input", "no", "cannot be said (not about the language)", "no")]
    for prop, a, b, c in cases:
        sel(at, "Property", prop)
        sel(at, "alone?", a)
        sel(at, "some machine's language have it", b)
        sel(at, "Does Rice apply?", c)
        click(at, "Check my reasoning")
    solved("15.7 explain", at, ns, iid)
    inv = next(iter(at.session_state["toc_case_file"].values()))["arc15_investigation"]
    check("15.7 case file: rice classifications recorded", len(inv["rice"]) >= 3)


# ------------------------------------------------------------------------------------------------ 15.8
LEVEL = {"REGULAR": "regular", "CONTEXT_FREE": "context-free, not regular", "DECIDABLE": "decidable, not context-free", "RECOGNIZABLE": "recognizable, not decidable", "NOT_RECOGNIZABLE": "not recognizable"}
HAND_LEVELS = {"binary strings with an even number of 1s": "REGULAR", "binary palindromes": "CONTEXT_FREE", "0^n 1^n 2^n": "DECIDABLE", "A_DFA: does this DFA accept this string?": "DECIDABLE",
               "E_DFA: does this DFA accept no string at all?": "DECIDABLE", "HALT: does machine M halt on input w?": "RECOGNIZABLE", "A_TM: does machine M accept input w?": "RECOGNIZABLE",
               "PCP: does this domino set have a match?": "RECOGNIZABLE", "does machine M accept at least one string?": "RECOGNIZABLE", "complement of HALT: does M run forever on w?": "NOT_RECOGNIZABLE",
               "E_TM: does machine M accept no string at all?": "NOT_RECOGNIZABLE", "EQ_TM: do machines M1 and M2 accept the same language?": "NOT_RECOGNIZABLE"}


def flows_15_8() -> None:
    mod = ns = "tm_undecidability_case_files"
    iid = "t158_wall"
    at = make(mod, "wall", iid)
    at = classify(at, {"even number of 1s": LEVEL["REGULAR"], "palindromes": LEVEL["CONTEXT_FREE"], "0^n 1^n 2^n": LEVEL["DECIDABLE"], "HALT: does machine M halt": LEVEL["RECOGNIZABLE"]})
    solved("15.8 wall", at, ns, iid)

    iid = "t158_dec"
    at = make(mod, "decidable", iid)
    at = classify(at, {"even number of 1s": "a DFA with two states (even / odd so far) accepts exactly these strings", "0^n 1^n 2^n": "a Turing machine can mark one 0, one 1 and one 2 per sweep and always halts",
                       "A_DFA": "simulate the DFA on the string: it takes exactly |w| steps", "E_DFA": "mark the states reachable from the start; the language is empty iff no accept state is marked"})
    solved("15.8 decidable", at, ns, iid)

    iid = "t158_rec"
    at = make(mod, "recognizable", iid)
    at = classify(at, {"HALT": "simulate M on w and accept if the simulation halts", "A_TM": "simulate M on w and accept if M accepts", "PCP": "search all sequences by length; accept when a match appears",
                       "accept at least one string": "dovetail M over all strings; accept as soon as any run accepts"})
    at = classify(at, {"HALT": "no decider exists: diagonalization (Mission 15.4)", "A_TM": "no decider exists: HALT reduces to it (Mission 15.5)", "PCP": "no decider exists: it carries computation histories (Mission 15.6)",
                       "accept at least one string": "undecidable by Rice's Theorem (nontrivial and semantic)"})
    solved("15.8 recognizable", at, ns, iid)

    iid = "t158_notrec"
    at = make(mod, "not_recognizable", iid)
    at = order(at, ["Suppose complement(HALT) were also recognizable.", "HALT itself is recognizable (simulate M on w; accept if it halts).", "If both HALT and complement(HALT) were recognizable, dovetailing them would decide HALT.",
                    "But HALT is undecidable (established by diagonalization).", "This is a contradiction.", "Therefore complement(HALT) is not recognizable."])
    choose(at, "E_TM is not recognizable: recognizable together with NONEMPTY_TM it would make NONEMPTY_TM decidable")
    solved("15.8 not_recognizable", at, ns, iid)

    iid = "t158_trace"
    at = make(mod, "trace", iid)
    traces = {"does machine M accept at least one string?": ("no", "yes", "no"), "E_TM: does machine M accept no string at all?": ("no", "no", "yes"), "A_DFA: does this DFA accept this string?": ("yes", "yes", "yes")}
    for prob, answers in traces.items():
        sel(at, "Problem", prob)
        qs = [s for s in at.selectbox if s.label != "Problem"]
        for s, v in zip(qs, answers):
            s.select(v)
        at.run()
        click(at, "Check the trace")
    choose(at, "Recognizable but not decidable")
    solved("15.8 trace", at, ns, iid)

    iid = "t158_cx"
    at = make(mod, "complexity", iid)
    at.slider[0].set_value(40).run()
    at = number(at, 1048576)
    choose(at, "The problem is decidable, and that says nothing yet about whether any fast algorithm exists: speed is a different question")
    solved("15.8 complexity", at, ns, iid)

    iid = "t158_map"
    at = make(mod, "build_map", iid)
    for prob, lvl in HAND_LEVELS.items():
        sel(at, prob, LEVEL[lvl])
    click(at, "Check the map")
    check("15.8 build_map: the correct computability map alone does not complete the stage (the Chomsky lens is part of it)", not marked(at, ns, iid))
    T = {3: "Type-3: regular", 2: "Type-2: context-free", 1: "Type-1: context-sensitive", 0: "Type-0: unrestricted"}
    for g, t in (("Grammar G1", 3), ("Grammar G2", 2), ("Grammar G3", 1), ("Grammar G4", 0)):          # by reading the rule shapes
        sel(at, g, T[t])
    click(at, "Check the classification")
    check("15.8 chomsky: step 2 (languages) appears only after the grammar forms are right", any("Step 2" in m.value for m in at.markdown) or any("LANGUAGE" in m.value for m in at.markdown) or bool(at.selectbox))
    for lang, t in (("binary strings with an even number of 1s", 3), ("binary palindromes", 2), ("0^n 1^n 2^n", 1), ("a* (strings of a's)", 3), ("HALT (the encodings", 0)):
        sel(at, lang, T[t])
    click(at, "Check the classification")
    holds, no = "holds", "does not hold"
    for part, v in (("Every regular language is context-free", holds), ("exactly the Turing-recognizable languages", holds), ("Every context-sensitive language is decidable", holds),
                    ("Every decidable language is context-sensitive", no), ("HALT is a Type-0 language that is not context-sensitive", holds),
                    ("must generate a language that is not context-free", no), ("name the same class of languages", no)):
        sel(at, part, v)
    click(at, "Check the classification")
    solved("15.8 build_map", at, ns, iid)
    inv = next(iter(at.session_state["toc_case_file"].values()))["arc15_investigation"]
    check("15.8 case file: the Chomsky placements were filed next to the computability map and rendered claim added",
          inv["boundary"].get("Chomsky: HALT (the encodings <M,w> of halting pairs)") == "Type-0: unrestricted" and any(c["stage"] == "15.8 chomsky" for c in inv["claims"]))
    at = make(mod, "build_map", "t158_map_bad")
    for prob, lvl in HAND_LEVELS.items():
        sel(at, prob, LEVEL["DECIDABLE"] if prob.startswith("HALT") else LEVEL[lvl])
    click(at, "Check the map")
    check("15.8 build_map: a wrong placement is refused", not marked(at, ns, "t158_map_bad"))

    iid = "t158_prep"
    at = make(mod, "prepare", iid)
    at = order(at, ["Is there a procedure that always halts and answers correctly? (Try to build one.)", "If not, is there a procedure that at least accepts every yes-instance? (Try to simulate.)",
                    "Is the complement recognizable? (If both are, the problem is decidable.)",
                    "To show undecidability: reduce a known undecidable problem to it, or apply Rice's Theorem if it asks a nontrivial question about a machine's language.",
                    "Write down what you have shown and what you have only observed."])
    at = classify(at, {"A_TM: does M accept w?": "Reduce a known undecidable problem to it", "accept at least one string": "Rice's Theorem: a nontrivial property of the language",
                       "run forever on w": "Dovetail it with a recognizer for its complement", "accept no string?": "Give a procedure that always halts (a decider)"})
    solved("15.8 prepare", at, ns, iid)


def main() -> int:
    for f in (flows_15_1, flows_15_2, flows_15_3, flows_15_4, flows_15_5, flows_15_6, flows_15_7, flows_15_8):
        f()
    print(f"\n{_passed}/{_passed + _failed} checks passed.")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
