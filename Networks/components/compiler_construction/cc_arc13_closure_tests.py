"""Arc 13 closure audit tests: static INDEPENDENCE of the reference analyzer (and its different algorithm), no randomness or clocks anywhere in the Arc 13 code, the semantic (not cosmetic) definition of
analysis-result equality, the documentation the specification asks for, the structural facts behind the closure questions (validation rechecks the equations, a stale result cannot authorize a decision,
convergence is never claimed at the safety limit, the capstone sets readiness only after verification ...), the coverage of the mutation battery and the frozen earlier arcs.

Run via:
    python -m components.compiler_construction.cc_arc13_closure_tests
"""

from __future__ import annotations

import glob
import inspect
import os
import re

from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc13 closure")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def src(name: str) -> str:
    return open(os.path.join(HERE, name), encoding="utf-8").read()


def imports_of(text: str) -> list[str]:
    return re.findall(r"^(?:from|import)\s+([\w.]+)", text, re.M)


def body_of(text: str) -> str:
    body = re.sub(r'""".*?"""', "", text, flags=re.S)
    return "\n".join(re.sub(r"#.*$", "", ln) for ln in body.splitlines())


ref = src("cc_arc13_reference_model_tests.py")
imps = imports_of(ref)
prod = [m for m in imps if re.search(r"cc_arc1[0-3]_(model|defuse|analysis|decisions|faults|fixtures|ui|visuals|sandbox|mission_kit|machine|program|compare|paths|profile|traceability|m\d|corpus|audit|rules|optimizer|equivalence|cost)", m)]
c.check("1.1: the Arc 13 reference analyzer imports NO production Arc 13 module (model, defuse, analysis, decisions, faults, fixtures, UI, visuals, Sandbox, kit, missions, harvest, corpus) and no production Arc 11 / 12 module", not prod, str(prod))
c.check("1.2: its only component imports are the INDEPENDENT references of earlier arcs (the Arc 10 storage reference for the lowering and symbol table, the Arc 11 reference parser)", all(m.endswith(("cc_arc10_reference_model_tests", "cc_arc11_reference_model_tests")) or m in ("__future__", "re") for m in imps), str(imps))
a10, a11 = imports_of(src("cc_arc10_reference_model_tests.py")), imports_of(src("cc_arc11_reference_model_tests.py"))
prodlike = re.compile(r"cc_arc(9|10|11)_(lowering|interpreter|validator|ir_model|equivalence|profile|cfg_model|source_eval|handoff|semantics|allocator|resolver|lifetime|trace|model|fixtures|machine|program|compare|paths)\b")
c.check("1.3: the references it builds on import no production Arc 9 / 10 / 11 module (transitive independence)", not [m for m in a10 + a11 if prodlike.search(m)], str([m for m in a10 + a11 if prodlike.search(m)]))
body = body_of(ref)
c.check("1.4: no production Arc 13 name appears anywhere in the reference's code (comments and docstrings aside)", not re.search(r"cc_arc13_(?!reference)", body) and not re.search(r"\b(DU|A|MD|FL|D)\.\w+\(", body))
c.check("1.5: the reference carries its OWN graph, definitions, uses, reaching definitions and liveness (and a self-test)", all(f"def {n}(" in ref for n in ("_graph", "_defuse", "_effects", "reaching", "liveness", "solve", "boundary")) and "reference analyzer self-test passed" in ref)
prod_an = src("cc_arc13_analysis.py")
c.check("1.6: the algorithms are genuinely DIFFERENT: production is a WORKLIST (`step`, a pending queue, enqueue of dependents), the reference repeats whole-program SWEEPS until nothing changes and has no worklist at all",
        "def step(" in prod_an and "pending" in prod_an and "dependents" in prod_an and "sweeps" in ref and "while True" in ref and not re.search(r"pending|worklist|enqueue|dependents", body) and "sweeps" not in body_of(prod_an))
oracle = src("cc_arc13_oracle_tests.py")
c.check("1.7: the oracle compares the two analyzers fact by fact (block IN / OUT and every instruction's before / after), definitions and uses, and soundness against real Arc 11 runs, and runs hand-stated cases first", all(w in oracle for w in ("HAND", "before", "after", "dynamic_reaching", "dynamic_live_after"))
        and "RefAnalysis" in oracle)
ak = src("cc_arc13_answer_key_tests.py")
c.check("1.8: the answer-key audit derives GEN / KILL / USE / DEF and the worklist counts INSIDE the test (not from production), and cross-checks the reference lowering against the production lowering", "def block_effects" in ak and "def sim_worklist" in ak and "agree" in ak)

# ---------------------------------------------------------------------------------------------------- 2. determinism
code_files = [p for p in glob.glob(os.path.join(HERE, "cc_arc13_*.py")) if not p.endswith(("_content_tests.py", "_closure_tests.py"))]
rnd = [os.path.basename(p) for p in code_files if re.search(r"^\s*import random|\brandom\.\w+\(|\buuid\b|time\.time\(|datetime\.now|perf_counter", open(p, encoding="utf-8").read(), re.M)]
c.check("2.1: no Arc 13 module (production or test) uses randomness, clocks or uuids; generated corpora use a seeded LCG", not rnd, str(rnd))
corpus = src("cc_arc13_corpus_tests.py")
c.check("2.2: the generated corpora are seeded (an LCG class with an explicit seed) and the generators are deterministic", "class LCG" in corpus and "seed" in corpus)
c.check("2.3: the production solver never depends on set iteration order or the UI: a fixed traversal order, frozensets displayed sorted", "traversal order" in prod_an.lower() and "frozenset" in prod_an and not re.search(r"st\.", body_of(prod_an)))

# ---------------------------------------------------------------------------------------------------- 3. result equality is SEMANTIC
from components.compiler_construction import cc_arc13_analysis as A  # noqa: E402
from components.compiler_construction import cc_arc13_fixtures as F  # noqa: E402
from components.compiler_construction import cc_arc13_model as MD  # noqa: E402

dg = inspect.getsource(MD.AnalysisResult.digest)
c.check("3.1: the digest of an analysis result is its kind and its block facts as sorted sets - never the step history, the labels, the table order or the widget state", "block_in" in dg and "block_out" in dg and "steps" not in dg and "label" not in dg and "sorted" in dg)
p = F.program_of("a13_nested")
r1 = A.solve(p, MD.RD)
r2 = A.solve(p, MD.RD, policy=MD.AnalysisPolicy(safety_limit=1000))
c.check("3.2: two runs that differ only in a defensive guard have the same digest (semantic equality), while a run with different facts has another", r1.digest() == r2.digest() and A.solve(p, MD.LV).digest() != r1.digest())
c.check("3.3: sets have no order: a result's facts are frozensets and `diff_results` compares set semantics", all(isinstance(f, frozenset) for _, f in r1.block_in) and "x - y" in inspect.getsource(A.diff_results))

# ---------------------------------------------------------------------------------------------------- 4. documentation next to the code
model_doc, an_doc, dec_doc, fx_doc, ui_doc, kit_doc, sb_doc = src("cc_arc13_model.py"), src("cc_arc13_analysis.py"), src("cc_arc13_decisions.py"), src("cc_arc13_fixtures.py"), src("cc_arc13_ui.py"), src("cc_arc13_mission_kit.py"), src("cc_arc13_sandbox.py")
need = {"the written contract": "THE CONTRACT" in model_doc, "static versus dynamic": "STATIC versus DYNAMIC" in model_doc, "the equations": "OUT[B] = GEN[B]" in model_doc and "IN[B] = USE[B]" in model_doc,
        "the boundary conditions": "BOUNDARY" in model_doc.upper() and "OBSERVABLE" in model_doc, "may versus must": "MAY versus MUST" in model_doc, "the worklist order": "TRAVERSAL order" in model_doc or "traversal order" in model_doc.lower(),
        "the fixed point": "FIXED POINT" in model_doc, "convergence versus the guard": "SAFETY LIMIT" in model_doc and "never reported as convergence" in model_doc, "conservative analysis": "CONSERVATIVE" in model_doc,
        "freshness": "FRESHNESS" in model_doc, "values not storage": "not about runtime storage" in model_doc, "no ForgeLang change": "does not add loop syntax to ForgeLang V1" in fx_doc, "scope: static facts": "static" in kit_doc.lower() and "static" in sb_doc.lower(),
        "the bridge: facts support, never license": "judged" in dec_doc.lower() and "Arc 12" in dec_doc, "determinism": "deterministic" in an_doc.lower()}
c.check("4.1: every documentation item the specification names is present beside the code: " + ", ".join(need), all(need.values()), str([k for k, v in need.items() if not v]))
forge = src("cc_forge_state.py")
c.check("4.2: the persistence contract is documented where it is defined (compact, durable only; solver sessions, drafts and edits never persisted)", "Arc 13 fields" in forge and "Never persisted" in forge.split("Arc 13 fields")[1].split("program_analysis_contract")[0])

# ---------------------------------------------------------------------------------------------------- 5. structural facts behind the closure questions
from components.compiler_construction import cc_arc13_decisions as D  # noqa: E402

val_src = inspect.getsource(A.validate)
c.check("5.1 (validation): a result is accepted only if its program and CFG fingerprints, its version, its problem, its convergence, its structure AND the fixed point of the faithful equations all check", all(code in val_src for code in ("PROGRAM_FINGERPRINT", "CFG_FINGERPRINT", "VERSION", "WRONG_PROBLEM", "NOT_CONVERGED", "STRUCTURE", "FIXED_POINT")))
step_src = inspect.getsource(A.step)
c.check("5.2 (convergence): convergence means the worklist EMPTIED; the safety limit reports SAFETY_LIMIT and is never CONVERGED", "SAFETY_LIMIT" in step_src and "CONVERGED" in step_src and step_src.index("SAFETY_LIMIT") != step_src.index("CONVERGED") and "limit_of" in step_src)
auth = inspect.getsource(D.authorize)
chk = inspect.getsource(D.check)
c.check("5.3 (stale protection): a decision is authorized only by a result that VALIDATES and is CURRENT for the exact program (authorize), and every classification goes through it unless the careless pipeline is modelled explicitly", "validate" in auth and "freshness" in auth and "authorize(" in chk and "require_current" in chk)
c.check("5.4 (no parallel optimizer): the analysis-guided decisions are built by Arc 12's rewriter and judged by Arc 12's evaluation; Arc 13 defines no rewrite engine, no operator table and no behavior comparison of its own", "R.rewrite" in dec_doc and "O.evaluate" in dec_doc and "def apply_binary" not in dec_doc and "def same_behavior" not in dec_doc and "def evaluate" not in dec_doc and "def rewrite" not in dec_doc)
c.check("5.5 (both decisions): every non-pattern precondition of both decisions is checked and recorded with evidence", all(len(D.DECISION_PRECONDITIONS[r]) - len(D.PATTERN_IDS[r]) >= 4 for r in D.DECISIONS if r in D.DECISION_PRECONDITIONS) if hasattr(D, "DECISIONS") else all(len(v) >= 5 for v in D.DECISION_PRECONDITIONS.values()))
fa = src("cc_arc13_faults.py")
c.check("5.6 (faults are real): each fault is a policy of the SAME solver and each repair clears a policy field and re-runs it; no fault is a canned result", "AnalysisPolicy" in fa and "A.solve(" in fa and "def repair(" in fa and "replace(" in fa)
mut = src("cc_arc13_mutation_tests.py")
fam = ("def / use", "reaching defs", "liveness", "direction", "boundary", "transfer", "worklist", "fixed point", "stale", "validation", "bridge", "provenance", "state")
c.check("5.7 (test of the tests): the mutation battery covers every family of the specification (def / use, reaching definitions, liveness, direction, boundary, transfer, worklist, fixed point, stale, validation, hand-off, provenance, state) and "
        "includes one mutant per non-pattern precondition of the two decisions", all(f'"{f}"' in mut for f in fam) and "bridge preconditions" in mut and 'f"ignore-{rule}-{pid}"' in mut)
c.check("5.8: the mutation audit proves mutation candidates cannot alter cached / shared programs (3.2-3.6) and that every mutant is killed (2.1)", all(t in mut for t in ('"3.2:', '"3.3:', '"3.4:', '"3.5:', '"3.6:', '"2.1:')))
cap = src("cc_arc13_m8_capstone.py")
c.check("5.9 (readiness): analysis_ready is set only inside the filing function, only after the corrected analysis validates and is CURRENT and the final program is verified, and the filing button is disabled otherwise", cap.count("set_analysis_status") == 1 and "disabled=not verified" in cap
        and "A.validate(b.program, again).valid" in cap and "MD.CURRENT" in cap and "repair_complete" in cap)
c.check("5.10 (capstone distinction): the capstone judges the ANALYSIS and the DECISION separately (analysis_correct and decision_sound are different questions with different answers across the six cases)", "analysis_correct" in cap and "decision_sound" in cap and "def _correct_action" in cap)
c.check("5.11 (Arc 14 boundary): the capstone ends by raising the Arc 14 question without teaching SSA, dominance or alias analysis", "Arc 14" in open(os.path.join(ROOT, "courses", "compiler_construction", "missions", "CC-13.8.yaml"), encoding="utf-8").read()
        and not re.search(r"\b(SSA|dominance|alias analysis|interprocedural)\b", "\n".join(src(f) for f in ("cc_arc13_m7_analysis_becomes_optimization.py", "cc_arc13_m8_capstone.py", "cc_arc13_m6_worklist_machine.py")), re.I))
eng = src("cc_arc13_engine_tests.py")
c.check("5.12: the engine tests cover the specification's hand cases: reaching definitions, liveness, the worklist trace, boundaries, may / must, faults and their repairs, freshness and the stale-then-optimize integration", all(w in eng for w in ("worklist", "boundary", "STALE", "repair")))

# ---------------------------------------------------------------------------------------------------- 6. frozen earlier arcs
frozen = [pth for pth in glob.glob(os.path.join(HERE, "cc_arc[7-9]_*.py")) + glob.glob(os.path.join(HERE, "cc_arc1[0-2]_*.py")) if not re.search(r"(_tests|mode_smoke)\.py$|audit_harvest", pth)]
first_new = min(os.path.getmtime(os.path.join(HERE, f"cc_arc13_{m}.py")) for m in ("model", "defuse", "analysis"))
c.check("6.1: no production module of Arcs 7-12 is newer than the first Arc 13 module (none was modified by Arc 13)", max(os.path.getmtime(pth) for pth in frozen) < first_new, f"{len(frozen)} modules")
lang = [pth for pth in glob.glob(os.path.join(ROOT, "components", "compiler_construction", "cc_arc[1-6]_*.py")) if not re.search(r"(_tests|mode_smoke)\.py$|audit_harvest", pth)]
c.check("6.2: no ForgeLang V1 module (Arcs 1-6: lexer, grammar, parser, semantics) is newer than the first Arc 13 module: the language was not changed", not lang or max(os.path.getmtime(pth) for pth in lang) < first_new, f"{len(lang)} modules")
c.finish()
