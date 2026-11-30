"""Test suite for toc_cfl_memory_pressure_model.py, cross-checked against
a real PDA's own known, independently-verified execution trace.

Run via:

    python -m components.theory_of_computation.toc_arc13_memory_pressure_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.theory_of_computation import toc_pda_model as pm
from components.theory_of_computation import toc_cfl_memory_pressure_model as mp

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


pda01 = pm.ALL_REFERENCE_PDAS["zero_n_one_n_empty_stack"]

events = mp.extract_obligation_timeline(pda01, "0011", pm.ACCEPT_EMPTY_STACK)
check("extract_obligation_timeline on '0011': exactly 2 'created' events (A pushed twice)",
      sum(1 for e in events if e.action == "created") == 2, str(events))
check("extract_obligation_timeline on '0011': exactly 2 'discharged' events (A popped twice)",
      sum(1 for e in events if e.action == "discharged") == 2, str(events))
check("extract_obligation_timeline on '0011': all events involve symbol 'A' (the working symbol, never Z0)",
      all(e.symbol == "A" for e in events))
check("extract_obligation_timeline on '0011': first two events are 'created' at positions 0 and 1",
      [e.action for e in events[:2]] == ["created", "created"] and [e.position for e in events[:2]] == [0, 1])
check("extract_obligation_timeline on '0011': last two events are 'discharged' at positions 2 and 3",
      [e.action for e in events[2:]] == ["discharged", "discharged"] and [e.position for e in events[2:]] == [2, 3])

spans = mp.obligation_spans(events)
check("obligation_spans on '0011': exactly 2 spans, both fully discharged (LIFO matched)",
      len(spans) == 2 and all(s.discharged_at is not None for s in spans))
# LIFO: the SECOND-created A (created at position 1) is discharged FIRST (position 2).
lifo_matched = any(s.created_at == 1 and s.discharged_at == 2 for s in spans) and \
    any(s.created_at == 0 and s.discharged_at == 3 for s in spans)
check("obligation_spans on '0011' respects LIFO stack order (last pushed, first popped)", lifo_matched, str(spans))

peak = mp.concurrent_pressure(events)
check("concurrent_pressure on '0011': symbol 'A' peaks at exactly 2 simultaneous obligations",
      peak.get("A") == 2, str(peak))

events0 = mp.extract_obligation_timeline(pda01, "", pm.ACCEPT_EMPTY_STACK)
check("extract_obligation_timeline on empty string: no obligation events at all", events0 == [])

events_unbalanced = mp.extract_obligation_timeline(pm.PDA(
    states=["q0"], input_alphabet=["0"], stack_alphabet=["Z0", "A"], start="q0", accept=set(),
    transitions=[pm.PDATransition("q0", "0", "Z0", "q0", ("Z0", "A"))],
), "0", pm.ACCEPT_EMPTY_STACK)
open_spans = mp.obligation_spans(events_unbalanced)
check("obligation_spans reports an OPEN (never-discharged) span honestly as discharged_at=None",
      len(open_spans) == 1 and open_spans[0].discharged_at is None, str(open_spans))


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
