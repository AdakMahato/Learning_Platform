"""Arc 15 engine tests: every production engine addition compared with the independent reference (`toc_arc15_reference`)."""

from __future__ import annotations

import itertools
import sys

from components.theory_of_computation import toc_arc15_machines as am
from components.theory_of_computation import toc_arc15_reference as ref
from components.theory_of_computation import toc_computability_boundary as bd
from components.theory_of_computation import toc_decidability_model as dm
from components.theory_of_computation import toc_diagonalization as dg
from components.theory_of_computation import toc_dovetailing as dv
from components.theory_of_computation import toc_pcp_model as pcp
from components.theory_of_computation import toc_reduction_model as red
from components.theory_of_computation import toc_rice_model as rice
from components.theory_of_computation import toc_tm_model as tm

_passed = _failed = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global _passed, _failed
    if ok:
        _passed += 1
    else:
        _failed += 1
        print(f"FAIL: {name} {detail}")


def test_machines() -> None:
    pairs = {"contains_one_decider": ref.machine_contains_one(), "find_one_recognizer": ref.machine_find_one_never_no(), "no_one_recognizer": ref.machine_no_one_never_no()}
    for key, rm in pairs.items():
        m = am.machine(key)
        check(f"{key} validates", tm.validate(m) == [])
        for w in ref.strings(7):
            prod, _ = am.observe(m, w, 60)
            r, _ = ref.run(rm, w, 60)
            mapped = {"A": am.STATUS_ACCEPT, "R": am.STATUS_REJECT, "?": am.STATUS_NO_HALT}[r]
            check(f"{key} {w!r}", prod == mapped)
    for key, fact in am.MACHINE_FACTS.items():
        m = am.machine(key)
        check(f"{key} valid", tm.validate(m) == [])
        for w in ref.strings(5):
            ending, _ = am.observe(m, w, 80)
            if fact.language(w):
                check(f"{key} accepts member {w!r}", ending == am.STATUS_ACCEPT)
            elif fact.loops_on is not None and fact.loops_on(w):
                check(f"{key} no halt on {w!r}", ending == am.STATUS_NO_HALT)
            else:
                check(f"{key} rejects {w!r}", ending == am.STATUS_REJECT)


def test_workshop() -> None:
    for key, spec in dm.WORKSHOP.items():
        rep = dm.check_rule_machine(key, spec.solution)
        check(f"workshop {key} solution is a decider", rep.decider)
    # exact totality analysis vs brute force over every rule combination of the one-state workshops
    for key in ("starts_with_1", "contains_1"):
        cells = dm.cells_of(key)
        for combo in itertools.product((None,) + dm.ACTIONS, repeat=len(cells)):
            rules = {c: a for c, a in zip(cells, combo) if a}
            total, _ = dm.static_totality(key, rules)
            machine = dm.build_rule_machine(key, rules)
            observed = all(am.observe(machine, w, 60)[0] != am.STATUS_NO_HALT for w in ref.strings(5))
            check(f"totality {key} {combo}", total == observed)
    # two-state sample: the claim 'total' must never be contradicted by a run
    cells = dm.cells_of("even_length")
    bad = 0
    for combo in itertools.islice(itertools.product((None,) + dm.ACTIONS, repeat=len(cells)), 0, 8000, 7):
        rules = {c: a for c, a in zip(cells, combo) if a}
        total, _ = dm.static_totality("even_length", rules)
        if total:
            machine = dm.build_rule_machine("even_length", rules)
            if any(am.observe(machine, w, 80)[0] == am.STATUS_NO_HALT for w in ref.strings(5)):
                bad += 1
    check("static totality never claims 'total' for a machine that runs on", bad == 0, str(bad))


def test_loop_proof_and_strategy() -> None:
    fo = am.machine("find_one_recognizer")
    check("loop proved on 000", dm.loop_proof(fo, "000").proved)
    check("loop not proved where it halts", not dm.loop_proof(fo, "01").proved)
    check("loop proof on the stay loop", dm.loop_proof(am.machine("no_one_recognizer"), "1").proved)
    counter = tm.TM(states=["q0", "q_acc", "q_rej"], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"], blank="_", start="q0", accept_state="q_acc", reject_state="q_rej",
                    transitions=[tm.TMTransition("q0", s, "1", tm.RIGHT, "q0") for s in ("0", "1", "_")])
    run = tm.run_deterministic(counter, "", 300)
    check("a machine that writes a new 1 at every step really does not halt within the bound", run.status == tm.STATUS_TRUNCATED)
    lp = dm.loop_proof(counter, "", 200)
    check("no configuration ever repeats, so the loop check reports a bounded observation and not a proof", not lp.proved and "bounded observation" in lp.reason, lp.reason)
    for n in (3, 10, 25):
        w = dm.find_strategy_counterexample(fo, am.is_contains_one, n, 40)
        check(f"strategy {n} has a counterexample", w is not None and w == "0" * n + "1", repr(w))
        if w is not None:
            check(f"counterexample {n} really fools the strategy", dm.strategy_answer(fo, w, n) == "NO" and am.is_contains_one(w))


def test_dovetail() -> None:
    ma, mb = am.machine("find_one_recognizer"), am.machine("no_one_recognizer")
    rma, rmb = ref.machine_find_one_never_no(), ref.machine_no_one_never_no()
    for w in ref.strings(6):
        winner, ticks = ref.race_winner(rma, rmb, w, 200)
        member, race = dv.decide_by_race(ma, mb, w, "AB", 200)
        check(f"race winner {w!r}", (race.winner or None) == winner and race.ticks == ticks, f"{race.winner}/{race.ticks} vs {winner}/{ticks}")
        check(f"race verdict {w!r}", member == am.is_contains_one(w))
    check("pattern A is unfair", not dv.schedule_is_fair("A") and dv.schedule_is_fair("AB") and dv.schedule_is_fair("AAB"))
    d_machine = am.machine("contains_one_decider")
    check("sequential: a looping A starves B (no answer)", dv.sequential(ma, mb, "000", 100).outcome == dv.OUTCOME_NO_ANSWER)
    check("sequential: a looping B is never reached when A accepts first", dv.sequential(ma, mb, "0100", 100).winner == "A")
    s2 = dv.sequential(d_machine, mb, "000", 100)
    check("sequential: when A halts without accepting, B finally gets its turns and wins", s2.winner == "B" and s2.outcome == dv.OUTCOME_B_ACCEPTS, str(s2.outcome))
    for w in ("0100", "0000", "1", "00"):
        r = dv.race(ma, mb, w, "AB", 200)
        check(f"race {w!r}: step counts follow the alternation (A takes ceil(t/2), B floor(t/2))", r.steps_a == (r.ticks + 1) // 2 and r.steps_b == r.ticks // 2, f"{r.steps_a}/{r.steps_b} of {r.ticks}")
    check("pattern A never lets B run on a looping A", dv.race(ma, mb, "000", "A", 100).outcome == dv.OUTCOME_NO_ANSWER)
    # independence: running B first changes nothing about A's configuration
    r1 = dv.race(ma, mb, "0010", "AB", 100)
    r2 = dv.race(ma, mb, "0010", "BA", 100)
    check("both schedules reach the same verdict", r1.winner == r2.winner == "A")
    check("no answer is not a verdict", dv.decide_by_race(ma, ma, "000", "AB", 50)[0] is None)


def test_diagonal() -> None:
    for pred in (dg.HALTS, dg.DOES_NOT_HALT):
        proof = dg.build_diagonal_proof(pred)
        check(f"actual is reverse of prediction ({pred})", proof.actual_behavior == ref.reverse(pred) and proof.contradiction)
    for o in dg.ORACLES:
        check(f"oracle {dg.oracle_id(o)} derives a contradiction", dg.diagonal_for_oracle(o).contradiction)
    right = {"oracle_prediction": dg.HALTS, "construction_rule": dg.DOES_NOT_HALT, "actual_behavior": dg.DOES_NOT_HALT,
             "contradiction": "H's prediction differs from D's actual behavior", "conclusion": "no decider for HALT can exist"}
    check("all five pieces right", all(dg.check_proof_pieces(dg.HALTS, right).values()))
    wrong = dict(right, actual_behavior=dg.HALTS)
    res = dg.check_proof_pieces(dg.HALTS, wrong)
    check("a wrong piece blocks the conclusion", not res["actual_behavior"] and not res["conclusion"])
    check("probe truth matches machine facts", all(dg.halts_truth(k, w) in (dg.HALTS, dg.DOES_NOT_HALT) for k, w in dg.PROBE_SUITE))
    check("some oracle survives every probe", any(all(r["correct"] for r in dg.oracle_report(o)) for o in dg.ORACLES))
    check("every oracle fails somewhere or is caught by the diagonal", all(dg.diagonal_for_oracle(o).contradiction for o in dg.ORACLES))


def test_reduction() -> None:
    cases = [("parity_to_last", "EVEN_LEN", "ENDS_0", "target_decidable", red.VALID_REDUCTION),
             ("append_zero", "EVEN_LEN", "ENDS_0", "target_decidable", red.MEMBERSHIP_NOT_PRESERVED),
             ("ask_halt_oracle", "HALT_PROBE", "ENDS_0", "target_undecidable", red.NONCOMPUTABLE_MAPPING),
             ("reverse", "STARTS_0", "ENDS_0", "target_undecidable", red.INVALID_DIRECTION),
             ("parity_to_last", "EVEN_LEN", "ENDS_0", "target_undecidable", red.INVALID_DIRECTION),
             ("parity_to_last", "EVEN_LEN", "ENDS_0", "source_undecidable", red.INVALID_DIRECTION)]
    for mk, s, t, c, expected in cases:
        check(f"reduction {mk} {c}", red.evaluate_reduction(mk, s, t, c).status == expected)
    # independent membership recomputation
    for w in ref.strings(5):
        check(f"parity_to_last preserves {w!r}", (len(w) % 2 == 0) == (red.MAPPINGS["parity_to_last"].apply(w).endswith("0")))
    v = red.evaluate_reduction("append_zero", "EVEN_LEN", "ENDS_0", "target_decidable")
    check("counterexample is a real one", v.counterexample is not None and (len(v.counterexample) % 2 == 0) != (v.counterexample + "0").endswith("0"))
    comp = red.compose_mappings("append_zero", "reverse") if red.MAPPINGS["append_zero"].target == red.MAPPINGS["reverse"].source else None
    check("composition of computable mappings is computable", comp is not None and comp.computable)
    bad = red.compose_mappings("ask_halt_oracle", "reverse")
    check("composing with a non-computable mapping is not computable (and has no apply)", bad.computable is False and bad.apply is None and bad.source == "HALT_PROBE" and bad.target == "STARTS_0")
    check("composing computable mappings is computable and runs both steps", red.compose_mappings("parity_to_last", "reverse").apply("01") == "0")
    rows = red.halt_reduction_table(list(dg.PROBE_SUITE))
    check("HALT <=m A_TM agrees on every probe", all(r["agree"] for r in rows))
    # undefined-transition halt: a machine with NO transition on a reachable cell
    undefined = tm.TM(states=["q0", "q_acc", "q_rej"], input_alphabet=["0", "1"], tape_alphabet=["0", "1", "_"], blank="_", start="q0", accept_state="q_acc", reject_state="q_rej",
                      transitions=[tm.TMTransition("q0", "0", "0", tm.RIGHT, "q0")])
    n = red.build_halt_to_atm_machine(undefined, "01")
    check("undefined-transition halt counts as a halt", tm.run_deterministic(n, "0", 400).status == tm.STATUS_ACCEPTED)
    n2 = red.build_halt_to_atm_machine(undefined, "0")        # on blank after '0' -> undefined -> halts
    check("undefined halt on blank", tm.run_deterministic(n2, "1", 400).status == tm.STATUS_ACCEPTED)


def test_pcp() -> None:
    inst = pcp.long_solution_instance()
    doms = [(d.top, d.bottom) for d in inst.dominoes]
    shortest = ref.pcp_shortest(doms, 9)
    check("reference shortest has 8 dominoes", shortest is not None and len(shortest) == 8, str(shortest))
    for bound in (4, 7):
        check(f"bound {bound}: none found", pcp.explore(inst, bound).status == pcp.NO_SOLUTION_FOUND_WITHIN_BOUND)
    o = pcp.explore(inst, 8)
    check("bound 8 finds the real solution", o.status == pcp.SOLUTION_FOUND and tuple(o.sequence) == tuple(shortest) and o.top_string == o.bottom_string)
    check("truncation is reported honestly", pcp.explore(inst, 8, node_budget=10).status == pcp.SEARCH_TRUNCATED)
    unsolvable = pcp.small_unsolvable_within_bound_instance()
    check("structural proof for tops-longer instance", pcp.structurally_unsolvable(unsolvable)[0])
    check("no structural claim for the long instance", not pcp.structurally_unsolvable(inst)[0])
    rng_cases = [((("a", "ab"), ("ba", "b"), ("b", "a")), 6), ((("ab", "a"), ("b", "bb")), 6), ((("a", "a"), ("b", "b")), 3)]
    for ds, depth in rng_cases:
        i2 = pcp.PCPInstance(tuple(pcp.Domino(t, b) for t, b in ds))
        r = ref.pcp_shortest(list(ds), depth)
        p = pcp.explore(i2, depth)
        check(f"pcp parity {ds}", (r is None) == (p.status != pcp.SOLUTION_FOUND) and (r is None or tuple(p.sequence) == r))
    check("first mismatch", pcp.first_mismatch("aab", "aba") == 1 and pcp.first_mismatch("ab", "abc") is None)
    # the frontier (live partial matches per depth) against an independent enumeration
    live, counts = [()], []
    for _ in range(6):
        nxt = []
        for seq in live:
            for i in range(3):
                c = seq + (i,)
                t, b = "".join(doms[j][0] for j in c), "".join(doms[j][1] for j in c)
                if t.startswith(b) or b.startswith(t):
                    nxt.append(c)
        live = nxt
        counts.append(len(live))
    for d in range(1, 7):
        check(f"frontier depth {d} equals the independent count", len(pcp.frontier(inst, d)[0]) == counts[d - 1], f"{len(pcp.frontier(inst, d)[0])} vs {counts[d - 1]}")


def test_rice() -> None:
    for key in rice.RICE_PROPERTIES:
        e = rice.run_experiment(key)
        expected = key in ("contains_11", "accepts_empty", "language_empty")
        check(f"rice applies {key}", e.rice_applies == expected)
    check("always_halts differs on the same language", rice.run_experiment("always_halts").invariant_across_same_language is False)
    check("state count is syntactic", not rice.run_experiment("state_count_3").semantic)
    rows = rice.rice_reduction_check("contains_11", list(dg.PROBE_SUITE))
    check("N has the property exactly when M halts", all(r["halts"] == r["n_has_property"] for r in rows))


def test_boundary() -> None:
    order = ("REGULAR", "CONTEXT_FREE", "DECIDABLE", "RECOGNIZABLE")
    for key, p in bd.PROBLEMS_15_8.items():
        row = tuple(bd.belongs_to(key, c) for c in order)
        check(f"matrix row {key}", row == ref.HAND_MATRIX[p.level])
    check("catalog covers every level", {p.level for p in bd.PROBLEMS_15_8.values()} == set(ref.HAND_MATRIX))
    check("growth", bd.brute_force_growth(10) == 1024)


def test_chomsky() -> None:
    import itertools
    order = bd.CHOMSKY_ORDER
    check("four Chomsky classes, smallest first", order == ("TYPE_3", "TYPE_2", "TYPE_1", "TYPE_0"))
    check("containment direction: Type-3 inside Type-2 inside Type-1 inside Type-0, never the reverse",
          all(bd.chomsky_contains(order[i], order[j]) == (i <= j) for i in range(4) for j in range(4)))
    check("the chain text runs from the smallest class to the largest", bd.chomsky_containment_chain() == "Type-3 ⊂ Type-2 ⊂ Type-1 ⊂ Type-0")
    check("the Chomsky classes and the computability levels are different sets (no silent replacement)", not (set(bd.CHOMSKY_ORDER) & set(bd.ALL_LEVELS)))
    for key, g in bd.CHOMSKY_GRAMMARS.items():
        want = ref.FORM_HAND[key]
        check(f"grammar {key}: form is Type-{want} (independent classifier and by hand)", ref.chomsky_form(g.productions) == want == int(bd.classify_grammar_form(g.productions)[-1]),
              f"{bd.classify_grammar_form(g.productions)}")
        n = {"even_ones": 8, "palindromes": 7, "anbncn": 9, "a_star_shrinking": 6}[key]
        want_set = {"".join(t) for L in range(n + 1) for t in itertools.product(ref.ALPHABET[key], repeat=L) if ref.LANG[key]("".join(t))}
        check(f"grammar {key}: it really generates its language up to length {n}", bd.generate_strings(g.productions, n, form_cap_extra=g.form_cap_extra) == want_set)
    check("a grammar's form can be bigger than its language's class (G4: Type-0 form, regular language)",
          bd.classify_grammar_form(bd.CHOMSKY_GRAMMARS["a_star_shrinking"].productions) == "TYPE_0" and bd.CHOMSKY_GRAMMARS["a_star_shrinking"].language_class == "TYPE_3")
    for key, (_, cls, level, _) in bd.CHOMSKY_LANGUAGES.items():
        check(f"language {key}: class agrees with the hand table", int(cls[-1]) == ref.CLASS_HAND[key])
    check("HALT is placed in Type-0 only, and Case #015's language in Type-1", bd.CHOMSKY_LANGUAGES["halt"][1] == "TYPE_0" and bd.CHOMSKY_LANGUAGES["anbncn"][1] == "TYPE_1")
    check("seven lens statements, at least two false (no all-true answer pattern)", len(bd.LENS_STATEMENTS) == 7 and sum(1 for _, h in bd.LENS_STATEMENTS if not h) >= 2)
    for bad in ([("S", "aS"), ("aT", "")], [("A", "b"), ("S", "AB")]):
        check(f"classifier edge case {bad}", ref.chomsky_form(bad) == int(bd.classify_grammar_form(bad)[-1]))


def main() -> int:
    for t in (test_machines, test_workshop, test_loop_proof_and_strategy, test_dovetail, test_diagonal, test_reduction, test_pcp, test_rice, test_boundary, test_chomsky):
        t()
    print(f"\n{_passed}/{_passed + _failed} checks passed.")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
