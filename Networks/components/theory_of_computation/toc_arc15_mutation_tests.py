"""Arc 15 mutation battery. Each MUTANT deliberately breaks one rule of the production engines (or of the Case File) in-process, then the real test
suites are run against the broken code; a mutant that no test notices SURVIVES, and a surviving mutant fails this battery. The unmutated code must
pass first, so a kill is a real detection and not noise.

Families: bounded-run bookkeeping (1), bounded observation sold as proof (2, 5), decider totality analysis (3, 4), scheduling and dovetailing
(6-10), the diagonal construction and its proof pieces (11-13), reduction checks and the HALT-to-A_TM construction (14-18), honest PCP search
(19-20), Rice experiments (21-22), the boundary map (23), and the Case File's claim history and dossier (24-25).

Run via:  python -m components.theory_of_computation.toc_arc15_mutation_tests
"""

from __future__ import annotations

import contextlib
import dataclasses
import io
import sys

from components.theory_of_computation import case_file as cf
from components.theory_of_computation import toc_arc15_engine_tests as et
from components.theory_of_computation import toc_arc15_machines as am
from components.theory_of_computation import toc_arc15_state_tests as stt
from components.theory_of_computation import toc_computability_boundary as bd
from components.theory_of_computation import toc_decidability_model as dm
from components.theory_of_computation import toc_diagonalization as dg
from components.theory_of_computation import toc_dovetailing as dv
from components.theory_of_computation import toc_pcp_model as pcp
from components.theory_of_computation import toc_reduction_model as red
from components.theory_of_computation import toc_rice_model as rice
from components.theory_of_computation import toc_tm_model as tm

ENGINE_TESTS = ("test_machines", "test_workshop", "test_loop_proof_and_strategy", "test_dovetail", "test_diagonal", "test_reduction", "test_pcp", "test_rice", "test_boundary", "test_chomsky")


def run_engine() -> int:
    et._passed = et._failed = 0
    with contextlib.redirect_stdout(io.StringIO()):
        for name in ENGINE_TESTS:
            try:
                getattr(et, name)()
            except Exception:
                et._failed += 1
    return et._failed


def run_state() -> int:
    stt._passed = stt._failed = 0
    with contextlib.redirect_stdout(io.StringIO()):
        for name in ("test_mutators", "test_dossier_sections", "test_dossier_lists"):
            try:
                getattr(stt, name)()
            except Exception:
                stt._failed += 1
    return stt._failed


# ---------------------------------------------------------------------------------------------------- the mutants: (name, [(module, attribute, factory(original) -> replacement)], runner)
def _bound_minus_one(orig):
    return lambda m, w, bound=60: orig(m, w, max(bound - 1, 0))


def _nohalt_is_yes(orig):
    return lambda machine, w, n_steps: "YES" if am.observe(machine, w, n_steps)[0] != am.STATUS_REJECT else "NO"


def _stay_ignored(orig):
    return lambda key, rules: orig(key, {c: ("REJECT" if a == "STAY" else a) for c, a in rules.items()})


def _blank_cycle_ignored(orig):
    def f(key, rules):
        ok, why = orig(key, rules)
        return (True, why) if (not ok and "past the end" in why) else (ok, why)
    return f


def _bounded_as_proof(orig):
    def f(machine, w, bound=400):
        r = orig(machine, w, bound)
        return dm.LoopProof(True, 0, bound, "bounded run treated as proof") if (not r.proved and "bounded observation" in r.reason) else r
    return f


def _pattern_ignored(orig):
    return lambda a, b, w, pattern="AB", budget=200: orig(a, b, w, "A", budget)


def _fair_always(orig):
    return lambda pattern: True


def _sequential_is_dovetail(orig):
    return lambda a, b, w, budget=200: dv.race(a, b, w, "AB", budget)


def _swap_steps(orig):
    def f(a, b, w, pattern="AB", budget=200):
        r = orig(a, b, w, pattern, budget)
        return dataclasses.replace(r, steps_a=r.steps_b, steps_b=r.steps_a)
    return f


def _construction_identity(orig):
    return lambda prediction: prediction


def _conclusion_free(orig):
    def f(prediction, claimed):
        res = orig(prediction, claimed)
        res["conclusion"] = True
        return res
    return f


def _halts_truth_bounded(orig):
    def f(key, w):
        return dg.HALTS if am.observe(am.machine(key), w, 5)[0] != am.STATUS_NO_HALT else dg.DOES_NOT_HALT
    return f


def _direction_unchecked(orig):
    def f(mapping_key, claim_source, claim_target, conclusion):
        m = red.MAPPINGS[mapping_key]
        return orig(mapping_key, m.source, m.target, "target_decidable")
    return f


def _computability_unchecked(orig):
    def f(*args):
        v = orig(*args)
        return dataclasses.replace(v, status=red.VALID_REDUCTION, first_problem="", computable_ok=True, membership_ok=True) if v.status == red.NONCOMPUTABLE_MAPPING else v
    return f


def _membership_unchecked(orig):
    def f(*args):
        v = orig(*args)
        return dataclasses.replace(v, status=red.VALID_REDUCTION, first_problem="", membership_ok=True, counterexample=None) if v.status == red.MEMBERSHIP_NOT_PRESERVED else v
    return f


def _compose_always_computable(orig):
    def f(first, second):
        m = orig(first, second)
        return dataclasses.replace(m, computable=True)
    return f


def _no_undefined_redirect(orig):
    def f(machine, w):
        n = orig(machine, w)
        own = {(f"m_{t.from_state}" if t.from_state not in (machine.accept_state, machine.reject_state) else "n_accept", t.read_symbol, t.write_symbol, t.direction,
                f"m_{t.to_state}" if t.to_state not in (machine.accept_state, machine.reject_state) else "n_accept") for t in machine.transitions}
        kept = [t for t in n.transitions if not (t.from_state.startswith("m_") and t.to_state == "n_accept" and (t.from_state, t.read_symbol, t.write_symbol, t.direction, t.to_state) not in own)]
        return dataclasses.replace(n, transitions=kept)
    return f


def _frontier_off_by_one(orig):
    return lambda instance, depth, first_index=None, node_budget=200000: orig(instance, max(depth - 1, 1), first_index, node_budget)


def _truncated_as_none(orig):
    def f(*args, **kwargs):
        o = orig(*args, **kwargs)
        return dataclasses.replace(o, status=pcp.NO_SOLUTION_FOUND_WITHIN_BOUND, truncated=False) if o.status == pcp.SEARCH_TRUNCATED else o
    return f


def _rewrites_do_nothing_rename(orig):
    return lambda m, mapping: m


def _rewrites_do_nothing_add(orig):
    return lambda m, count=2: m


def _nontrivial_positive_only(orig):
    def f(key):
        e = orig(key)
        nt = e.positive_holds is True
        return dataclasses.replace(e, nontrivial=nt, rice_applies=e.semantic and nt)
    return f


def _boundary_unrecognizable_inside(orig):
    return lambda key, cls: True if (bd.PROBLEMS_15_8[key].level == bd.NOT_RECOGNIZABLE and cls == "RECOGNIZABLE") else orig(key, cls)


def _contracting_ignored(orig):
    return lambda productions, start="S": "TYPE_1" if orig(productions, start) == "TYPE_0" else orig(productions, start)


def _containment_reversed(orig):
    return lambda inner, outer: bd.CHOMSKY_ORDER.index(inner) >= bd.CHOMSKY_ORDER.index(outer)


def _claim_overwrites(orig):
    def f(case_id, stage, claim, status):
        rows = cf._investigation(case_id)["claims"]
        rows[:] = [{"stage": stage, "claim": claim, "status": status}]
    return f


def _render_drops_fields(orig):
    return lambda inv: orig({**inv, "race": {k: v for k, v in inv["race"].items() if k in ("schedule", "winner")}, "reductions": []})


MUTANTS = [
    ("01 bounded observation off by one", [(am, "observe", _bound_minus_one)], run_engine),
    ("02 'no halt' sold as a YES answer", [(dm, "strategy_answer", _nohalt_is_yes)], run_engine),
    ("03 totality analysis ignores STAY loops", [(dm, "static_totality", _stay_ignored)], run_engine),
    ("04 totality analysis ignores blank-tail cycles", [(dm, "static_totality", _blank_cycle_ignored)], run_engine),
    ("05 a bounded run is accepted as a loop proof", [(dm, "loop_proof", _bounded_as_proof)], run_engine),
    ("06 the schedule pattern is ignored", [(dv, "race", _pattern_ignored)], run_engine),
    ("07 fairness check always says fair", [(dv, "schedule_is_fair", _fair_always)], run_engine),
    ("08 sequential execution is really dovetailing", [(dv, "sequential", _sequential_is_dovetail)], run_engine),
    ("09 race swaps the two machines' step counts", [(dv, "race", _swap_steps)], run_engine),
    ("10 fair schedules lose the second machine (pattern truncated)", [(dv, "race", lambda orig: (lambda a, b, w, pattern="AB", budget=200: orig(a, b, w, pattern[0], budget)))], run_engine),
    ("11 D's construction rule does not reverse the prediction", [(dg, "construction_rule", _construction_identity)], run_engine),
    ("12 the theorem is accepted before the pieces are right", [(dg, "check_proof_pieces", _conclusion_free)], run_engine),
    ("13 halting ground truth taken from a short bounded run", [(dg, "halts_truth", _halts_truth_bounded)], run_engine),
    ("14 reduction direction is never checked", [(red, "evaluate_reduction", _direction_unchecked)], run_engine),
    ("15 reduction computability is never checked", [(red, "evaluate_reduction", _computability_unchecked)], run_engine),
    ("16 membership preservation is never checked", [(red, "evaluate_reduction", _membership_unchecked)], run_engine),
    ("17 a composition is always computable", [(red, "compose_mappings", _compose_always_computable)], run_engine),
    ("18 HALT <=m A_TM forgets undefined-transition halts", [(red, "build_halt_to_atm_machine", _no_undefined_redirect)], run_engine),
    ("19 PCP frontier counts the wrong depth", [(pcp, "frontier", _frontier_off_by_one)], run_engine),
    ("20 a truncated PCP search is reported as 'none found'", [(pcp, "explore", _truncated_as_none)], run_engine),
    ("21 description-only rewrites change nothing (Rice semantic test blind)", [(am, "rename_states", _rewrites_do_nothing_rename), (am, "add_unreachable_states", _rewrites_do_nothing_add)], run_engine),
    ("22 nontriviality needs only a positive example", [(rice, "run_experiment", _nontrivial_positive_only)], run_engine),
    ("23 the boundary map puts NOT_RECOGNIZABLE inside RECOGNIZABLE", [(bd, "belongs_to", _boundary_unrecognizable_inside)], run_engine),
    ("26 a contracting (erasing) rule is not noticed, so Type-0 grammars pass as Type-1", [(bd, "classify_grammar_form", _contracting_ignored)], run_engine),
    ("27 the Chomsky containment arrow is reversed", [(bd, "chomsky_contains", _containment_reversed)], run_engine),
    ("24 the claim history overwrites instead of appending", [(cf, "record_arc15_claim", _claim_overwrites)], run_state),
    ("25 the dossier drops fields that were written", [(cf, "_render_arc15_investigation", _render_drops_fields)], run_state),
]


def main() -> int:
    base_e, base_s = run_engine(), run_state()
    print(f"baseline (no mutation): engine failures {base_e}, state failures {base_s}")
    if base_e or base_s:
        print("The unmutated code must pass before a mutation can mean anything.")
        return 1
    survivors = []
    for name, patches, runner in MUTANTS:
        originals = [(mod, attr, getattr(mod, attr)) for mod, attr, _ in patches]
        try:
            for mod, attr, factory in patches:
                setattr(mod, attr, factory(getattr(mod, attr)))
            failures = runner()
        finally:
            for mod, attr, orig in originals:
                setattr(mod, attr, orig)
        status = "KILLED" if failures else "SURVIVED"
        print(f"  {status:8} {name}  ({failures} failing checks)")
        if not failures:
            survivors.append(name)
    after_e, after_s = run_engine(), run_state()
    print(f"after restoring everything: engine failures {after_e}, state failures {after_s}")
    print(f"\n{len(MUTANTS) - len(survivors)}/{len(MUTANTS)} mutants killed" + (f"; SURVIVORS: {survivors}" if survivors else ""))
    return 1 if survivors or after_e or after_s else 0


if __name__ == "__main__":
    sys.exit(main())
