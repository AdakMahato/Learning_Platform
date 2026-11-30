"""Independent tests for Compiler Construction Arc 6's incident genealogy
and dossier layer (Parts 135/154 of the spec).

Run via:
    python -m components.compiler_construction.cc_arc6_incident_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_arc6_recovery_model as rm
from components.compiler_construction import cc_arc6_incident_model as im

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


_CASCADE_SRC = "int x = 3\nprint(x;\nx = + 4;"
outcome = rm.run_recovery(rm.STRATEGY_PANIC, _CASCADE_SRC)

# ---------------------------------------------------------------------------
# A. Genealogy is acyclic and derived from real provenance
# ---------------------------------------------------------------------------

edges = im.build_genealogy(outcome)
check("A1: genealogy has exactly (incident_count - 1) edges (a simple chain, no fabricated branches)",
      len(edges) == len(outcome.incidents) - 1, str(len(edges)))
check("A2: every edge's from_index is strictly less than its to_index (acyclic)",
      all(e.from_index < e.to_index for e in edges))
check("A3: every edge's relation is a real recognized value",
      all(e.relation in (im.RELATION_RECOVERY_CONSEQUENCE, im.RELATION_INDEPENDENT_AFTER) for e in edges))
check("A4: edge relations match the outcome's own provenance classification (not independently invented)",
      all((e.relation == im.RELATION_RECOVERY_CONSEQUENCE) == (outcome.incidents[e.to_index].provenance == rm.PROVENANCE_RECOVERY_CONSEQUENCE) for e in edges))

# ---------------------------------------------------------------------------
# B. Dossier entries are complete and real
# ---------------------------------------------------------------------------

dossier = im.build_dossier(outcome)
check("B1: one dossier entry per real incident", len(dossier) == len(outcome.incidents))
for entry, inc in zip(dossier, outcome.incidents):
    check(f"B2: dossier entry {entry.incident_index} unexpected matches the real failure lookahead",
          entry.unexpected == inc.failure.lookahead)
    check(f"B3: dossier entry {entry.incident_index} expected set matches the real diagnostic evidence",
          entry.expected == inc.diagnostic.evidence.expected)
    check(f"B4: dossier entry {entry.incident_index} provenance matches the incident's real classification",
          entry.provenance == inc.provenance)

# ---------------------------------------------------------------------------
# C. Run sheet completeness (Part 78's exact conceptual field list)
# ---------------------------------------------------------------------------

sheet = im.build_run_sheet(outcome)
check("C1: run sheet source is the real original source text", sheet.source == _CASCADE_SRC)
check("C2: run sheet token_count matches the real terminal count", sheet.token_count == len(outcome.terminals))
check("C3: run sheet primary_failure_kind matches the first real incident", sheet.primary_failure_kind == outcome.incidents[0].failure.failure_kind)
check("C4: run sheet discarded_count matches the real discarded-token count", sheet.discarded_count == len(outcome.discarded_tokens))
check("C5: run sheet final_status matches the real outcome status", sheet.final_status == outcome.final_status)
check("C6: run sheet native_accepted is False for this malformed cascade input", sheet.native_accepted is False)

# ---------------------------------------------------------------------------
# D. Single-incident case produces an EMPTY genealogy (no fabricated edges)
# ---------------------------------------------------------------------------

single = rm.run_recovery(rm.STRATEGY_STOP, "print(2;")
check("D1: a single-incident outcome (STOP strategy) has zero genealogy edges",
      len(im.build_genealogy(single)) == 0)

print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
