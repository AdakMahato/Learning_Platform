"""Independent-oracle tests for Compiler Construction's cc_model.py
(Part 32 items A, C, D, E, F, G - model logic). Every expected value
below is hand-specified in this file, never derived by calling the same
function under test on itself (Part 33's explicit rule).

Run via:
    python -m components.compiler_construction.cc_model_tests
"""

from __future__ import annotations

import io
import sys

if sys.stdout.encoding is None or sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from components.compiler_construction import cc_model as m

passed = 0
failed: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global passed
    if cond:
        passed += 1
    else:
        failed.append(name)
        print(f"FAIL: {name}" + (f" ({detail})" if detail else ""))


# --- A. Pipeline Model -------------------------------------------------------

_EXPECTED_PHASE_ORDER = ("lexical", "syntax", "semantic", "ir", "optimization", "codegen")
check("pipeline has exactly 6 phases in the expected fixed order",
      m.PHASE_ORDER == _EXPECTED_PHASE_ORDER, str(m.PHASE_ORDER))
check("every phase id is unique", len(set(m.PHASE_ORDER)) == len(m.PHASE_ORDER))
check("lexical phase requires 'characters' and provides 'tokens'",
      m.PHASE_BY_ID["lexical"].requires == ("characters",) and m.PHASE_BY_ID["lexical"].provides == ("tokens",))
check("codegen phase requires optimized_ir or ir",
      set(m.PHASE_BY_ID["codegen"].requires) == {"optimized_ir", "ir"})
check("front end is exactly lexical/syntax/semantic",
      {p.id for p in m.phases_by_end("front")} == {"lexical", "syntax", "semantic"})
check("middle end is exactly ir/optimization",
      {p.id for p in m.phases_by_end("middle")} == {"ir", "optimization"})
check("back end is exactly codegen",
      {p.id for p in m.phases_by_end("back")} == {"codegen"})
check("analysis phases are exactly lexical/syntax/semantic",
      {p.id for p in m.phases_by_activity("analysis")} == {"lexical", "syntax", "semantic"})
check("synthesis phases are exactly ir/optimization/codegen",
      {p.id for p in m.phases_by_activity("synthesis")} == {"ir", "optimization", "codegen"})

# --- D. Phase Removal Experiment ---------------------------------------------

lex_removal = m.phase_removal_consequences("lexical")
check("removing lexical loses 'tokens'", lex_removal["lost_information"] == ["tokens"])
check("removing lexical blocks syntax (which requires tokens)",
      "syntax" in lex_removal["blocked_phases"], str(lex_removal))

semantic_removal = m.phase_removal_consequences("semantic")
check("removing semantic loses 'semantic_info'", semantic_removal["lost_information"] == ["semantic_info"])
check("removing semantic blocks ir (which requires semantic_info)",
      "ir" in semantic_removal["blocked_phases"], str(semantic_removal))

ir_removal = m.phase_removal_consequences("ir")
check("removing ir blocks optimization AND codegen (both require ir-derived info)",
      {"optimization", "codegen"} <= set(ir_removal["blocked_phases"]), str(ir_removal))

try:
    m.phase_removal_consequences("nonexistent_phase")
    check("removing an unknown phase raises ValueError", False)
except ValueError:
    check("removing an unknown phase raises ValueError", True)


# --- C. Compile/Interpret Model -----------------------------------------------

compiled = m.compiled_trace("+")
check("compiled trace has 3 translate steps then 3 execute steps (6 total)", len(compiled) == 6)
check("compiled trace's first 3 steps are all 'translate'",
      all(s["mode"] == "translate" for s in compiled[:3]))
check("compiled trace's last 3 steps are all 'execute'",
      all(s["mode"] == "execute" for s in compiled[3:]))
check("compiled trace's translate steps have no output yet",
      all(s["output"] is None for s in compiled[:3]))
check("compiled trace's final output is [12] (5 + 7)", compiled[-1]["output"] == [12], str(compiled[-1]))

interpreted = m.interpreted_trace("+")
check("interpreted trace has exactly 3 steps (one per line, no separate translate phase)", len(interpreted) == 3)
check("interpreted trace's final output is [12] (5 + 7)", interpreted[-1]["output"] == [12], str(interpreted))
check("interpreted trace never has a distinct 'translate' mode step",
      all(s["mode"] != "translate" for s in interpreted))

mult_compiled = m.compiled_trace("*")
check("compiled trace with '*' produces 35 (5 * 7)", mult_compiled[-1]["output"] == [35])

rework_changed = m.rework_needed_after_modification("+", "*")
check("rework needed when operator changes", rework_changed["changed"] is True)
check("compiled strategy must retranslate on change",
      "retranslate" in rework_changed["compiled_must_redo"].lower())
rework_same = m.rework_needed_after_modification("+", "+")
check("no rework needed when operator is unchanged", rework_same["changed"] is False)


# --- F. Host/Target -----------------------------------------------------------

check("same host and target classifies as native", m.classify_host_target("x86", "x86") == "native")
check("different host and target classifies as cross", m.classify_host_target("x86", "ARM") == "cross")
for sc in m.HOST_TARGET_SCENARIOS:
    check(f"host/target scenario '{sc['id']}' classification matches its own fixture",
          m.classify_host_target(sc["host"], sc["target"]) == sc["classification"], str(sc))


# --- G. Bootstrapping Genealogy ------------------------------------------------

check("c0 is a bootstrap seed (built_by is None)", m.GENEALOGY_BY_ID["c0"].built_by is None)
check("c1 is built by c0", m.GENEALOGY_BY_ID["c1"].built_by == "c0")
check("c2 is built by c1", m.GENEALOGY_BY_ID["c2"].built_by == "c1")

check("edge c0->c1 is valid", m.genealogy_edge_is_valid("c0", "c1") is True)
check("edge c1->c2 is valid", m.genealogy_edge_is_valid("c1", "c2") is True)
check("edge c0->c2 is INVALID (c2 was actually built by c1, not c0)",
      m.genealogy_edge_is_valid("c0", "c2") is False)
check("edge to an unknown node is invalid", m.genealogy_edge_is_valid("c0", "nonexistent") is False)

_viable_ids = {c["id"] for c in m.BOOTSTRAP_STARTING_CONDITIONS if c["viable"]}
check("'nothing_exists' starting condition is NOT viable", "nothing_exists" not in _viable_ids)
check("'earlier_version' starting condition IS viable", "earlier_version" in _viable_ids)


# --- Misc fixed-answer content sanity (myths, traps, scenarios, challenge) ----

check("all 4 myth claims are labeled false (each is a common misconception)",
      all(not c["is_true"] for c in m.MYTH_CLAIMS))
check("all 3 terminology traps are labeled false", all(not t["is_true"] for t in m.TERMINOLOGY_TRAPS))
_scenario_classes = {sc["id"]: sc["classification"] for sc in m.ENGINEERING_SCENARIOS}
check("engineering scenario 2 (build server -> smartphone) is cross_compilation",
      _scenario_classes["scenario_2"] == "cross_compilation")
check("engineering scenario 3 (server -> same server) is native_compilation",
      _scenario_classes["scenario_3"] == "native_compilation")
check("engineering scenarios 1 and 4 are bootstrapping",
      _scenario_classes["scenario_1"] == "bootstrapping" and _scenario_classes["scenario_4"] == "bootstrapping")

check("integrated challenge has exactly 5 items", len(m.INTEGRATED_CHALLENGE_ITEMS) == 5)
_ic_by_id = {i.id: i for i in m.INTEGRATED_CHALLENGE_ITEMS}
check("ic_frontend's correct answer is 'Front End'", _ic_by_id["ic_frontend"].correct == "Front End")
check("ic_bootstrap's correct order is 'B, A, C'", _ic_by_id["ic_bootstrap"].correct == "B, A, C")
check("every integrated-challenge item's correct answer is one of its own options",
      all(item.correct in item.options for item in m.INTEGRATED_CHALLENGE_ITEMS))

check("architecture challenge has exactly one best option",
      sum(1 for o in m.ARCHITECTURE_CHALLENGE_OPTIONS if o["is_best"]) == 1)
check("the best architecture option includes all three key elements",
      set(next(o for o in m.ARCHITECTURE_CHALLENGE_OPTIONS if o["is_best"])["elements"])
      == set(m.ARCHITECTURE_CHALLENGE_KEY_ELEMENTS))

check("understanding-check has exactly 2 key claims and 2 non-key claims",
      sum(1 for c in m.UNDERSTANDING_CHECK_KEY_CLAIMS if c["is_key"]) == 2
      and sum(1 for c in m.UNDERSTANDING_CHECK_KEY_CLAIMS if not c["is_key"]) == 2)
check("understanding-check has exactly 2 real evidence items and 1 non-evidence item",
      sum(1 for e in m.UNDERSTANDING_CHECK_EVIDENCE if e["is_evidence"]) == 2
      and sum(1 for e in m.UNDERSTANDING_CHECK_EVIDENCE if not e["is_evidence"]) == 1)

check("information ladder has exactly 6 rungs matching pipeline-derived info stages",
      len(m.INFORMATION_LADDER) == 6)
check("information ladder order starts with 'characters' and ends with 'target_code'",
      m.LADDER_ORDER[0] == "characters" and m.LADDER_ORDER[-1] == "target_code")


print(f"\n{passed}/{passed + len(failed)} checks passed.")
if failed:
    print(f"\n{len(failed)} FAILURES:")
    for f in failed:
        print("  ", f)
    sys.exit(1)
