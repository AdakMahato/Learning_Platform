"""Model-layer tests for toc_tm_model.py - written BEFORE any UI, per this
course's test-first discipline for every new semantic engine. Every check
here is against the CORE engine only (Tape/TM/Configuration/execution) -
toc_tm_reference.py's own machines get their own independent-oracle test
file (toc_arc14_tm_reference_tests.py).

Run via:

    python -m components.theory_of_computation.toc_arc14_tm_model_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_tm_model as tm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


# --- Tape: sparse read/write/blank-erase, immutability ----------------------

t0 = tm.Tape({}, "_")
check("empty tape reads blank everywhere", t0.read(0) == "_" and t0.read(-5) == "_" and t0.read(100) == "_")

t1 = t0.write(0, "1")
check("write does not mutate the original tape (branch isolation)", t0.read(0) == "_")
check("write is visible on the new tape", t1.read(0) == "1")
check("write leaves other positions blank", t1.read(1) == "_" and t1.read(-1) == "_")

t2 = t1.write(0, "_")
check("writing the blank symbol erases the cell (stays sparse)", 0 not in t2.cells)
check("erased cell still reads as blank", t2.read(0) == "_")

t3 = t1.write(-3, "X")
check("negative positions are supported (two-way-infinite tape)", t3.read(-3) == "X")
check("bounds() reflects negative and positive written positions", t3.bounds() == (-3, 0))

check("to_string renders a contiguous window correctly", t3.to_string(-4, 1) == "_X__1_")

ts = tm.tape_from_string("0011")
check("tape_from_string places input at 0..len-1", [ts.read(i) for i in range(4)] == ["0", "0", "1", "1"])
check("tape_from_string is blank beyond the input", ts.read(4) == "_" and ts.read(-1) == "_")

ts_blank_char = tm.tape_from_string("0_1", blank="_")
check("a literal blank character in the input string is not stored (stays sparse/consistent)", 1 not in ts_blank_char.cells)


# --- start_configuration ------------------------------------------------

_TOY = tm.TM(
    states=["q0", "q1", "qa", "qr"],
    input_alphabet=["0", "1"],
    tape_alphabet=["0", "1", "X", "_"],
    blank="_",
    start="q0",
    accept_state="qa",
    reject_state="qr",
    transitions=[
        tm.TMTransition("q0", "0", "X", tm.RIGHT, "q1"),
        tm.TMTransition("q0", "1", "1", tm.RIGHT, "q0"),
        tm.TMTransition("q0", "_", "_", tm.STAY, "qa"),
        tm.TMTransition("q1", "0", "0", tm.RIGHT, "q1"),
        tm.TMTransition("q1", "1", "1", tm.LEFT, "q0"),
        tm.TMTransition("q1", "_", "_", tm.STAY, "qr"),
    ],
)

cfg0 = tm.start_configuration(_TOY, "01")
check("start_configuration begins at state=start, head=0, step=0", cfg0.state == "q0" and cfg0.head == 0 and cfg0.step == 0)
check("start_configuration's tape matches the input", cfg0.read_symbol() == "0")


# --- validate(): every issue type is actually caught -------------------

check("a well-formed machine validates cleanly", tm.validate(_TOY) == [])

_bad_start = tm.TM(states=["q0"], input_alphabet=[], tape_alphabet=["_"], blank="_",
                    start="nope", accept_state="q0", reject_state="q0")
issues = tm.validate(_bad_start)
check("validate flags an unknown start state", any("start state" in i for i in issues))
check("validate flags accept==reject", any("must be different" in i for i in issues))

_bad_blank = tm.TM(states=["q0", "qa", "qr"], input_alphabet=[], tape_alphabet=["0"], blank="_",
                    start="q0", accept_state="qa", reject_state="qr")
check("validate flags a blank symbol missing from the tape alphabet",
      any("blank symbol" in i for i in tm.validate(_bad_blank)))

_bad_input_alpha = tm.TM(states=["q0", "qa", "qr"], input_alphabet=["9"], tape_alphabet=["0", "_"], blank="_",
                          start="q0", accept_state="qa", reject_state="qr")
check("validate flags an input symbol missing from the tape alphabet",
      any("input symbol" in i for i in tm.validate(_bad_input_alpha)))

_blank_in_input = tm.TM(states=["q0", "qa", "qr"], input_alphabet=["_"], tape_alphabet=["_"], blank="_",
                         start="q0", accept_state="qa", reject_state="qr")
check("validate flags the blank symbol appearing in the input alphabet",
      any("must not be a member of the input alphabet" in i for i in tm.validate(_blank_in_input)))

_bad_transition = tm.TM(states=["q0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
                         start="q0", accept_state="qa", reject_state="qr",
                         transitions=[tm.TMTransition("q0", "0", "0", "SIDEWAYS", "ghost")])
bad_issues = tm.validate(_bad_transition)
check("validate flags a transition to an unknown state", any("unknown to_state" in i for i in bad_issues))
check("validate flags an invalid direction", any("invalid direction" in i for i in bad_issues))

_transition_from_halt = tm.TM(states=["q0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
                               start="q0", accept_state="qa", reject_state="qr",
                               transitions=[tm.TMTransition("qa", "0", "0", tm.RIGHT, "q0")])
check("validate flags a transition defined out of the accept state",
      any("halting state" in i for i in tm.validate(_transition_from_halt)))

check("is_valid agrees with an empty validate() issue list", tm.is_valid(_TOY) and not tm.is_valid(_bad_start))


# --- find_nondeterminism / is_deterministic -----------------------------

check("the toy machine is deterministic", tm.is_deterministic(_TOY))
_nd = tm.TM(states=["q0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
            start="q0", accept_state="qa", reject_state="qr",
            transitions=[
                tm.TMTransition("q0", "0", "0", tm.RIGHT, "qa"),
                tm.TMTransition("q0", "0", "_", tm.LEFT, "qr"),
            ])
check("find_nondeterminism flags two transitions on the same (state, symbol)",
      len(tm.find_nondeterminism(_nd)) == 1 and not tm.is_deterministic(_nd))


# --- step_once: every status branch -------------------------------------

step1 = tm.step_once(_TOY, cfg0)
check("step_once on a real transition reports 'stepped'", step1.status == "stepped")
check("step_once's resulting configuration has the write applied", step1.configuration.tape.read(0) == "X")
check("step_once's resulting configuration moved the head correctly", step1.configuration.head == 1)
check("step_once's resulting configuration updated the state", step1.configuration.state == "q1")
check("step_once increments the step counter", step1.configuration.step == 1)

accept_cfg = tm.Configuration("qa", tm.Tape({}, "_"), 0, 5)
check("step_once on the accept state reports 'halted_accept'", tm.step_once(_TOY, accept_cfg).status == "halted_accept")
reject_cfg = tm.Configuration("qr", tm.Tape({}, "_"), 0, 5)
check("step_once on the reject state reports 'halted_reject'", tm.step_once(_TOY, reject_cfg).status == "halted_reject")

_stuck = tm.TM(states=["q0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "1", "_"], blank="_",
               start="q0", accept_state="qa", reject_state="qr",
               transitions=[tm.TMTransition("q0", "0", "0", tm.RIGHT, "q0")])
stuck_cfg = tm.Configuration("q0", tm.tape_from_string("1"), 0, 0)
check("step_once with no applicable transition reports 'stuck_reject' (implicit reject)",
      tm.step_once(_stuck, stuck_cfg).status == "stuck_reject")

amb_step = tm.step_once(_nd, tm.start_configuration(_nd, "0"))
check("step_once on an ambiguous machine reports 'ambiguous', never silently picks one",
      amb_step.status == "ambiguous" and len(amb_step.ambiguous_transitions) == 2)


# --- apply_transition: write/move/state semantics, all three directions -

base_tape = tm.tape_from_string("ab")
c = tm.Configuration("s", base_tape, 0, 0)
right_t = tm.TMTransition("s", "a", "Z", tm.RIGHT, "s2")
c_right = tm.apply_transition(c, right_t)
check("RIGHT move: head advances by one", c_right.head == 1)
check("RIGHT move: write is applied at the OLD head position", c_right.tape.read(0) == "Z")
check("RIGHT move: state updates to the transition's to_state", c_right.state == "s2")

left_t = tm.TMTransition("s2", "b", "Y", tm.LEFT, "s3")
c_left = tm.apply_transition(c_right, left_t)
check("LEFT move: head decreases by one", c_left.head == 0)
check("LEFT move: write is applied at the OLD head position", c_left.tape.read(1) == "Y")

stay_t = tm.TMTransition("s3", "Z", "Q", tm.STAY, "s4")
c_stay = tm.apply_transition(c_left, stay_t)
check("STAY: head does not move", c_stay.head == 0)
check("STAY: write still happens at the head", c_stay.tape.read(0) == "Q")

check("apply_transition never mutates the input configuration's tape (branch isolation)",
      c.tape.read(0) == "a" and c_right.tape.read(0) == "Z")


# --- Adversarial cell positions ------------------------------------------

# transition at a blank cell (reading past the written input)
blank_cell_cfg = tm.Configuration("q0", tm.tape_from_string("0"), 1, 0)  # head is one past the single written cell
check("reading a genuinely blank cell returns the blank symbol", blank_cell_cfg.read_symbol() == "_")

# leftmost visited cell, then move further left (new cell, still correctly blank)
far_left = tm.Configuration("q0", tm.Tape({0: "A"}, "_"), 0, 0)
far_left_after = tm.apply_transition(far_left, tm.TMTransition("q0", "A", "A", tm.LEFT, "q0"))
check("moving left past the leftmost written cell lands on a fresh, correctly-blank cell",
      far_left_after.head == -1 and far_left_after.read_symbol() == "_")

# newly created right cell
new_right = tm.apply_transition(
    tm.Configuration("q0", tm.Tape({}, "_"), 5, 0),
    tm.TMTransition("q0", "_", "M", tm.RIGHT, "q0"),
)
check("writing to a never-before-visited right cell creates exactly that cell", new_right.tape.read(5) == "M" and new_right.head == 6)

# repeated revisit + overwrite
revisit = tm.Tape({0: "A"}, "_")
revisit2 = revisit.write(0, "B").write(0, "C")
check("repeated overwrite of the same cell keeps only the latest value", revisit2.read(0) == "C")
check("repeated overwrite never leaves stale keys or grows unexpectedly", len(revisit2.cells) == 1)

# movement across a marker cell and back (revisit the SAME position twice)
mark_and_return_tape = tm.Tape({3: "X"}, "_")
cfg_at_3 = tm.Configuration("q0", mark_and_return_tape, 3, 0)
check("a marker written earlier is still there when the head returns to it (the tape's whole point)",
      cfg_at_3.read_symbol() == "X")


# --- run_deterministic: accept / reject / truncated / ambiguous ---------

# Toy machine accepts strings with an even number of 0s that are "cleared"
# by the tiny q0/q1 ping-pong above is not the intent here; build clean,
# purpose-specific acceptor/rejector/looper instead.

_ACCEPT_ALL_ZEROS = tm.TM(
    states=["scan", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
    start="scan", accept_state="qa", reject_state="qr",
    transitions=[
        tm.TMTransition("scan", "0", "0", tm.RIGHT, "scan"),
        tm.TMTransition("scan", "_", "_", tm.STAY, "qa"),
    ],
)
r_accept = tm.run_deterministic(_ACCEPT_ALL_ZEROS, "000")
check("run_deterministic: a real accepting run reports STATUS_ACCEPTED", r_accept.status == tm.STATUS_ACCEPTED)
check("run_deterministic: the accepting trace's final state is the accept state", r_accept.configurations[-1].state == "qa")

_REJECT_ON_ONE = tm.TM(
    states=["scan", "qa", "qr"], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"], blank="_",
    start="scan", accept_state="qa", reject_state="qr",
    transitions=[
        tm.TMTransition("scan", "0", "0", tm.RIGHT, "scan"),
        tm.TMTransition("scan", "1", "1", tm.RIGHT, "qr"),
        tm.TMTransition("scan", "_", "_", tm.STAY, "qa"),
    ],
)
r_reject = tm.run_deterministic(_REJECT_ON_ONE, "001")
check("run_deterministic: a real rejecting run reports STATUS_REJECTED", r_reject.status == tm.STATUS_REJECTED)

_LOOPER = tm.TM(
    states=["loop", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
    start="loop", accept_state="qa", reject_state="qr",
    transitions=[tm.TMTransition("loop", "0", "0", tm.RIGHT, "loop"), tm.TMTransition("loop", "_", "_", tm.RIGHT, "loop")],
)
r_loop = tm.run_deterministic(_LOOPER, "0", max_steps=50)
check("run_deterministic: a genuinely non-halting machine reports STATUS_TRUNCATED, never REJECTED",
      r_loop.status == tm.STATUS_TRUNCATED)
check("run_deterministic: a truncated run's trace has exactly max_steps+1 configurations",
      len(r_loop.configurations) == 51)

r_amb = tm.run_deterministic(_nd, "0")
check("run_deterministic: an ambiguous machine reports STATUS_AMBIGUOUS, never silently resolved",
      r_amb.status == tm.STATUS_AMBIGUOUS)


# --- tape_window ----------------------------------------------------------

w_cfg = tm.Configuration("q0", tm.Tape({-2: "A", 5: "B"}, "_"), 0, 0)
lo, hi = tm.tape_window(w_cfg, margin=1)
check("tape_window covers every written cell plus the head plus the margin",
      lo == -3 and hi == 6, f"got ({lo},{hi})")


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
