"""Standalone tests for toc_moore_model.py, toc_mealy_model.py, and
toc_transducer_conversion.py - independent verification of state-output
vs transition-output timing (spec S30-38, the arc's single highest-risk
knowledge gap) and of Moore<->Mealy conversion (spec S63). Run directly:
`python -m components.theory_of_computation.toc_transducer_model_tests`
"""

from __future__ import annotations

import io
import sys
from itertools import product

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_mealy_model as me
from components.theory_of_computation import toc_moore_model as mo
from components.theory_of_computation import toc_transducer_conversion as conv

_passed = 0
_failed: list[str] = []


def check(name: str, condition: bool) -> None:
    global _passed
    if condition:
        _passed += 1
        print(f"PASS {name}")
    else:
        _failed.append(name)
        print(f"FAIL {name}")


# --- Moore structural validation ------------------------------------------

ok, problems = mo.is_valid_structure(mo.MOORE_PARITY)
check("MOORE_PARITY passes structural validation", ok and problems == [])

# --- Moore initial output (spec S30-31 - THE Moore knowledge gap) --------

trace = mo.run_trace(mo.MOORE_PARITY, "")
check("Moore trace on empty input still has exactly one step", len(trace) == 1)
check("Moore trace step 0 has symbol_read=None", trace[0]["symbol_read"] is None)
check("Moore machine already has an output before any input (initial output exists)", trace[0]["output"] == "0")
check("Moore initial state is the declared start state", trace[0]["state"] == "EVEN")

trace = mo.run_trace(mo.MOORE_PARITY, "1")
check("Moore output sequence for input '1' has length 2 (initial + 1 symbol)", len(mo.output_sequence(trace)) == 2)
check("Moore output sequence includes the initial output first", mo.output_sequence(trace)[0] == "0")
check("Moore output sequence's second entry reflects the new state after reading '1'", mo.output_sequence(trace)[1] == "1")

# --- Moore execution against an independent parity check ------------------


def independent_parity_outputs(w: str) -> list[str]:
    outs = ["0"]
    count = 0
    for c in w:
        if c == "1":
            count += 1
        outs.append("1" if count % 2 == 1 else "0")
    return outs


for length in range(0, 7):
    for tup in product("01", repeat=length):
        w = "".join(tup)
        trace = mo.run_trace(mo.MOORE_PARITY, w)
        got = mo.output_sequence(trace)
        want = independent_parity_outputs(w)
        if got != want:
            check(f"Moore output for {w!r} matches independent parity check", False)
            break
    else:
        continue
    break
else:
    check("Moore output matches independent parity check for every string up to length 6", True)

# --- Mealy structural validation ------------------------------------------

ok, problems = me.is_valid_structure(conv.MEALY_PARITY)
check("MEALY_PARITY passes structural validation", ok and problems == [])

ok, problems = me.is_valid_structure(conv.MEALY_NEEDS_SPLITTING)
check("MEALY_NEEDS_SPLITTING passes structural validation", ok and problems == [])

# --- Mealy timing: NO output before the first input symbol (spec S38) ----

trace = me.run_trace(conv.MEALY_PARITY, "")
check("Mealy trace on empty input still has exactly one step", len(trace) == 1)
check("Mealy step 0 has output=None (nothing has been produced yet)", trace[0]["output"] is None)
check("Mealy output_sequence on empty input is empty (length 0, never 1)", me.output_sequence(trace) == [])

trace = me.run_trace(conv.MEALY_PARITY, "1")
check("Mealy output sequence for input '1' has length 1 (never 2)", len(me.output_sequence(trace)) == 1)
check("Mealy output appears at the same step the symbol is consumed", trace[1]["symbol_read"] == "1" and trace[1]["output"] is not None)

# --- Moore vs Mealy sequence LENGTH difference is real, not hidden -------

for w in ["", "1", "01", "101", "0000"]:
    moore_len = len(mo.output_sequence(mo.run_trace(mo.MOORE_PARITY, w)))
    mealy_len = len(me.output_sequence(me.run_trace(conv.MEALY_PARITY, w)))
    check(f"Moore output length ({moore_len}) is exactly one more than Mealy's ({mealy_len}) for w={w!r}", moore_len == mealy_len + 1)

# --- Moore -> Mealy conversion (spec S39, S63) -----------------------------

result = conv.moore_to_mealy(mo.MOORE_PARITY)
mealy = result.mealy
check("moore_to_mealy produces a structurally valid Mealy machine", me.is_valid_structure(mealy)[0])
check("moore_to_mealy documents the initial-output timing issue explicitly", "initial output" in result.timing_note.lower())

for length in range(0, 6):
    for tup in product("01", repeat=length):
        w = "".join(tup)
        moore_out = mo.output_sequence(mo.run_trace(mo.MOORE_PARITY, w))[1:]  # drop initial output for alignment
        mealy_out = me.output_sequence(me.run_trace(mealy, w))
        if moore_out != mealy_out:
            check(f"converted Mealy output matches Moore output (post-initial) for {w!r}", False)
            break
    else:
        continue
    break
else:
    check("converted Mealy output matches original Moore output (aligned past the initial entry) for every string up to length 5", True)

# --- Mealy -> Moore conversion + state splitting (spec S40, S63) ---------

result2 = conv.mealy_to_moore(conv.MEALY_NEEDS_SPLITTING)
moore2 = result2.moore
check("mealy_to_moore produces a structurally valid Moore machine", mo.is_valid_structure(moore2)[0])
check("mealy_to_moore actually splits a conflicting state (q1 receives both outputs 0 and 1)", any("q1" in note for note in result2.split_notes))
check("mealy_to_moore's split produces MORE Moore states than the original Mealy had (state splitting occurred)", len(moore2.states) > len(conv.MEALY_NEEDS_SPLITTING.states))

for length in range(0, 6):
    for tup in product("ab", repeat=length):
        w = "".join(tup)
        mealy_out = me.output_sequence(me.run_trace(conv.MEALY_NEEDS_SPLITTING, w))
        moore_out = mo.output_sequence(mo.run_trace(moore2, w))[1:]  # drop the split machine's own initial output
        if mealy_out != moore_out:
            check(f"converted Moore output (post-initial) matches original Mealy output for {w!r}", False)
            break
    else:
        continue
    break
else:
    check("converted Moore output (post-initial) matches original Mealy output for every string up to length 5", True)

# --- A Mealy machine with NO splitting needed produces NO split notes ----

result3 = conv.mealy_to_moore(conv.MEALY_PARITY)
check("converting a Mealy machine with no output conflicts produces zero split notes", result3.split_notes == [])
check("mealy_to_moore(MEALY_PARITY) does not add extra states beyond the original count", len(result3.moore.states) == len(conv.MEALY_PARITY.states))

# --- Adversarial: self-loop, long input, empty input ----------------------

trace = mo.run_trace(mo.MOORE_PARITY, "0" * 50)
check("Moore self-loop (all zeros) never changes state after start", all(step["state"] == "EVEN" for step in trace))
check("Moore self-loop output stays constant across a long bounded input", all(o == "0" for o in mo.output_sequence(trace)))

trace = me.run_trace(conv.MEALY_PARITY, "0" * 50)
check("Mealy self-loop (all zeros) never changes state after start", all(step["state"] == "EVEN" for step in trace))
check("Mealy self-loop output stays constant across a long bounded input", all(o == "0" for o in me.output_sequence(trace)))

print(f"\n{_passed}/{_passed + len(_failed)} checks passed.")
if _failed:
    print("FAILED:")
    for f in _failed:
        print(f"  - {f}")
    sys.exit(1)
