"""Arc 11 closure audit tests: static INDEPENDENCE of the reference machine, no randomness anywhere in the Arc 11 tests, the semantic (not cosmetic) definition of trace equality,
the documentation the specification asks for, and the frozen earlier arcs.

Run via:
    python -m components.compiler_construction.cc_arc11_closure_tests
"""

from __future__ import annotations

import glob
import os
import re

from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc11 closure")
HERE = os.path.dirname(os.path.abspath(__file__))


def src(name: str) -> str:
    return open(os.path.join(HERE, name), encoding="utf-8").read()


def imports_of(text: str) -> list[str]:
    return re.findall(r"^(?:from|import)\s+([\w.]+)", text, re.M)


ref = src("cc_arc11_reference_model_tests.py")
imps = imports_of(ref)
prod = [m for m in imps if re.search(r"cc_arc1[01]_(model|machine|program|compare|paths|profile|faults|fixtures|ui|visuals|sandbox|mission_kit|allocator|resolver|validator|equivalence|lifetime|trace|handoff|m\d)", m)]
c.check("1.1: the Arc 11 reference machine imports NO production Arc 11 module (model, machine, program, compare, paths, profile, faults, fixtures, ui, visuals, sandbox, kit, missions)", not prod, str(prod))
c.check("1.2: its only component imports are the INDEPENDENT references of earlier arcs (Arc 9 and Arc 10 reference models) - no production Arc 9 / 10 module",
        all(m.endswith(("cc_arc9_reference_model_tests", "cc_arc10_reference_model_tests")) or m in ("__future__", "re") for m in imps), str(imps))
a9 = imports_of(src("cc_arc9_reference_model_tests.py"))
a10 = imports_of(src("cc_arc10_reference_model_tests.py"))
prodlike = re.compile(r"cc_arc(9|10)_(lowering|interpreter|validator|ir_model|equivalence|profile|cfg_model|source_eval|handoff|semantics|allocator|resolver|lifetime|trace|model|fixtures)\b")
c.check("1.3: the references it builds on import no production Arc 9 / Arc 10 lowering, interpreter, validator, allocator, lifetime or equivalence module", not [m for m in a9 + a10 if prodlike.search(m)], str([m for m in a9 + a10 if prodlike.search(m)]))
body = re.sub(r'""".*?"""', "", ref, flags=re.S)
body = "\n".join(re.sub(r"#.*$", "", ln) for ln in body.splitlines())
c.check("1.4: no production Arc 11 name appears anywhere in the reference's code (comments and docstrings aside)", not re.search(r"cc_arc11_(?!reference)", body))
c.check("1.5: the reference carries its OWN step, branch, pc, fault, trace and operator logic (RefMachine.step / run, parse, binop, unop)", all(f"def {n}(" in ref for n in ("step", "run", "parse", "binop", "unop", "initial", "active")))
c.check("1.6: it does not call the production `step`, `run`, `apply_binary` or `apply_unary` (nothing of the form reference = production(...))", not re.search(r"\b(apply_binary|apply_unary|sem\.|M\.step|M\.run|M\.execute)\b", body))
oracle = src("cc_arc11_oracle_tests.py")
c.check("1.7: the oracle compares the two machines on independent normalizations written in the oracle itself (it does not use the production trace signature)", "def prod_event" in oracle and "def ref_event" in oracle and "event_signature" not in oracle)

# ---------------------------------------------------------------------------------------------------- 2. determinism of the Arc 11 tests themselves
tests = [p for p in glob.glob(os.path.join(HERE, "cc_arc11_*.py")) if not p.endswith(("_content_tests.py", "_closure_tests.py"))]   # those two hold the regex patterns themselves
rnd = [os.path.basename(p) for p in tests if re.search(r"^\s*import random|\brandom\.\w+\(|\buuid\b|time\.time\(|datetime\.now", open(p, encoding="utf-8").read(), re.M)]
c.check("2.1: no Arc 11 module (production or test) uses randomness, clocks or uuids; generated corpora use a seeded LCG", not rnd, str(rnd))
c.check("2.2: the generated corpora are seeded (an LCG class with an explicit seed in the oracle)", "class LCG" in oracle and "seed" in oracle)

# ---------------------------------------------------------------------------------------------------- 3. trace equality is SEMANTIC
cmp_src = src("cc_arc11_compare.py")
sig = cmp_src.split("def event_signature")[1].split("def trace_signature")[0]
c.check("3.1: trace equality compares step, pcs, instruction, kind, reads, data writes, output, branch, status and the fault CODE - and nothing about display", all(f in sig for f in ("e.step", "e.pc_before", "e.instruction", "e.reads", "e.writes", "e.output", "e.branch", "e.pc_after", "e.status_after", "e.fault.code"))
        and not re.search(r"(label|title|caption|key|widget|format|display)", sig, re.I))
c.check("3.2: behavioral equivalence (status, output, final symbol values, fault code) is weaker than trace equality and is a separate function", "def behavior" in cmp_src and "class Behavior" in cmp_src)

# ---------------------------------------------------------------------------------------------------- 4. the documentation the specification asks for lives next to the code
model_doc, machine_doc, profile_doc, fixtures_doc, kit_doc = src("cc_arc11_model.py"), src("cc_arc11_machine.py"), src("cc_arc11_profile.py"), src("cc_arc11_fixtures.py"), src("cc_arc11_mission_kit.py")
need = {"machine state definition": "MACHINE STATE" in model_doc and "pc          index" in model_doc, "status semantics": "STATUS RULES" in model_doc and "STEP_LIMIT_REACHED" in model_doc,
        "fault semantics": "VALIDATION BEFORE MUTATION" in model_doc, "pc semantics": "past the last instruction" in model_doc, "trace semantics": "EXECUTION TRACE" in model_doc and "canonical order" in model_doc,
        "execution policy": "class ExecutionPolicy" in model_doc and "budget" in model_doc, "cyclic IR policy": "does not add loop syntax" in fixtures_doc, "determinism": "Determinism" in machine_doc,
        "instruction semantics": "INSTRUCTION_EFFECTS" in model_doc and "one authoritative implementation" in machine_doc.lower(), "reference model boundary": "imports NOTHING" in ref, "staleness behavior": "FRESHNESS" in profile_doc,
        "scope boundary (not a real CPU)": "NOT a real CPU" in model_doc and "NOT a real CPU" in kit_doc}
c.check("4.1: every documentation item the specification names is present beside the code: " + ", ".join(need), all(need.values()), str([k for k, v in need.items() if not v]))
forge = src("cc_forge_state.py")
c.check("4.2: the persistence contract is documented where the contract is defined (compact, durable only; traces and sessions never persisted)", "Arc 11 fields" in forge and "Never persisted" in forge.split("Arc 11 fields")[1].split("execution_contract")[0])

# ---------------------------------------------------------------------------------------------------- 5. the specification's nine instruction kinds, closed vocabulary
from components.compiler_construction import cc_arc9_ir_model as ir  # noqa: E402
from components.compiler_construction import cc_arc11_model as MD  # noqa: E402

c.check("5.1: the machine gives meaning to exactly the nine frozen ForgeIR kinds (the effect table and the closed vocabulary agree)", set(MD.INSTRUCTION_EFFECTS) == set(ir.KINDS) and len(ir.KINDS) == 9)
step_src = src("cc_arc11_machine.py").split("def step(")[1].split("# ----")[0]
c.check("5.2: `step` has a branch for every one of the nine kinds", all(f"ir.{k}" in step_src for k in ("CONST", "READ", "WRITE", "BIN", "UN", "PRINT", "LABEL", "JUMP", "CJUMP")))
c.check("5.3: the eight runtime fault categories of the specification plus the storage-binding category are all defined, with a meaning and a rule each", set(MD.FAULT_CODES) >= {"EXECUTION_PC_ERROR", "EXECUTION_LABEL_ERROR", "DIVIDE_BY_ZERO", "UNINITIALIZED_TEMP",
        "UNINITIALIZED_STORAGE", "INACTIVE_STORAGE_ACCESS", "RUNTIME_TYPE_ERROR"} and all(k in MD.FAULT_MEANING and k in MD.FAULT_INVARIANT for k in MD.FAULT_CODES)
        and {MD.STEP_LIMIT, MD.TRACE_MISMATCH, MD.OUTPUT_MISMATCH} <= set(MD.INCIDENT_CATEGORIES))
c.check("5.4: the four execution statuses are exactly RUNNING, HALTED, FAULTED and STEP_LIMIT_REACHED, each with a text label", MD.STATUSES == ("RUNNING", "HALTED", "FAULTED", "STEP_LIMIT_REACHED") and set(MD.STATUS_TEXT) == set(MD.STATUSES))

# ---------------------------------------------------------------------------------------------------- 6. frozen earlier arcs
frozen = [p for p in glob.glob(os.path.join(HERE, "cc_arc[7-9]_*.py")) + glob.glob(os.path.join(HERE, "cc_arc10_*.py")) if not re.search(r"(_tests|mode_smoke)\.py$|audit_harvest", p)]
first_new = min(os.path.getmtime(os.path.join(HERE, f"cc_arc11_{m}.py")) for m in ("model", "machine", "program"))
c.check("6.1: no production module of Arcs 7-10 is newer than the first Arc 11 module (none was modified by Arc 11)", max(os.path.getmtime(p) for p in frozen) < first_new, f"{len(frozen)} modules")
c.finish()
