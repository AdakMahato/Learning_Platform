"""Trace-integrity and replay tests for Compiler Construction Arc 5 (Part
43 of the spec).

Run via:
    python -m components.compiler_construction.cc_arc5_trace_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc4_syntax_model as sx
from components.compiler_construction import cc_arc3_syntax_model as sm3
from components.compiler_construction import cc_arc5_parser_model as pmod
from components.compiler_construction import cc_arc5_trace_model as trm

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


def _trace(src: str):
    tokens = sm3.tokenize_syntax(src)
    terms = sm3.terminals_of(tokens)
    return pmod.run_parser(sx.GRAMMAR, sx.TABLE, terms, tokens=tokens)


t = _trace("int x = 3 + 4 * 2;")

report = trm.verify_trace_integrity(t)
check("Integrity: a genuine ACCEPTED trace has zero integrity issues", report.valid, str(report.issues))

# Deliberately corrupt a copy's step_index contiguity, input monotonicity,
# and post-ACCEPT continuation to confirm the checker actually catches them
# (never a checker that always reports valid=True).
import dataclasses

bad_steps = list(t.steps)
bad_steps[3] = dataclasses.replace(bad_steps[3], step_index=999)
bad_trace = dataclasses.replace(t, steps=tuple(bad_steps))
bad_report = trm.verify_trace_integrity(bad_trace)
check("Integrity: a non-contiguous step_index is detected", not bad_report.valid and any("contiguous" in i for i in bad_report.issues))

bad_steps2 = list(t.steps)
match_pos = next(i for i, s in enumerate(bad_steps2) if s.action == "MATCH")
bad_steps2[match_pos] = dataclasses.replace(bad_steps2[match_pos], input_index_after=bad_steps2[match_pos].input_index_before)
bad_trace2 = dataclasses.replace(t, steps=tuple(bad_steps2))
bad_report2 = trm.verify_trace_integrity(bad_trace2)
check("Integrity: a MATCH that fails to advance input is detected", not bad_report2.valid)

eps_pos = next(i for i, s in enumerate(t.steps) if s.action == "EPSILON")
bad_steps3 = list(t.steps)
bad_steps3[eps_pos] = dataclasses.replace(bad_steps3[eps_pos], input_index_after=bad_steps3[eps_pos].input_index_before + 1)
bad_trace3 = dataclasses.replace(t, steps=tuple(bad_steps3))
bad_report3 = trm.verify_trace_integrity(bad_trace3)
check("Integrity: an EPSILON that advances input is detected", not bad_report3.valid)

bad_steps4 = list(t.steps) + [t.steps[-1]]  # duplicate a step after ACCEPT
bad_trace4 = dataclasses.replace(t, steps=tuple(bad_steps4))
bad_report4 = trm.verify_trace_integrity(bad_trace4)
check("Integrity: an action recorded after ACCEPT is detected", not bad_report4.valid and any("after ACCEPT" in i for i in bad_report4.issues))

# --- Checkpoints / replay -----------------------------------------------

cps = trm.all_checkpoints(t)
check("Replay: one checkpoint exists per real trace step", len(cps) == len(t.steps))
check("Replay: the final checkpoint's stack equals the trace's final stack", cps[-1].stack == t.final_stack)
initial_cp = trm.checkpoint_at(t, -1)
check("Replay: the 'before any step' checkpoint's top symbol is the start symbol", initial_cp.top_symbol == "program")

first_eps = trm.first_step_with_action(t, "EPSILON")
check("Replay: first_step_with_action finds a real EPSILON step", first_eps is not None and t.steps[first_eps].action == "EPSILON")
none_accept_before_end = trm.first_step_with_action(t, "ACCEPT")
check("Replay: the first ACCEPT is also the LAST step (only one ACCEPT ever fires)",
      none_accept_before_end == len(t.steps) - 1)

# --- Cross-program contiguity spot-check ---------------------------------

for src in ["print(2);", "int x = 3;", "print(x + 4);"]:
    tt = _trace(src)
    step_indices = [s.step_index for s in tt.steps]
    check(f"Cross-check '{src}': step indices are exactly 1..N with no gaps",
          step_indices == list(range(1, len(tt.steps) + 1)), str(step_indices))
    check(f"Cross-check '{src}': input cursor never moves backward",
          all(b.input_index_after >= b.input_index_before for b in tt.steps))

print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
