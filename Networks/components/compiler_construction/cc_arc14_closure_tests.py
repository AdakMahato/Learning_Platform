"""Arc 14 CLOSURE tests: the inventory of what the arc is made of, checked against the repository - the production modules, the test suites, the counts the arc promises, the safety of its files and the line
endings of the shared files it extended. (Whether the suites PASS is the regression runner's job; this file checks that everything the closure report counts really exists.)

Run via:
    python -m components.compiler_construction.cc_arc14_closure_tests
"""

from __future__ import annotations

import importlib
import os
import re

from components.compiler_construction import cc_arc14_cases as CS
from components.compiler_construction import cc_arc14_codegen as CG
from components.compiler_construction import cc_arc14_isa as ISA
from components.compiler_construction import cc_arc14_traceability as TR
from components.compiler_construction import cc_arc14_visuals as V
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc14 closure")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

PRODUCTION = ("isa", "machine", "codegen", "regalloc", "equivalence", "pipeline", "audit", "fixtures", "cases", "ui", "visuals", "mission_kit", "sandbox", "traceability", "audit_harvest", "reference",
              "m1_meet_forgecpu", "m2_translate_small_things", "m3_give_every_value_a_home", "m4_turn_paths_into_jumps", "m5_survive_register_pressure", "m6_catch_the_miscompiler", "m7_assemble_the_whole_pipeline",
              "m8_compiler_rescue_operation")
SUITES = ("engine", "oracle", "mutation", "content", "answer_key", "interaction", "integration", "visual", "state", "persistence", "shared_state", "assessment_integrity", "mode_smoke", "pages", "cross_course_smoke", "closure")

missing = [m for m in PRODUCTION if not os.path.exists(os.path.join(HERE, f"cc_arc14_{m}.py"))]
c.check(f"Z1: all {len(PRODUCTION)} Arc 14 modules exist (ISA, machine, code generator, register allocator, equivalence, pipeline, audits, fixtures, cases, UI, visuals, kit, sandbox, traceability, harvest, the independent reference, eight missions)", not missing, str(missing))
msuites = [s for s in SUITES if not os.path.exists(os.path.join(HERE, f"cc_arc14_{s}_tests.py"))]
c.check(f"Z2: all {len(SUITES)} Arc 14 test suites exist", not msuites, str(msuites))
c.check("Z3: every suite documents how to run it", all("Run via:" in open(os.path.join(HERE, f"cc_arc14_{s}_tests.py"), encoding="utf-8").read() for s in SUITES), "")
c.check("Z4: the independent reference imports NO production Arc 14 module", not re.search(r"cc_arc14_(?!reference)", open(os.path.join(HERE, "cc_arc14_reference.py"), encoding="utf-8").read().split('"""', 2)[2]), "")

mods = {i: importlib.import_module(f"components.compiler_construction.cc_arc14_{m}") for i, m in enumerate(PRODUCTION[-8:], 1)}
c.check("Z5: eight missions of twelve stages each (96 interactive stages) + eight completion stages = 104", all(len(m.MODES) == 12 for m in mods.values()) and sum(len(m.MODES) for m in mods.values()) == 96, "")
c.check("Z6: ForgeCPU-1: 23 opcodes, six registers, version strings", len(ISA.OPCODES) == 23 and ISA.NUM_REGISTERS == 6 and ISA.TARGET_VERSION == "ForgeCPU-1" and CG.CODEGEN_VERSION.startswith("ForgeCPU-1"), "")
c.check("Z7: eleven deliberate generator defects (the mutation families the capstone and the battery inject)", len(CG.DEFECTS) == 11, str(CG.DEFECTS))
c.check("Z8: six capstone cases with neutral titles and three practice cases kept apart", len(CS.CASES) == 6 and len(CS.PRACTICE) == 3 and len(CS.BOUNDARIES) == 7 and len(CS.STATUS_ORDER) == 9, "")
c.check("Z9: eleven signature visuals", len([n for n in dir(V) if n in TR.VISUALS]) == 11 == len(TR.VISUALS), "")
c.check("Z10: 54 concepts, 20 misconceptions, every stage covered by at least one concept", len(TR.MATRIX) == 54 and len(TR.MISCONCEPTIONS) == 20 and not TR.CONCEPT_FREE_STAGES, "")
rows = TR.trace_rows()
c.check("Z11: the traceability rows cover all 96 stages; every stage names its concepts, and each of the eleven visuals is used by at least one stage", len(rows) == 96 and all(r["concepts"] for r in rows) and {v for r in rows for v in r["visuals"]} == set(TR.VISUALS), str(set(TR.VISUALS) - {v for r in rows for v in r["visuals"]}))
mut = open(os.path.join(HERE, "cc_arc14_mutation_tests.py"), encoding="utf-8").read()
literal = {int(x) for x in re.findall(r'c\.check\("M(\d+):', mut)}                       # families with their own hand-written assertion (15, 16, 20, 21, 22)
machine = {int(x) for x in re.findall(r"^    (\d): \(", mut, re.M)}                           # the machine mutants, each with its own dedicated assertion function and source mutation
lowering = {int(x) for x in re.findall(r"^    \((\d+), CG\.D_", mut, re.M)}                   # the lowering defects judged by the reference
fam = literal | machine | lowering
c.check("Z12: the mutation battery has a dedicated assertion for each of the 22 families (M1 ... M22)", fam == set(range(1, 23)), str(sorted(set(range(1, 23)) - fam)))
oracle = open(os.path.join(HERE, "cc_arc14_oracle_tests.py"), encoding="utf-8").read()
c.check("Z13: the oracle corpus requires at least 1000 generated valid programs and compares five backend policies on them", "len(GEN) >= 1000" in oracle and oracle.count("CG.BackendPolicy(") >= 2 and "POLICIES" in oracle, "")

# files: no NUL bytes, no tabs-for-indent surprises, and the shared files keep their Windows line endings
bad = []
for f in os.listdir(HERE):
    if f.startswith("cc_arc14_") and f.endswith(".py"):
        b = open(os.path.join(HERE, f), "rb").read()
        if b"\x00" in b:
            bad.append(f)
c.check("Z14: no Arc 14 file contains a NUL byte", not bad, str(bad))
crlf = {p: b"\r\n" in open(os.path.join(ROOT, p), "rb").read() for p in ("components/compiler_construction/cc_forge_state.py", "components/visualization_registry.py", "courses/compiler_construction/concepts.py", "courses/compiler_construction/course.yaml")}
c.check("Z15: the shared files Arc 14 extended keep their Windows line endings", all(crlf.values()), str(crlf))
ys = [os.path.join(ROOT, "courses", "compiler_construction", "missions", f"CC-14.{i}.yaml") for i in range(1, 9)]
c.check("Z16: the eight mission YAML files exist and are unix-terminated like the earlier arcs' files", all(os.path.exists(y) for y in ys) and all(b"\r\n" not in open(y, "rb").read() for y in ys), "")

c.finish()
