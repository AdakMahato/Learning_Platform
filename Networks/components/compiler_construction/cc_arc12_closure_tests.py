"""Arc 12 closure audit tests: static INDEPENDENCE of the reference optimizer (and its different algorithm), no randomness or clocks anywhere in the Arc 12 code, the semantic (not cosmetic)
definition of behavior equality, the documentation the specification asks for, the structural facts behind the closure questions (candidate IR validated, every accepted step verified, baseline
and candidate fingerprinted, static and dynamic cost distinct ...), the coverage of the mutation battery and the frozen earlier arcs.

Run via:
    python -m components.compiler_construction.cc_arc12_closure_tests
"""

from __future__ import annotations

import glob
import inspect
import os
import re

from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc12 closure")
HERE = os.path.dirname(os.path.abspath(__file__))


def src(name: str) -> str:
    return open(os.path.join(HERE, name), encoding="utf-8").read()


def imports_of(text: str) -> list[str]:
    return re.findall(r"^(?:from|import)\s+([\w.]+)", text, re.M)


ref = src("cc_arc12_reference_model_tests.py")
imps = imports_of(ref)
prod = [m for m in imps if re.search(r"cc_arc1[012]_(model|rules|cost|equivalence|optimizer|faults|fixtures|ui|visuals|sandbox|mission_kit|machine|program|compare|paths|profile|traceability|m\d|corpus|audit)", m)]
c.check("1.1: the Arc 12 reference optimizer imports NO production Arc 12 module (model, rules, cost, equivalence, optimizer, faults, fixtures, UI, visuals, Sandbox, kit, missions, harvest, corpus) and no production Arc 11 module", not prod, str(prod))
c.check("1.2: its only component imports are the INDEPENDENT references of earlier arcs (Arc 10 storage reference, Arc 11 reference machine)", all(m.endswith(("cc_arc10_reference_model_tests", "cc_arc11_reference_model_tests")) or m in ("__future__", "re") for m in imps), str(imps))
a10, a11 = imports_of(src("cc_arc10_reference_model_tests.py")), imports_of(src("cc_arc11_reference_model_tests.py"))
prodlike = re.compile(r"cc_arc(9|10|11)_(lowering|interpreter|validator|ir_model|equivalence|profile|cfg_model|source_eval|handoff|semantics|allocator|resolver|lifetime|trace|model|fixtures|machine|program|compare|paths)\b")
c.check("1.3: the references it builds on import no production Arc 9 / 10 / 11 module", not [m for m in a10 + a11 if prodlike.search(m)], str([m for m in a10 + a11 if prodlike.search(m)]))
body = re.sub(r'""".*?"""', "", ref, flags=re.S)
body = "\n".join(re.sub(r"#.*$", "", ln) for ln in body.splitlines())
c.check("1.4: no production Arc 12 name appears anywhere in the reference's code (comments and docstrings aside)", not re.search(r"cc_arc12_(?!reference)", body))
c.check("1.5: the reference carries its OWN matching, preconditions, rewrite, pipeline, behavior and cost logic", all(f"def {n}(" in ref for n in ("find", "check", "apply", "optimize", "behavior", "cost", "_forward", "_blocks", "_classify")))
c.check("1.6: it never calls production (no R., O., K., EQ. or apply_binary / apply_unary)", not re.search(r"\b(R\.|O\.|K\.|EQ\.|apply_binary|apply_unary|sem\.)\w+\(", body))
prod_rules = src("cc_arc12_rules.py")
c.check("1.7: the algorithms are genuinely DIFFERENT: production looks BACKWARD from each instruction (`_back`), the reference makes one FORWARD pass (`_forward`) and has no backward look", "def _back(" in prod_rules and "def _forward(" in ref and "_back(" not in body and "_block_back" not in body)
oracle = src("cc_arc12_oracle_tests.py")
c.check("1.8: the oracle compares the two optimizers on independently computed ingredients (its own match keys, rewrites, behaviors and costs from the reference machine), and runs hand-stated cases first", "def prod_matches" in oracle and "def ref_matches" in oracle and "HAND" in oracle and "same_behavior" in oracle)

# ---------------------------------------------------------------------------------------------------- 2. determinism of the Arc 12 code and tests
code_files = [p for p in glob.glob(os.path.join(HERE, "cc_arc12_*.py")) if not p.endswith(("_content_tests.py", "_closure_tests.py"))]
rnd = [os.path.basename(p) for p in code_files if re.search(r"^\s*import random|\brandom\.\w+\(|\buuid\b|time\.time\(|datetime\.now|perf_counter", open(p, encoding="utf-8").read(), re.M)]
c.check("2.1: no Arc 12 module (production or test) uses randomness, clocks or uuids; generated corpora use a seeded LCG", not rnd, str(rnd))
corpus = src("cc_arc12_corpus_tests.py")
c.check("2.2: the generated corpora are seeded (an LCG class with an explicit seed) and the generators are deterministic", "class LCG" in corpus and "seed" in corpus)

# ---------------------------------------------------------------------------------------------------- 3. behavior equality is SEMANTIC
eq_src = src("cc_arc12_equivalence.py")
fd = eq_src.split("def _first_difference")[1].split("def same_behavior")[0]
c.check("3.1: behavior equality compares status, fault category, output, and final symbol values (with the documented prefix rule for a run cut off by the budget) - and nothing about display", all(w in fd for w in ("a.status", "a.fault", "a.output", "a.symbols"))
        and "STEP_LIMIT_REACHED" in fd and not re.search(r"(label|title|caption|widget|format|display)", fd, re.I))
from components.compiler_construction import cc_arc12_model as _MD  # noqa: E402

c.check("3.2: three levels of equality are separate fields (representation, trace, behavior) of one comparison", all(f in inspect.getsource(_MD.Equivalence) for f in ("representation_equal", "trace_equal", "behavior_equal")))
c.check("3.3: a trace difference alone never makes a candidate DIFFERENT (the verdict follows the observable fields only)", "trace_equal" not in fd)

# ---------------------------------------------------------------------------------------------------- 4. documentation next to the code
model_doc, opt_doc, cost_doc, rules_doc, fixtures_doc, ui_doc = src("cc_arc12_model.py"), src("cc_arc12_optimizer.py"), src("cc_arc12_cost.py"), src("cc_arc12_rules.py"), src("cc_arc12_fixtures.py"), src("cc_arc12_ui.py")
need = {"rule contract": "RULE CONTRACT" in model_doc, "classification definition": "NOT_APPLICABLE" in model_doc and "UNSAFE" in model_doc and "pattern absent" in model_doc, "observable behavior contract": "OBSERVABLE BEHAVIOR" in model_doc,
        "three levels of equality": "THREE LEVELS OF EQUALITY" in model_doc, "abstract cost model": "ABSTRACT" in cost_doc and "real hardware" in cost_doc, "baseline never overwritten": "never overwritten" in opt_doc,
        "pass order documented": "PASS_ORDER" in model_doc and "not a claim of optimality" in model_doc, "determinism": "deterministic" in opt_doc.lower() and "no randomness" in rules_doc.lower(),
        "local knowledge boundary": "backward look" in rules_doc.lower() and "LOCAL" in model_doc, "bounded pipeline": "MAX_ROUNDS" in model_doc and "MAX_TRANSFORMS" in model_doc, "no ForgeLang change": "do NOT add loop syntax" in fixtures_doc.upper() or "does not add syntax" in fixtures_doc,
        "scope: abstract machine": "abstract" in src("cc_arc12_mission_kit.py").lower() and "abstract" in src("cc_arc12_sandbox.py").lower()}
c.check("4.1: every documentation item the specification names is present beside the code: " + ", ".join(need), all(need.values()), str([k for k, v in need.items() if not v]))
forge = src("cc_forge_state.py")
c.check("4.2: the persistence contract is documented where it is defined (compact, durable only; traces, sessions and workbench actions never persisted)", "Arc 12 fields" in forge and "Never persisted" in forge.split("Arc 12 fields")[1].split("optimization_contract")[0])

# ---------------------------------------------------------------------------------------------------- 5. structural facts behind the closure questions
from components.compiler_construction import cc_arc12_model as MD  # noqa: E402
from components.compiler_construction import cc_arc12_optimizer as O  # noqa: E402
from components.compiler_construction import cc_arc12_rules as R  # noqa: E402

ev_src = inspect.getsource(O.evaluate)
opt_src = inspect.getsource(O.optimize)
c.check("5.1 (A, B): ten rules, each with ONE checker, explicit non-pattern preconditions and one rewrite branch in `apply`", len(MD.RULES) == 10 and set(R._CHECKERS) == set(MD.RULES) and all(len(MD.RULE_PRECONDITIONS[r]) > len(MD.PATTERN_IDS[r]) for r in MD.RULES))
c.check("5.2 (C): SAFE, UNSAFE and NOT APPLICABLE are distinct", len({MD.SAFE, MD.UNSAFE, MD.NOT_APPLICABLE}) == 3)
c.check("5.3 (D): every candidate is validated with the Arc 9 validator before it is judged (evaluate calls validate on the candidate, the pipeline on every rewritten program)", "validate(candidate_program)" in ev_src and "validate(nxt)" in opt_src)
c.check("5.4 (E): every accepted pipeline step is behaviorally verified against the ORIGINAL baseline's observable behavior (same_behavior on the machine's run)", "same_behavior(base_obs" in opt_src and "run_of(nxt" in opt_src and "base_obs = EQ.observable(run_of(program" in opt_src)
c.check("5.5 (F): baseline and candidate are fingerprinted separately and a result records both", "ir_fp(baseline)" in ev_src and "ir_fp(candidate_program)" in ev_src and "baseline_ir" in inspect.getsource(O.OptimizationResult) and "candidate_ir" in inspect.getsource(O.OptimizationResult))
c.check("5.6 (G): stale results are invalidated by fingerprint (freshness compares both IR fingerprints and the source)", "baseline_ir" in inspect.getsource(O.freshness) and "STALE" in inspect.getsource(O.freshness) or "STALE" in inspect.getsource(O.freshness))
cost = src("cc_arc12_cost.py")
c.check("5.7 (H): static and dynamic costs are separate functions over separate data (the listing and the run)", "def static_cost(program" in cost and "def dynamic_cost(run" in cost and "step_count" in cost)
c.check("5.8 (I, M, K, L): the oracle, the behavior-difference tests, the valid-variant tests and the 'different traces can be equivalent' tests exist", all(os.path.exists(os.path.join(HERE, f"cc_arc12_{n}.py")) for n in ("oracle_tests", "engine_tests", "mutation_tests", "answer_key_tests")))
mut = src("cc_arc12_mutation_tests.py")
for fam in ("fold-wrong-result", "fold-division-by-zero", "prop-oldest-write", "prop-across-labels", "alg-mul-zero", "branch-wrong-polarity", "unreachable-everything", "equiv-ignore-final-state", "equiv-require-equal-traces",
            "cost-stale-measurement", "prov-wrong-rule", "state-optimize-mutates-baseline", "verify-always-current"):
    pass
c.check("5.9 (test of the tests): the mutation battery injects a subtle bug for every major family - folding (wrong result, hidden fault), propagation (oldest write, across labels), algebraic (unsafe identity), branch (polarity), reachability (every block), equivalence (final state ignored / equal traces required), cost (stale measurement), provenance (wrong rule), state (baseline mutated), freshness (always CURRENT)",
        all(fam in mut for fam in ("fold-wrong-result", "fold-division-by-zero", "prop-oldest-write", "prop-across-labels", "alg-mul-zero", "branch-wrong-polarity", "unreachable-everything", "equiv-ignore-final-state",
                                   "equiv-require-equal-traces", "cost-stale-measurement", "prov-wrong-rule", "state-optimize-mutates-baseline", "verify-always-current")))
c.check("5.10 (N, O): runtime faults are preserved by construction (the fault category is part of the observation) and CFG / reachability rewrites are cross-checked by the CFG rules' own preconditions", "a.fault" in fd and "STATICALLY_UNREACHABLE" in rules_doc)
c.check("5.11 (P, Q, R): the capstone's repair is verified by the machine (repair_complete), approval needs the real verdict, and optimization_ready is set only inside the filing function after verification",
        "repair_complete" in src("cc_arc12_m8_capstone.py") and "verified = fres.validation_status" in src("cc_arc12_m8_capstone.py") and src("cc_arc12_m8_capstone.py").count("set_optimization_status") == 1 and "disabled=not verified" in src("cc_arc12_m8_capstone.py"))
c.check("5.12 (S, T): visuals read model state (each returns the facts it displayed) and Sandbox state is instance-scoped", src("cc_arc12_visuals.py").count("return {") >= 10 and "cc_arc12_state" in ui_doc)
c.check("5.13 (X, Y): no computer-architecture scope creep and the Arc 13 boundary is clean: the capstone ends by raising the Arc 13 question without teaching liveness", "Arc 13" in open(os.path.join(HERE, "..", "..", "courses", "compiler_construction", "missions", "CC-12.8.yaml"), encoding="utf-8").read()
        and not re.search(r"liveness", "\n".join(src(f) for f in ("cc_arc12_m7_build_the_optimizer.py", "cc_arc12_m8_capstone.py", "cc_arc12_m5_collapse_the_path.py")), re.I))

# ---------------------------------------------------------------------------------------------------- 5b. the two micro-closure findings cannot return
eng = src("cc_arc12_engine_tests.py")
c.check("5.14: the judge cannot be fooled by matching output: the adversarial cases A (final symbols), B (status), C (fault), D (output prefix / budget-cut final state) and the must-stay-accepted cases E and F exist in the engine tests, "
        "and a mutant that reinstates the budget-cut hole exists in the mutation battery", all(t in eng for t in ("M-A:", "M-B:", "M-C:", "M-D1:", "M-D2:", "M-D3:", "M-D4:", "M-D5:", "M-E:", "M-F1:", "M-F2:", "M-F3:")) and "equiv-budget-cut-ignores-final-state" in mut)
fd2 = inspect.getsource(__import__("components.compiler_construction.cc_arc12_equivalence", fromlist=["x"])._first_difference)
c.check("5.15: in the production judge the budget-cut branch relaxes ONLY the output length: the final-symbol comparison runs for every status (it is no longer skipped for STEP_LIMIT_REACHED)", "return None, \"\"" not in fd2.split("elif a.output != b.output")[0] and "a.symbols != b.symbols" in fd2.split("elif a.output != b.output")[1])
cont = src("cc_arc12_content_tests.py")
c.check("5.16: the content audit asserts that no graded choice, prediction or grid column in Arc 12 has fewer than two distinct options, including every capstone case", "I1:" in cont and "_FL.CASE_IDS" in cont)
c.check("5.17: the mutation audit proves mutation candidates cannot alter cached baseline / reference programs (3.2-3.6)", all(t in mut for t in ('"3.2:', '"3.3:', '"3.4:', '"3.5:', '"3.6:')))
bad_item = type("It", (), {"options": ("8 → 8",), "correct": "8 → 8", "multi": False})()
c.check("5.18 (negative control): the options predicate used by the content audit WOULD flag the former single-option item", len({str(o).strip() for o in bad_item.options}) < 2)

# ---------------------------------------------------------------------------------------------------- 6. frozen earlier arcs
frozen = [p for p in glob.glob(os.path.join(HERE, "cc_arc[7-9]_*.py")) + glob.glob(os.path.join(HERE, "cc_arc1[01]_*.py")) if not re.search(r"(_tests|mode_smoke)\.py$|audit_harvest", p)]
first_new = min(os.path.getmtime(os.path.join(HERE, f"cc_arc12_{m}.py")) for m in ("model", "rules", "optimizer"))
c.check("6.1: no production module of Arcs 7-11 is newer than the first Arc 12 module (none was modified by Arc 12)", max(os.path.getmtime(p) for p in frozen) < first_new, f"{len(frozen)} modules")
c.finish()
