"""Tests for toc_tm_encoding.py (round-trip, malformed rejection, reserved-
character refusal) and toc_tm_universal.py (direct-vs-universal agreement
across every reference machine, honest bounded behavior on the looping
machine, and the "modified encoding changes simulated behavior" machine-
as-data demonstration).

Run via:

    python -m components.theory_of_computation.toc_arc14_tm_encoding_universal_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_encoding as enc
from components.theory_of_computation import toc_tm_universal as uni
from components.theory_of_computation import toc_tm_reference as ref

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


# --- Round-trip: encode -> decode -> behaves like the original -----------

for name, machine in ref.ALL_REFERENCE_MACHINES.items():
    encoded = enc.encode(machine)
    check(f"'{name}' encodes to a plain string", isinstance(encoded, str) and len(encoded) > 0)
    decoded = enc.decode(encoded)
    check(f"'{name}' round-trips: decoded machine is structurally valid", tm.is_valid(decoded))
    check(f"'{name}' round-trips: same states", decoded.states == machine.states)
    check(f"'{name}' round-trips: same transition count", len(decoded.transitions) == len(machine.transitions))

    test_inputs = ["0", "1", "01", "001122", ""] if name != "unary_increment" else ["", "1", "111"]
    for w in test_inputs:
        r_orig = tm.run_deterministic(machine, w, max_steps=2000)
        r_decoded = tm.run_deterministic(decoded, w, max_steps=2000)
        check(f"'{name}' decoded machine behaves identically to the original on {w!r}",
              r_orig.status == r_decoded.status, f"orig={r_orig.status}, decoded={r_decoded.status}")


# --- Reserved-character refusal (never silently mis-encode) ---------------

_bad_machine = tm.TM(
    states=["q#0", "qa", "qr"], input_alphabet=["0"], tape_alphabet=["0", "_"], blank="_",
    start="q#0", accept_state="qa", reject_state="qr",
    transitions=[tm.TMTransition("q#0", "0", "0", tm.RIGHT, "qa")],
)
try:
    enc.encode(_bad_machine)
    check("encode refuses a state name containing a reserved character", False)
except enc.TMEncodingError:
    check("encode refuses a state name containing a reserved character", True)


# --- Malformed-encoding rejection (never silently repaired) ---------------

for bad_encoding, why in [
    ("not#enough#sections", "too few sections"),
    ("q0,qa,qr#0#0,_#_#q0#qa#qr#q0:0:X:SIDEWAYS:qa", "invalid direction"),
    ("q0,qa,qr#0#0,_#_#q0#qa#qr#q0:0:X:qa", "wrong number of transition fields"),
    ("q0,qa,qr#0#0,_#_#nope#qa#qr#", "start state not among declared states (fails structural validation)"),
]:
    machine, error = enc.try_decode(bad_encoding)
    check(f"try_decode honestly rejects a malformed encoding ({why})", machine is None and error is not None,
          f"got machine={machine}, error={error}")

try:
    enc.decode("garbage")
    check("decode raises TMDecodingError on a non-sectioned string", False)
except enc.TMDecodingError:
    check("decode raises TMDecodingError on a non-sectioned string", True)


# --- Universal simulation: direct-vs-universal agreement -------------------

for name, machine in ref.ALL_REFERENCE_MACHINES.items():
    test_inputs = ["0", "1", "01", "001122"] if name != "unary_increment" else ["", "1", "111"]
    for w in test_inputs:
        comparison = uni.compare_direct_vs_universal(machine, w, max_steps=3000)
        check(f"direct vs. universal agree for '{name}' on {w!r}", comparison.agree,
              f"direct={comparison.direct_status}/{comparison.direct_final_tape_str!r}, "
              f"universal={comparison.universal_status}/{comparison.universal_final_tape_str!r}")


# --- Universal simulation on the looping machine: honest bounded behavior -

_loop = ref.ALL_REFERENCE_MACHINES["looping_machine"]
loop_comparison = uni.compare_direct_vs_universal(_loop, "01", max_steps=200)
check("universal simulation of a genuinely non-halting machine reports TRUNCATED, matching the direct run "
      "(never a false claim of eventual non-halting, and never a false accept/reject)",
      loop_comparison.direct_status == tm.STATUS_TRUNCATED and loop_comparison.universal_status == tm.STATUS_TRUNCATED)


# --- Machine-as-data: modifying the encoded description changes behavior -

_flip = ref.ALL_REFERENCE_MACHINES["flip_first_bit"]
original_encoded = enc.encode(_flip)
original_result = uni.simulate_universal(original_encoded, "1")
check("universal simulation of the unmodified flip_first_bit machine flips 1 -> 0",
      original_result.final_configuration.tape.read(0) == "0")

# Modify one transition: (q0,1) -> (q0,1,R) instead of (qa,0,R) - i.e. make
# it NOT flip 1s at all, and never halt via q0 looping right on 1s. Do this
# purely by editing the ENCODED STRING'S transition section - the exact
# spec S47 demonstration that the universal machine follows the DATA, not
# some hidden knowledge of "what flip_first_bit is supposed to do."
parts = original_encoded.split(enc.SECTION_SEP)
transitions_section = parts[-1]
modified_transitions = transitions_section.replace("q0:1:0:R:qa", "q0:1:1:R:q0")
parts[-1] = modified_transitions
modified_encoded = enc.SECTION_SEP.join(parts)
check("the modified encoding is textually different from the original", modified_encoded != original_encoded)

modified_result = uni.simulate_universal(modified_encoded, "1", max_steps=50)
# The modification makes '1' loop back to q0 instead of accepting; q0 then
# hits the blank one cell later and follows q0's own existing blank
# transition to the reject state - a genuine, different outcome driven
# entirely by the edited DATA, never by any change to this module's code.
check("the universal machine follows the MODIFIED encoded description, not the original machine's real behavior "
      "(status differs: original accepts, modified now rejects the same input)",
      modified_result.status == tm.STATUS_REJECTED and original_result.status == tm.STATUS_ACCEPTED)


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
