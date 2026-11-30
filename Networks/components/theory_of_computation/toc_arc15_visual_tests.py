"""Arc 15 visual tests. Each of the eleven visuals is built from real engine data; these tests check that the markup carries the RELATIONSHIP it claims,
using counts and verdicts recomputed independently (`toc_arc15_reference` or plain Python), that changing the data changes the picture, and that no
visual says more than the evidence supports (a step limit is never reported as 'never halts').

Run via:  python -m components.theory_of_computation.toc_arc15_visual_tests
"""

from __future__ import annotations

import re
import sys

from components.theory_of_computation import toc_arc15_machines as am
from components.theory_of_computation import toc_arc15_reference as ref
from components.theory_of_computation import toc_arc15_visuals as v
from components.theory_of_computation import toc_decidability_model as dm
from components.theory_of_computation import toc_diagonalization as dg
from components.theory_of_computation import toc_dovetailing as dv
from components.theory_of_computation import toc_pcp_model as pcp
from components.theory_of_computation import toc_reduction_model as red
from components.theory_of_computation import toc_rice_model as rice

_passed = _failed = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global _passed, _failed
    if ok:
        _passed += 1
    else:
        _failed += 1
        print(f"FAIL: {name} {detail}")


def text(html: str) -> str:
    return re.sub(r"<[^>]+>", " ", html)


def test_all_present() -> None:
    check("eleven visuals declared and implemented", len(v.VISUALS) == 11 and all(callable(getattr(v, n + "_html", None)) for n in v.VISUALS))


def test_trace() -> None:
    cases = [("contains_one_decider", "0010", "ACCEPT"), ("contains_one_decider", "000", "REJECT"), ("find_one_recognizer", "000", "STEP LIMIT REACHED"), ("no_one_recognizer", "1", "STEP LIMIT REACHED")]
    for key, w, banner in cases:
        h = v.decision_behavior_trace_html(am.machine(key), w, 30)
        check(f"trace {key}/{w!r}: banner {banner}", banner in h, text(h)[-120:])
        others = {"ACCEPT", "REJECT", "STEP LIMIT REACHED"} - {banner}
        check(f"trace {key}/{w!r}: only one banner", not any(f"<span class='toc15-stamp'>{o}</span>" in h for o in others))
    h = v.decision_behavior_trace_html(am.machine("find_one_recognizer"), "000", 30)
    low = h.lower().replace("does not show that the machine never halts", "")
    check("a step limit is a bounded observation, never a claim that the machine never halts", "BOUNDED OBSERVATION" in h and "never halts" not in low and "loop confirmed" not in low and "is stuck" not in low)
    rows = h.count("<tr>") - 1
    check("trace shows the first steps of the real run", rows >= 10, str(rows))
    h2 = v.decision_behavior_trace_html(am.machine("contains_one_decider"), "0010", 30)
    steps = ref.run(ref.machine_contains_one(), "0010", 30)[1]
    check("trace of an accepting run reports the independently counted step number", f"after {steps} steps" in h2, str(steps))


def test_board() -> None:
    inputs = am.all_strings(4)
    rows = [dm.candidate_row(k, am.is_contains_one, inputs, 80) for k in ("contains_one_decider", "find_one_recognizer")]
    h = v.recognizer_decider_board_html(rows, titles={"contains_one_decider": "Machine P", "find_one_recognizer": "Machine Q"})
    members = [w for w in inputs if "1" in w]
    nonmembers = [w for w in inputs if "1" not in w]
    p_cells = re.findall(r"<td[^>]*>([^<]*)</td>", h)
    check("board shows the independently counted member total", f"{len(members)}/{len(members)}" in h, str(p_cells[:6]))
    check("board hides the machine identity when titles are given", "Machine P" in h and "Scan for a 1" not in h)
    nohalt = [ref.run(ref.machine_find_one_never_no(), w, 80)[0] == "?" for w in inputs]
    check("board's no-halt count for the recognizer equals the independent count", f">{sum(nohalt)}</td>" in h, str(sum(nohalt)))
    check("the board names no decider", "decider" not in text(h).lower().replace("recognizer", "").replace("deciders", ""))


def test_timeline() -> None:
    a, b = am.machine("find_one_recognizer"), am.machine("no_one_recognizer")
    for w in ("0100", "0000", "1"):
        r = dv.race(a, b, w, "AB", 200)
        h = v.dovetailing_timeline_html(r)
        rects = len(re.findall(r"<rect ", h))
        check(f"timeline {w!r}: one cell per scheduled step", rects == len(r.events), f"{rects} vs {len(r.events)}")
        winner, ticks = ref.race_winner(ref.machine_find_one_never_no(), ref.machine_no_one_never_no(), w, 200)
        check(f"timeline {w!r}: ends where the independent race ends", len(r.events) == ticks and (r.winner or None) == winner)
        check(f"timeline {w!r}: the winner is marked once", h.count("✔ accepts") == 1)
    h = v.dovetailing_timeline_html(dv.race(a, b, "000", "A", 30))
    check("an unfair schedule is labelled UNFAIR and no answer is not a verdict", "UNFAIR" in h and "not a verdict" in h)
    check("a fair schedule is labelled fair", "fair: both machines keep getting steps" in v.dovetailing_timeline_html(dv.race(a, b, "000", "AB", 30)))


def test_contradiction_map() -> None:
    h = v.oracle_contradiction_map_html([dg.build_diagonal_proof(dg.HALTS), dg.build_diagonal_proof(dg.DOES_NOT_HALT)])
    check("two branches are shown", h.count("<td") == 2)
    check("each branch derives a contradiction", h.count("✗ contradiction") == 2)
    t = text(h)
    check("branch one: H says HALTS, D does not halt", "H says D(D) HALTS" in t and "D(D) DOES NOT HALT" in t)
    check("a consistent branch would be labelled consistent", "consistent" in v.oracle_contradiction_map_html([dg.DiagonalProof("HALTS", "HALTS", "HALTS", False, None)]))


def test_reduction_visuals() -> None:
    for w in ("", "1", "01", "110", "0101"):
        h = v.reduction_chain_html("parity_to_last", w)
        in_a = len(w) % 2 == 0
        fx = "0" if in_a else "1"
        check(f"chain {w!r}: A membership", f"EVEN_LEN: {'yes' if in_a else 'no'}" in h)
        check(f"chain {w!r}: f(x) shown", f"f(x) = {fx}" in h)
        check(f"chain {w!r}: B membership", f"ENDS_0: {'yes' if fx.endswith('0') else 'no'}" in h)
        check(f"chain {w!r}: preserved", "membership preserved" in h)
    check("a failing mapping shows MEMBERSHIP NOT PRESERVED", "MEMBERSHIP NOT PRESERVED" in v.reduction_chain_html("append_zero", "0"))
    h = v.reduction_chain_html("ask_halt_oracle", ("find_one_recognizer", "000"))
    check("a noncomputable mapping says f(x) cannot be computed", "cannot be computed" in h)
    for mk, a, b, c, status in (("parity_to_last", "EVEN_LEN", "ENDS_0", "target_decidable", red.VALID_REDUCTION), ("reverse", "STARTS_0", "ENDS_0", "target_undecidable", red.INVALID_DIRECTION),
                                ("ask_halt_oracle", "HALT_PROBE", "ENDS_0", "target_undecidable", red.NONCOMPUTABLE_MAPPING), ("append_zero", "EVEN_LEN", "ENDS_0", "target_decidable", red.MEMBERSHIP_NOT_PRESERVED)):
        h = v.reduction_direction_checker_html(red.evaluate_reduction(mk, a, b, c), a, b, c)
        check(f"checker {status}: status stamp", status in h)
        ticks = h.count("✔")
        want = {red.VALID_REDUCTION: 3, red.INVALID_DIRECTION: 0, red.NONCOMPUTABLE_MAPPING: 1, red.MEMBERSHIP_NOT_PRESERVED: 2}[status]
        check(f"checker {status}: {want} checks pass", ticks == want, str(ticks))
        check(f"checker {status}: checks that were never evaluated show a dash, not a tick or a cross", h.count("—") == {red.VALID_REDUCTION: 0, red.INVALID_DIRECTION: 2, red.NONCOMPUTABLE_MAPPING: 1, red.MEMBERSHIP_NOT_PRESERVED: 0}[status], str(h.count("—")))
        check(f"checker {status}: hardness flows from source to target", f"hardness flows from {a} to {b}" in h)


def test_pcp_visuals() -> None:
    inst = pcp.long_solution_instance()
    for seq in ([0], [0, 0], [0, 0, 2], [0, 0, 2, 1, 2, 2, 1, 2], [1], [2]):
        top = "".join(inst.dominoes[i].top for i in seq)
        bottom = "".join(inst.dominoes[i].bottom for i in seq)
        k = 0
        while k < min(len(top), len(bottom)) and top[k] == bottom[k]:
            k += 1
        h = v.pcp_alignment_board_html(inst, seq)
        check(f"alignment {seq}: matched prefix cells", h.count("rgba(21,128,61,.35)") == 2 * k, f"{h.count('rgba(21,128,61,.35)')} vs {2 * k}")
        if top == bottom:
            check(f"alignment {seq}: MATCH", "<b>MATCH</b>" in h)
        elif k < min(len(top), len(bottom)):
            check(f"alignment {seq}: DEAD END at the first mismatch", f"position {k + 1} differs" in h)
        else:
            check(f"alignment {seq}: alive with the pending count", f"{abs(len(top) - len(bottom))} unmatched" in h)
    check("different sequences give different pictures", v.pcp_alignment_board_html(inst, [0]) != v.pcp_alignment_board_html(inst, [0, 0]))
    doms = [(d.top, d.bottom) for d in inst.dominoes]
    live = [()]
    counts = []
    for _ in range(6):
        nxt = []
        for s in live:
            for i in range(3):
                c = s + (i,)
                t, b = "".join(doms[j][0] for j in c), "".join(doms[j][1] for j in c)
                if t.startswith(b) or b.startswith(t):
                    nxt.append(c)
        live = nxt
        counts.append(len(live))
    h = v.pcp_search_frontier_html(inst, 6)
    got = [int(x) for x in re.findall(r"(\d+) live", h)]
    check("frontier bars equal the independently enumerated live partial matches", got == counts, f"{got} vs {counts}")
    check("frontier below the shortest match says 'bound', not 'no match'", "a statement about the bound" in h and re.search(r"(?<!NO_)SOLUTION_FOUND", h) is None)
    h8 = v.pcp_search_frontier_html(inst, 8)
    check("frontier at depth 8 marks the shortest match", "SOLUTION_FOUND" in h8 and "shortest match ends here" in h8)
    check("a tiny node budget reports SEARCH_TRUNCATED", "SEARCH_TRUNCATED" in v.pcp_search_frontier_html(inst, 8, 10))


def test_rice_and_boundary() -> None:
    for key in rice.RICE_PROPERTIES:
        e = rice.run_experiment(key)
        h = v.rice_microscope_html(e)
        check(f"microscope {key}: verdict stamp follows the experiment", ("RICE APPLIES" in h) == e.rice_applies and ("RICE DOES NOT APPLY" in h) == (not e.rice_applies))
    from components.theory_of_computation import toc_computability_boundary as bd
    placements = {"HALT": "RECOGNIZABLE", "CO_HALT": "NOT_RECOGNIZABLE", "EVEN_ONES": "REGULAR"}
    h = v.computability_boundary_map_html(placements)
    for k in placements:
        check(f"map shows {k}", k in h)
    check("a correct placement has no mark", "✘" not in h)
    bad = v.computability_boundary_map_html({"HALT": "DECIDABLE"})
    check("a wrong placement is marked ✘", "HALT ✘" in bad.replace("</code>", "").replace("<code>", ""))
    check("the unrecognizable region is outside the nested regions", h.rindex("not recognizable") > h.index("recognizable (semi-decidable)") and h.count("<div") >= 6)
    check("the dossier visual lists filed sections", "Decision contract" in v.evidence_dossier_html({"decision_contract": {"machine": "m"}}) and "empty" in v.evidence_dossier_html({}))


def main() -> int:
    for t in (test_all_present, test_trace, test_board, test_timeline, test_contradiction_map, test_reduction_visuals, test_pcp_visuals, test_rice_and_boundary):
        t()
    print(f"\n{_passed}/{_passed + _failed} checks passed.")
    return 1 if _failed else 0


if __name__ == "__main__":
    sys.exit(main())
