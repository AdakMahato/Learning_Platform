"""Structured assessment gates for Cognitive Computing Arc 2 (pure; no Streamlit). A gate is data (fields, accepted answers, diagnostic
feedback, staged hints, worked path) plus a pure checker. Answer keys are computed here from the production engines and stay server-side:
mission YAML only names a view; the renderer only shows a gate and calls `check_gate`. Wrong-answer messages diagnose the misconception and
never contain the correct value. Field primitives come from the (frozen, importable) Arc 0 gate module rather than being duplicated.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Callable

from components.cognitive_computing import cc2_boltzmann_model as bm
from components.cognitive_computing import cc2_hopfield_model as hm
from components.cognitive_computing import cc2_scenarios as S
from components.cognitive_computing.aster_gates import MISSING, OK, WRONG, Field, O
from components.cognitive_computing.aster_gates import _check_field as check_field

Card = dict[str, Any]


@dataclass(frozen=True)
class Gate:
    id: str
    mission: str
    title: str
    prompt: str
    fields: tuple[Field, ...] = ()
    hints: tuple[str, ...] = ()
    worked: str = ""
    pass_message: str = "Validated."
    fields_for: Callable[[Card | None], tuple[Field, ...]] | None = None
    custom: Callable[[dict, Card | None], dict] | None = None


GATES: dict[str, Gate] = {}


def _add(g: Gate) -> Gate:
    assert g.id not in GATES, g.id
    GATES[g.id] = g
    return g


def num(fid, label, answer, tol=0.011, wrong="That value is not right - recheck this step.", fb=None, unit="") -> Field:
    return Field(id=fid, label=label, kind="number", answer=float(answer), tol=tol, wrong=wrong, number_feedback=fb, unit=unit)


def one(fid, label, options, answer, wrong="Not quite - think about what this step really does.", feedback=None) -> Field:
    return Field(id=fid, label=label, kind="single", options=tuple(options), answer=answer, wrong=wrong, feedback=feedback or {})


def many(fid, label, options, answer, wrong="Check your selection again.", feedback=None, lo=1, hi=99) -> Field:
    return Field(id=fid, label=label, kind="multi", options=tuple(options), answer=frozenset(answer), wrong=wrong, feedback=feedback or {}, min_select=lo, max_select=hi)


def any_choice(fid, label, options) -> Field:
    """A recorded prediction: every option is accepted (it is committed, then compared with the evidence), but an unanswered field never passes."""
    return Field(id=fid, label=label, kind="single", options=tuple(options), answer=frozenset(v for v, _ in options))


def gate_fields(gate: Gate, card: Card | None = None) -> tuple[Field, ...]:
    return gate.fields_for(card) if gate.fields_for else gate.fields


def _fmt(state: tuple) -> str:
    return "[" + ", ".join("+1" if v > 0 else "−1" for v in state) + "]"


# --- shared canonical quantities (all from the engines) ----------------------------------------------------------------------------------------------------
W4 = hm.hebbian_weights([S.XI4])
D4 = hm.hamming(S.XI4, S.CUE4)
H2 = hm.local_field(W4, S.CUE4, 2)
E_TARGET, E_CUE = hm.energy(W4, S.XI4), hm.energy(W4, S.CUE4)
BM1 = bm.distribution(S.BM_W, S.BM_B, 1.0)
LAB = {lab: i for i, lab in enumerate(BM1["labels"])}


# =============================================================================== Mission 1 ======================================================================
_add(Gate("m1_cue", "CC2-M1", "What does the network receive?",
          "An archive pattern is partly damaged. A conventional file system retrieves a record from an **address**. A content-addressable memory is used differently. "
          "What does the recovery system receive?",
          (one("input", "The recovery system is given…", O(("cue", "the damaged pattern itself, as a cue"), ("index", "the number of the memory to fetch"),
                                                          ("target", "a copy of the correct pattern to compare with"), ("none", "nothing - it guesses")), "cue",
               feedback={"index": "An index would already say which memory is wanted. Here the network has to find it from what it is shown.",
                         "target": "If the correct pattern were supplied there would be nothing to recover.",
                         "none": "Retrieval starts from the damaged pattern - what is the network given to work from?"}),),
          hints=("Think about what you would need to know in advance if retrieval worked like a lookup by number.",),
          worked="The damaged pattern is the cue: the network is shown part of a memory and asked for the rest.", pass_message="Right: the cue is a damaged copy of the content, not an address."))

_add(Gate("m1_hamming", "CC2-M1", "Count the damage",
          f"Stored pattern **ξ = {_fmt(S.XI4)}** and damaged cue **s = {_fmt(S.CUE4)}**. The Hamming distance is d_H(s, ξ) = Σ 1[sᵢ ≠ ξᵢ] over the four positions.",
          (many("where", "Positions (units) where s and ξ differ", O(("1", "unit 1"), ("2", "unit 2"), ("3", "unit 3"), ("4", "unit 4")), {"2"},
                wrong="Compare the two vectors position by position - a position counts only when the two values are different."),
           num("dh", "d_H(s, ξ)", D4, tol=0.01, fb=lambda x, a: "Count the positions that differ - do not add the values themselves."),
           num("frac", "Fraction of positions damaged, d_H / N", D4 / 4, tol=0.011, fb=lambda x, a: "Divide the count by the number of units N.")),
          hints=("Write the two vectors one above the other and mark every position where the signs differ.",),
          worked="Unit 1: +1 vs +1 same. Unit 2: −1 vs +1 differs. Units 3 and 4 match. d_H = 1, so 1/4 = 0.25 of the positions are damaged.",
          pass_message="Correct. Remember one mismatching bit says nothing about whether retrieval will succeed."))

_add(Gate("m1_predict", "CC2-M1", "Predict the recovery",
          "A simple deterministic network will now try to recover the damaged glyph. Commit your prediction **before** it runs. What do you expect the final state to be?",
          (any_choice("prediction", "Prediction", O(("recovered", "the original pattern is recovered exactly"), ("stays", "the damage stays - the pattern is unchanged"),
                                                   ("other", "it changes into something that is not the original pattern"))),),
          pass_message="Prediction committed. It is saved with your journal and compared with the evidence in the next step."))

# =============================================================================== Mission 2 ======================================================================
_add(Gate("m2_where", "CC2-M2", "Where is the pattern stored?",
          "The network will not keep a table of patterns. Predict: does every neuron hold its own separate copy of the stored pattern?",
          (one("copies", "Each neuron stores…", O(("copy", "its own full copy of the pattern"), ("pairs", "nothing by itself - the pattern is spread over the pairwise connection weights"),
                                                 ("index", "an index into a list of patterns")), "pairs",
               feedback={"copy": "A single unit has only a state and its incoming weights. Where would a whole second copy live?",
                         "index": "There is no list to index into - the weights are all the network has."}),),
          pass_message="Yes: the memory is distributed across the connections."))

_BIN = tuple((v + 1) // 2 for v in S.XI4)
_add(Gate("m2_encode", "CC2-M2", "Choose the encoding",
          f"The stored pattern is written in binary {{0, 1}} as **{list(_BIN)}**. The Hopfield rule in this arc needs the bipolar {{−1, +1}} form (s = 2b − 1). Convert it, and say which form the formula expects.",
          tuple(num(f"s{i + 1}", f"Unit {i + 1} in bipolar form", S.XI4[i], tol=0.01, fb=lambda x, a: "Use s = 2b − 1: b = 1 gives one sign, b = 0 gives the other.") for i in range(4)) +
          (one("expects", "The Hebbian formula in this arc is written for…", O(("bipolar", "bipolar values −1 and +1"), ("binary", "binary values 0 and 1"), ("either", "either - they are interchangeable")), "bipolar",
               feedback={"binary": "With 0 and 1 the product ξᵢξⱼ would be 0 whenever one unit is 0 - the sign information the rule relies on would vanish.",
                         "either": "They are different numbers, so the same formula gives different weights. A conversion is needed."}),),
          hints=("For b = 1: s = 2·1 − 1. For b = 0: s = 2·0 − 1.",), worked="b = (1, 1, 0, 0) → s = (+1, +1, −1, −1).", pass_message="Conversion and convention are both correct."))

_add(Gate("m2_hebb", "CC2-M2", "Apply the Hebbian rule",
          f"With **ξ = {_fmt(S.XI4)}**, N = 4 and w_ij = ξᵢ ξⱼ / N for i ≠ j, calculate three weights, and note what happens on the diagonal.",
          (num("w12", "w₁₂", W4[0][1], fb=lambda x, a: "Multiply ξ₁ by ξ₂ and divide by N = 4."),
           num("w13", "w₁₃", W4[0][2], fb=lambda x, a: "ξ₁ and ξ₃ have opposite signs - what sign must their product have?"),
           num("w34", "w₃₄", W4[2][3], fb=lambda x, a: "Two negative values multiplied give a positive product."),
           num("raw_diag", "Raw outer-product diagonal entry ξ₁ξ₁", 1.0, fb=lambda x, a: "A value times itself is always positive for ±1."),
           num("w11", "Diagonal weight w₁₁ after the Hopfield rule", 0.0, fb=lambda x, a: "The rule forces the self-connection to a fixed value.")),
          hints=("Write each pair as (ξᵢ)(ξⱼ)/4 before simplifying.",), worked="w₁₂ = (+1)(+1)/4 = 0.25; w₁₃ = (+1)(−1)/4 = −0.25; w₃₄ = (−1)(−1)/4 = 0.25; raw diagonal 1, set to 0.",
          pass_message="The Hebbian entries and the zero-diagonal rule are correct."))

_add(Gate("m2_matrix", "CC2-M2", "Reconstruct the matrix",
          f"Using ξ = {_fmt(S.XI4)} and N = 4, give two more entries and the two invariants the weight matrix must satisfy.",
          (num("w24", "w₂₄", W4[1][3], fb=lambda x, a: "ξ₂ and ξ₄ have opposite signs."),
           num("w43", "w₄₃", W4[3][2], fb=lambda x, a: "Is the connection from 4 to 3 the same as the one from 3 to 4?"),
           many("invariants", "Properties of this weight matrix", O(("sym", "symmetric: wᵢⱼ = wⱼᵢ"), ("zero_diag", "zero diagonal: wᵢᵢ = 0"),
                                                                    ("positive", "every entry is positive"), ("rowsum", "every row sums to zero")), {"sym", "zero_diag"},
                feedback={"positive": "Look again at w₁₃ - is it positive?", "rowsum": "Add the entries of the first row and see."}, lo=1, hi=4)),
          hints=("The product ξᵢξⱼ does not depend on the order of i and j.",), worked="w₂₄ = (+1)(−1)/4 = −0.25; w₄₃ = w₃₄ = 0.25; the matrix is symmetric with a zero diagonal.",
          pass_message="The matrix and its invariants are correct."))

# =============================================================================== Mission 3 ======================================================================
_add(Gate("m3_predict", "CC2-M3", "Predict the update",
          f"The cue is **s = {_fmt(S.CUE4)}**. You computed the local field of unit 2 in the previous step. Under the rule (+1 if h > 0, −1 if h < 0, retain if h = 0), what is unit 2's new state?",
          (one("new", "Unit 2 becomes…", O(("plus", "+1"), ("minus", "−1"), ("retain", "unchanged (it keeps −1)")), "plus",
               feedback={"minus": "Check the sign of the field you computed - which way does it push?", "retain": "Retaining happens only when the field is exactly zero. Is it?"}),),
          pass_message="Correct: a positive field sets the unit to +1."))

_tie = hm.run_trace(S.TIE_W, S.TIE_STATE, [S.TIE_UNIT])["steps"][0]
_add(Gate("m3_tie", "CC2-M3", "What if the field is zero?",
          "A tiny three-unit network has w₁₂ = 1, w₁₃ = −1, w₂₃ = 0. Its state is **s = [−1, +1, +1]**. Update **unit 1**.",
          (num("h", "Local field h₁", _tie["field"], tol=0.01, fb=lambda x, a: "h₁ = w₁₂s₂ + w₁₃s₃ - substitute both states and add."),
           num("new", "New value of unit 1", _tie["new"], tol=0.01, fb=lambda x, a: "What does the declared rule say to do when the field is exactly zero?"),
           one("why", "Why?", O(("retain", "the rule retains the current state when the field is exactly zero"), ("flip", "a zero field flips the unit"), ("random", "a zero field picks a random state"),
                                ("missing", "a zero field means the input is missing")), "retain",
               feedback={"flip": "The rule never flips on a tie. Look at the three cases again.", "random": "This arc's rule is deterministic: the same inputs always give the same result.",
                         "missing": "A zero field is a computed value (contributions that cancel), not a missing input."})),
          hints=("Compute each contribution separately, then add them.",), worked="h₁ = (1)(+1) + (−1)(+1) = 0, so the current state −1 is retained.",
          pass_message="A tie retains the current state - deterministically."))

_s2 = S.CUE4_SECOND
_tr2 = hm.run_trace(W4, _s2, (1, 2, 3, 4))
_add(Gate("m3_trace", "CC2-M3", "Trace a new cue",
          f"A second damaged cue: **s = {_fmt(_s2)}**. Update the units in the order **1, 2, 3, 4**, each step using the state left by the previous one.",
          (num("h1", "Local field of unit 1 at the first step", _tr2["steps"][0]["field"], fb=lambda x, a: "Use the cue as given, and only the three connections into unit 1."),
           num("s1", "Unit 1 after the first step", _tr2["steps"][0]["new"], tol=0.01, fb=lambda x, a: "Apply the sign rule to the field you found."),
           one("final", "State after all four updates", (("a", _fmt(S.CUE4)), ("b", _fmt(_tr2["final"])), ("c", _fmt(tuple(-v for v in S.XI4))), ("d", _fmt(_s2))), "b",
               feedback={"a": "That is the damaged state with a different unit wrong - did you apply every update?", "d": "That is the starting cue - at least one unit must change.",
                         "c": "That is the opposite pattern. Re-check the sign of each field."}),
           num("dh", "Hamming distance to ξ after the trace", hm.hamming(_tr2["final"], S.XI4), tol=0.01, fb=lambda x, a: "Compare your final state with ξ position by position.")),
          hints=("After unit 1 changes, the new value is used when the later fields are computed.",),
          worked="h₁ = 0.25(+1) + (−0.25)(−1) + (−0.25)(−1) = 0.75 → unit 1 = +1; the other fields then all agree with their current states; final = ξ, distance 0.",
          pass_message="The trace is correct at every step."))

# =============================================================================== Mission 4 ======================================================================
_add(Gate("m4_predict", "CC2-M4", "Predict the energy change",
          "One asynchronous update will flip a damaged unit toward the stored pattern. Before seeing any formula, predict: what happens to the network's energy value?",
          (any_choice("prediction", "Prediction", O(("falls", "it goes down"), ("rises", "it goes up"), ("same", "it stays the same"))),),
          pass_message="Prediction committed. The next steps define the energy so you can check it."))

_tt = hm.energy_terms(W4, S.XI4)
_tc = hm.energy_terms(W4, S.CUE4)
_add(Gate("m4_target", "CC2-M4", "Energy of the stored pattern",
          f"E(s) = −Σ_(i<j) w_ij s_i s_j. For ξ = {_fmt(S.XI4)} work through the six pair terms w_ij s_i s_j and then the energy.",
          (num("n_pos", "How many of the six terms w_ij s_i s_j are positive?", sum(1 for t in _tt if t["term"] > 0), tol=0.01, fb=lambda x, a: "Check the sign of each product - do not drop the weight's sign."),
           num("sum", "Σ_(i<j) w_ij s_i s_j", sum(t["term"] for t in _tt), fb=lambda x, a: "Add the six terms, keeping their signs."),
           num("E", "E(ξ)", E_TARGET, fb=lambda x, a: "The energy is the NEGATIVE of the sum of the terms.")),
          hints=("Each term is w_ij ξ_i ξ_j; for the stored pattern, ξ_iξ_j has the same sign as w_ij.",), worked="All six terms equal +0.25, so the sum is 1.5 and E = −1.5.",
          pass_message="Correct, and note the sign convention: lower energy is a bigger agreement between the state and the weights."))

_pos = sum(t["term"] for t in _tc if t["term"] > 0)
_neg = sum(t["term"] for t in _tc if t["term"] < 0)
_add(Gate("m4_corrupt", "CC2-M4", "Energy of the damaged cue",
          f"Now the cue s = {_fmt(S.CUE4)}. Expand all six terms w_ij s_i s_j.",
          (num("pos", "Sum of the positive terms", _pos, fb=lambda x, a: "Collect only the terms greater than zero."),
           num("neg", "Sum of the negative terms", _neg, fb=lambda x, a: "Collect only the terms less than zero (keep the minus sign)."),
           num("E", "E(s)", E_CUE, fb=lambda x, a: "Add the two partial sums, then apply the leading minus.")),
          hints=("Three terms are positive and three are negative.",), worked="Terms: −0.25, +0.25, +0.25, −0.25, −0.25, +0.25: positives 0.75, negatives −0.75, total 0, so E = 0. The terms cancel; the connections still exist.",
          pass_message="The terms cancel to zero - the connections are still there."))

_s9, _u9 = S.CUE4_ENERGY, 1
_r9 = hm.update_unit(W4, _s9, _u9)
_add(Gate("m4_calc", "CC2-M4", "Energy calculation gate",
          f"Cue **s = {_fmt(_s9)}**; update **unit {_u9}** with the weights from before. Calculate the field, the new state of that unit, and the energy before and after.",
          (num("h", "Local field of unit 1", _r9["field"], fb=lambda x, a: "Three connections feed unit 1; use the current states of units 2, 3, 4."),
           num("new", "New value of unit 1", _r9["new"], tol=0.01, fb=lambda x, a: "Apply the sign rule to the field."),
           num("E0", "Energy before", _r9["energy_before"], fb=lambda x, a: "Expand the six terms for the starting state, then take the negative of their sum."),
           num("E1", "Energy after", _r9["energy_after"], fb=lambda x, a: "Recompute the six terms for the NEW state."),
           many("assume", "The claim 'energy never increases' relies on…", O(("sym", "symmetric weights"), ("zero_diag", "a zero diagonal"), ("async", "updating ONE unit at a time"),
                                                                          ("sync", "updating all units at the same moment"), ("positive", "every weight being positive")), {"sym", "zero_diag", "async"},
                feedback={"sync": "Simultaneous updates are the case where the guarantee can fail - you will meet a counter-example.", "positive": "Mixed-sign weights are used throughout this arc."}, lo=1, hi=5)),
          hints=("Energy before and after are two separate six-term sums.",),
          worked="h₁ = 0.25(−1) + (−0.25)(−1) + (−0.25)(−1) = 0.25 → unit 1 becomes +1. Energy before is +0.5; after it is 0, a decrease of 0.5.",
          pass_message="Correct values and correct assumptions."))

# =============================================================================== Mission 5 ======================================================================
_S_ABG = "alpha_beta_gamma"
_W_ABG = S.memory_weights(_S_ABG)
_FAIL_CUE = S.cue_for(S.FAILURE_CUE)
_FAIL_RUN = hm.settle(_W_ABG, _FAIL_CUE, S.SCHEDULES8["forward"])
_FAIL_END = _FAIL_RUN["final"]
assert hm.classify_state(_FAIL_END, S.memory_patterns(_S_ABG)) == "other" and hm.is_stable(_W_ABG, _FAIL_END)

_add(Gate("m5_blame", "CC2-M5", "The wrong recovery",
          "A cue built from pattern γ settled, and **no unit wants to change** any more - yet the final state is not γ. Who is at fault?",
          (one("blame", "The best explanation is…", O(("assumptions", "nothing is broken in the update rule: the stored set and update assumptions allow a different stable state"),
                                                      ("engine", "the update calculation has a bug"), ("cue", "the cue must have been invalid"), ("random", "the network picked a random answer")), "assumptions",
               feedback={"engine": "Check a local field by hand at the final state before blaming the arithmetic.", "cue": "The cue is a valid bipolar state. What property does the final state have?",
                         "random": "Every step is deterministic. Reproduce the trace with the same inputs."}),),
          hints=("Does the final state satisfy the stability condition for every unit?",), pass_message="Right: correct mathematics can still end in an unintended stable state."))


def _spur_options() -> tuple:
    cands = [("stored", S.ALPHA), ("spur", _FAIL_END), ("inv", tuple(-v for v in S.BETA)), ("cue", _FAIL_CUE)]
    return tuple((k, _fmt(v)) for k, v in cands)


_h1_spur = hm.local_field(_W_ABG, _FAIL_END, 1)
_add(Gate("m5_spurious", "CC2-M5", "Find the spurious attractor",
          "Memory set α + β + γ (eight units). Four candidate states are listed. A **spurious attractor** is a stable state that is neither a stored pattern nor the inverse of one.",
          (one("which", "Which candidate is a spurious attractor?", _spur_options(), "spur",
               feedback={"stored": "That is a stored pattern, so it is not spurious.", "cue": "A state that still has a unit that wants to change is not stable.",
                         "inv": "That is the inverse of a stored pattern - stable, but the inverse case is a different phenomenon."}),
           num("h1", "Local field of unit 1 at the spurious state", _h1_spur, tol=0.011, fb=lambda x, a: "Sum the seven contributions w₁ⱼ sⱼ for that state (the weights are multiples of 1/8)."),
           one("moves", "At that state, does any unit change under the rule?", O(("none", "no unit changes"), ("some", "at least one unit changes")), "none",
               feedback={"some": "If a unit changed, the state would not be stable. Check the sign of each field against the unit's state."})),
          hints=("Stable means every unit already agrees with the sign of its own field.",), worked="Check the state against every field; it is stable but equals no stored pattern or inverse.",
          pass_message="That state is stable but unintended - a spurious attractor."))

_inv = tuple(-v for v in S.XI4)
_add(Gate("m5_inverse", "CC2-M5", "The inverse memory",
          f"One stored pattern ξ = {_fmt(S.XI4)} with the usual weights. Consider the **inverse** −ξ = {_fmt(_inv)}.",
          (num("E", "E(−ξ)", hm.energy(W4, _inv), fb=lambda x, a: "Flip every sign in the six terms: each product s_i s_j is unchanged when both signs flip."),
           one("stable", "Is −ξ stable under the asynchronous rule?", O(("yes", "yes"), ("no", "no")), "yes", feedback={"no": "Compute one local field at −ξ and compare its sign with the unit."}),
           one("why", "Why?", O(("symmetry", "negating every unit negates every field and every state together, so each unit still agrees with its field"),
                                ("error", "it is a data error that happens to be stable"), ("cap", "the network has too little capacity")), "symmetry",
               feedback={"error": "Nothing is wrong with the data; the model itself treats s and −s alike.", "cap": "This happens even with a single stored pattern."})),
          hints=("h_i is a sum of w_ij s_j; what happens to it when every s_j changes sign?",), worked="E(−ξ) = E(ξ) = −1.5; the field at each unit changes sign along with the unit, so the state is still stable.",
          pass_message="The inverse is a property of the model convention, not a data error."))

_sy = hm.run_sync(S.SYNC_W, S.SYNC_STATE, 3)
_add(Gate("m5_sync", "CC2-M5", "Update all at once?",
          f"Two units with w₁₂ = w₂₁ = 1, zero diagonal and state **s = {_fmt(S.SYNC_STATE)}**. Update BOTH units at the same moment, each using the OLD state.",
          (num("s1", "Unit 1 after one synchronous step", _sy["states"][1][0], tol=0.01, fb=lambda x, a: "h₁ = w₁₂ s₂ computed from the old state."),
           num("s2", "Unit 2 after one synchronous step", _sy["states"][1][1], tol=0.01, fb=lambda x, a: "h₂ = w₂₁ s₁ computed from the old state - not from unit 1's new value."),
           num("s1_again", "Unit 1 after a second synchronous step", _sy["states"][2][0], tol=0.01, fb=lambda x, a: "Apply the same simultaneous update to the state you just found."),
           num("E", "Energy of the starting state", _sy["energies"][0], fb=lambda x, a: "E = −w₁₂ s₁ s₂."),
           one("monotone", "Does energy always decrease under synchronous updates?", O(("always", "yes, always"), ("no", "no - this example cycles at constant energy")), "no",
               feedback={"always": "Compare the energy at each state of your trace."})),
          hints=("Write the old state down and compute both fields from it before changing anything.",), worked="Fields (−1, +1) → state [−1, +1]; next step [+1, −1] again; E = +1 each time. It cycles.",
          pass_message="A synchronous update can cycle - the energy argument needs one-unit asynchronous updates."))

_add(Gate("m5_diagnose", "CC2-M5", "Diagnose the failure",
          "Look back at the cue from pattern γ with memory set α + β + γ. Name the problem, give evidence from the trace, and propose a defensible change.",
          (one("cause", "Primary cause", O(("spurious", "spurious attractor"), ("inverse", "inverse-pattern ambiguity"), ("sched", "update schedule only"), ("bug", "arithmetic error")), "spurious",
               feedback={"inverse": "Compare the final state with the inverse of each stored pattern.", "sched": "Several different update orders end at a state that is not stored - the order is not the whole story.",
                         "bug": "Every local field can be reproduced by hand."}),
           one("evidence", "Strongest evidence", O(("stable_unmatched", "the final state is stable but equals no stored pattern or inverse"), ("moved", "the state changed during the trace"), ("energy_up", "the energy went up"),
                                                   ("many_steps", "the trace had many steps")), "stable_unmatched",
               feedback={"moved": "Almost every trace changes the state - that does not show the cause.", "energy_up": "Check the energy column - it never rises under these updates.",
                         "many_steps": "Length does not identify a cause."}),
           one("change", "A defensible change", O(("fewer", "store fewer or less similar patterns in the same network"), ("faster", "run the same updates faster"), ("zero", "set unknown cells to zero"),
                                                 ("trust", "trust any stable state")), "fewer", feedback={"faster": "Speed does not change which states are stable.", "zero": "Zero is not a valid bipolar state.",
                                                                                                           "trust": "That is the mistake this mission is about."})),
          hints=("Which fact would still be true if you reran the trace with a different update order?",), worked="The endpoint is stable but is neither stored nor an inverse: a spurious attractor; a change is to store fewer or less overlapping patterns.",
          pass_message="Diagnosis, evidence and change are consistent."))

# =============================================================================== Mission 6 ======================================================================
_add(Gate("m6_predict", "CC2-M6", "Predictable or probabilistic?",
          "A deterministic Hopfield step always gives the same next state for the same inputs. A stochastic unit update draws a random number. If you repeat the SAME stochastic update with the SAME inputs and parameters, must the next state always be identical?",
          (one("same", "Repeated stochastic updates…", O(("always", "always give the same state"), ("may", "may give different states, with probabilities set by the model"), ("never", "never repeat a state")), "may",
               feedback={"always": "Then there would be no randomness. What does the random draw do?", "never": "A probability can favour one outcome - states do repeat."}),),
          pass_message="Right: the inputs fix the probabilities, not the individual outcome. A fixed seed makes a run repeatable."))

_E101, _E011 = bm.energy((1, 0, 1)), bm.energy((0, 1, 1))
_add(Gate("m6_energy", "CC2-M6", "Energy of a state",
          "E(v₁,v₂,h) = −0.6v₁v₂ − 1.0v₁h + 0.4v₂h + 0.2v₁ − 0.1v₂ − 0.3h. The sign of the v₂h term is **+0.4** because the weight is −0.4 and the formula has a leading minus.",
          (num("E101", "E(101)", _E101, fb=lambda x, a: "Only the terms with v₁ = 1 and h = 1 are active: the v₁h term, the v₁ bias term and the h bias term."),
           num("t_v2h", "The v₂h term in state 011", 0.4, fb=lambda x, a: "Substitute v₂ = 1, h = 1 into +0.4 v₂ h."),
           num("E011", "E(011)", _E011, fb=lambda x, a: "Add the v₂h term, the v₂ bias term and the h bias term.")),
          hints=("List only the terms whose variables are both 1 (or whose single unit is 1).",), worked="E(101) = −1.0 + 0.2 − 0.3 = −1.1; v₂h term in 011 = +0.4; E(011) = 0.4 − 0.1 − 0.3 = 0.",
          pass_message="Energies and the sign of the negative-weight term are correct."))

_q111 = math.exp(1.4)
_add(Gate("m6_norm", "CC2-M6", "Normalise with Z",
          "At T = 1 each state has an unnormalised weight q(x) = exp(−E/T). The partition function Z is their sum over all eight states, and P(x) = q(x)/Z.",
          (num("q", "q(111) = exp(1.4)", _q111, tol=0.01, fb=lambda x, a: "q = exp(−E/T) with E(111) = −1.4 and T = 1 - the exponent is positive."),
           num("Z", "Z (sum over all eight states)", BM1["Z"], tol=0.02, fb=lambda x, a: "Compute q for each of the eight energies (including the ones that are 0 or positive) and add them."),
           num("P", "P(111) = q/Z", BM1["P"][LAB["111"]], tol=0.002, fb=lambda x, a: "Divide q(111) by the Z you found."),
           num("sumP", "Σ P(x) over all eight states", 1.0, tol=0.002, fb=lambda x, a: "What must a probability distribution over all states add up to?")),
          hints=("The energies are −1.4, −1.1, −0.5, −0.3, −0.1, 0, 0, +0.2.",), worked="q(111) ≈ 4.0552; Z ≈ 13.98185; P(111) ≈ 0.2900; the eight probabilities sum to 1.",
          pass_message="Normalisation is correct: q is a weight, P is a probability."))

_tbl = bm.normalize_energies([e for _, e in S.SMALL_TABLE], 1.0)
_add(Gate("m6_table", "CC2-M6", "Energy to probability on a small table",
          "A smaller model has four states with energies **A: −1.0, B: 0.0, C: +0.5, D: −0.5**, and T = 1. Compute the weights, Z and two probabilities.",
          (num("qA", "q(A)", _tbl["q"][0], tol=0.01, fb=lambda x, a: "q = exp(−E/T)."),
           num("Z", "Z", _tbl["Z"], tol=0.02, fb=lambda x, a: "Add all four weights; do not add the energies."),
           num("PA", "P(A)", _tbl["P"][0], tol=0.003, fb=lambda x, a: "Divide q(A) by Z."),
           num("PC", "P(C)", _tbl["P"][2], tol=0.003, fb=lambda x, a: "The highest-energy state should get the smallest weight.")),
          hints=("Weights: exp(1), exp(0), exp(−0.5), exp(0.5).",), worked="q = 2.718, 1, 0.607, 1.649; Z ≈ 5.974; P(A) ≈ 0.455; P(C) ≈ 0.102.", pass_message="The table calculation is correct."))

# =============================================================================== Mission 7 ======================================================================
_D05, _D2 = bm.distribution(S.BM_W, S.BM_B, 0.5), bm.distribution(S.BM_W, S.BM_B, 2.0)
_add(Gate("m7_predict", "CC2-M7", "Predict before moving the slider",
          "Compare T = 0.5 with T = 2. Under this model, how will P(111), the most probable state, change as T goes from 0.5 up to 2?",
          (one("shape", "P(111)…", O(("down", "becomes smaller; probability spreads across more states"), ("up", "becomes larger"), ("same", "stays the same")), "down",
               feedback={"up": "Low temperature favours low-energy states more strongly. Which end of the range is 'low'?", "same": "Temperature rescales the energy differences, so the distribution cannot stay fixed."}),),
          pass_message="Good. The next steps let you check it with exact numbers."))

_h = bm.local_field(1, (0, 1, 1))
_c = {T: bm.conditional_one(1, (0, 1, 1), T=T)["p_one"] for T in (1.0, 0.5, 2.0)}
_add(Gate("m7_cond", "CC2-M7", "A conditional probability",
          "Hold v₂ = 1 and h = 1 fixed. The probability that v₁ = 1 is P(v₁=1 | v₂=1, h=1) = σ(h_v₁ / T) with h_v₁ = b_v₁ + w(v₁,v₂)v₂ + w(v₁,h)h and σ(z) = 1/(1 + e^(−z)).",
          (num("h", "h_v₁", _h, fb=lambda x, a: "Add the bias and the two weighted neighbours: b_v₁ + 0.6·1 + 1.0·1."),
           num("p1", "P(v₁=1 | v₂=1, h=1) at T = 1", _c[1.0], tol=0.002, fb=lambda x, a: "Use σ(h/T) with T = 1."),
           num("p05", "… at T = 0.5", _c[0.5], tol=0.002, fb=lambda x, a: "Divide the field by 0.5 before applying σ."),
           num("p2", "… at T = 2", _c[2.0], tol=0.002, fb=lambda x, a: "Divide the field by 2 before applying σ."),
           one("diff", "How does this relate to P(111) from the table?", O(("different", "it answers a different question: a conditional probability, not the probability of the whole state"),
                                                                          ("same", "it is the same number"), ("lower", "it must be smaller than P(111)")), "different",
               feedback={"same": "The table number involves all three units and Z; this one holds two units fixed.", "lower": "Conditioning can raise a probability. Compare the two values."})),
          hints=("σ(1.4) is between 0.5 and 1 and closer to 1 than to 0.5.",), worked="h = −0.2 + 0.6 + 1.0 = 1.4; σ(1.4) ≈ 0.8022; σ(2.8) ≈ 0.9427; σ(0.7) ≈ 0.6682.", pass_message="Correct, and the conditional is distinguished from the joint probability."))

_add(Gate("m7_interpret", "CC2-M7", "Interpret a distribution",
          "You compared exact distributions and a finite sample. Answer from your own comparison.",
          (one("temp", "When T increases (T = 0.5 → 2)…", O(("flatter", "probability mass spreads more evenly; the most probable state loses share"), ("sharper", "the distribution gets sharper around the lowest energy"),
                                                           ("certain", "the model becomes certain of one state")), "flatter",
               feedback={"sharper": "That is what happens when T goes down. Compare P(111) at the two ends.", "certain": "A distribution is never 'certain' at positive T."}),
           num("p111", "Exact P(111) at T = 2", _D2["P"][LAB["111"]], tol=0.002, fb=lambda x, a: "Use the exact distribution at T = 2, not a sample frequency."),
           one("sample", "A finite sample's frequencies…", O(("need_not", "need not equal the exact probabilities, even with a fixed seed"), ("equal", "equal the exact probabilities"), ("sure", "are the exact probabilities if the seed is fixed")), "need_not",
               feedback={"equal": "Compare the empirical-minus-exact column for a small sample.", "sure": "A seed makes a run repeatable; it does not remove sampling noise."})),
          hints=("Look at the numbers, not only the shape of the bars.",), worked="At T = 2 the distribution is flatter (P(111) ≈ 0.198); a finite sample's frequencies differ from exact probabilities, and a seed only repeats the same sample.",
          pass_message="Both the exact comparison and the sampling caveat are correct."))

# =============================================================================== Mission 8 ======================================================================
_CAP_TARGET = S.PATTERNS8[S.CAPSTONE_CUE["target"]]


def hopfield_outcome(memory_set: str, schedule_id: str) -> dict:
    """Deterministic capstone retrieval for a chosen memory set and update schedule (the cue is fixed)."""
    if memory_set not in S.CAPSTONE_SETS or schedule_id not in S.CAPSTONE_SCHEDULES:
        raise ValueError("unsupported capstone configuration")
    W = S.memory_weights(memory_set)
    cue = S.cue_for(S.CAPSTONE_CUE)
    run = hm.settle(W, cue, S.SCHEDULES8[schedule_id])
    pats = S.memory_patterns(memory_set)
    final = run["final"]
    kind = "intended" if final == _CAP_TARGET else {"stored": "other_stored", "inverse": "inverse", "other": "spurious"}[hm.classify_state(final, pats)]
    return {"run": run, "cue": cue, "final": final, "kind": kind, "d_before": hm.hamming(cue, _CAP_TARGET), "d_after": hm.hamming(final, _CAP_TARGET), "stable": hm.is_stable(W, final),
            "energy_before": run["energies"][0], "energy_after": run["energies"][-1]}


def schedule_differs(memory_set: str, schedule_id: str) -> bool:
    base = hopfield_outcome(memory_set, schedule_id)["final"]
    return any(hopfield_outcome(memory_set, s)["final"] != base for s in S.CAPSTONE_SCHEDULES if s != schedule_id)


def interference_evidence(memory_set: str) -> bool:
    """True when at least one single-unit corruption of a stored pattern in this set settles somewhere else (stored patterns interfere)."""
    W, pats = S.memory_weights(memory_set), S.memory_patterns(memory_set)
    for p in pats:
        for u in range(1, len(p) + 1):
            if hm.settle(W, S.corrupt(p, (u,)))["final"] != p:
                return True
    return False


def _config(card: Card | None) -> tuple[str, str] | None:
    h = (card or {}).get("hopfield_experiment") or {}
    ms, sc = h.get("memory_set"), h.get("update_schedule")
    return (ms, sc) if ms in S.CAPSTONE_SETS and sc in S.CAPSTONE_SCHEDULES else None


def _bm_config(card: Card | None) -> tuple[float, int, int] | None:
    b = (card or {}).get("boltzmann_experiment") or {}
    T, seed, n = b.get("temperature"), b.get("seed"), b.get("sample_count")
    if isinstance(T, (int, float)) and not isinstance(T, bool) and S.BM_T_RANGE[0] <= T <= S.BM_T_RANGE[1] and isinstance(seed, int) and not isinstance(seed, bool) and 0 <= seed <= 9999 and n in S.BM_SAMPLE_CHOICES:
        return float(T), seed, n
    return None


_NEED_CFG = "Choose a memory set and an update order in the earlier step first - this step checks YOUR configuration."


def _run_fields(card: Card | None) -> tuple[Field, ...]:
    cfg = _config(card)
    if cfg is None:
        return (one("need", "Configuration", O(("x", "(configure first)")), "__never__"),)
    o = hopfield_outcome(*cfg)
    return (num("d0", "Hamming distance from the cue to the intended pattern β", o["d_before"], tol=0.01, fb=lambda x, a: "Compare the cue with β position by position."),
            num("d1", "Hamming distance from the retrieved state to β", o["d_after"], tol=0.01, fb=lambda x, a: "Compare the final state of YOUR trace with β."),
            one("kind", "The endpoint of your trace is…", O(("intended", "the intended pattern β"), ("other_stored", "a different stored pattern"), ("inverse", "the inverse of a stored pattern"),
                                                            ("spurious", "a stable state that is not a stored pattern or an inverse")), o["kind"],
                feedback={"intended": "Check d_H to β before concluding it is the intended pattern.", "other_stored": "Compare the endpoint with each stored pattern and with β.",
                          "inverse": "Compare the endpoint with the negation of each stored pattern.", "spurious": "Check whether the endpoint equals a stored pattern or an inverse."}))


def _run_custom(answers: dict, card: Card | None) -> dict:
    if _config(card) is None:
        return {"ok": False, "fields": {}, "messages": [_NEED_CFG]}
    return {"ok": True}


_add(Gate("m8_predict", "CC2-M8", "Predict recall behaviour",
          "An unseen cue: pattern **β** with two units damaged (units 4 and 5). Before you choose a configuration, predict what will happen.",
          (any_choice("prediction", "Prediction", O(("recover", "likely to recover β"), ("elsewhere", "likely to settle somewhere else"), ("diagnose", "cannot tell - needs to be diagnosed"))),),
          pass_message="Prediction committed."))

_add(Gate("m8_run", "CC2-M8", "Execute and inspect",
          "Your configuration has been run. Inspect the trace and answer from it.", (), fields_for=_run_fields, custom=_run_custom,
          hints=("Count the positions where the retrieved state differs from β.",), worked="Use the figure's final state and compare it with β, then with each stored pattern and its inverse.",
          pass_message="Your trace is read correctly: stability does not mean the intended memory."))


def _cmp_fields(card: Card | None) -> tuple[Field, ...]:
    cfg = _bm_config(card)
    if cfg is None:
        return (one("need", "Configuration", O(("x", "(configure first)")), "__never__"),)
    d = bm.distribution(S.BM_W, S.BM_B, cfg[0])
    return (num("p111", "Exact P(111) at your temperature", d["P"][LAB["111"]], tol=0.003, fb=lambda x, a: "Use the exact distribution at your T, not the sample."),
            one("sample", "One sample from the Boltzmann model is…", O(("draw", "one draw from the distribution, not a certain outcome"), ("mode", "always the most probable state"), ("truth", "the true state of the archive")), "draw",
                feedback={"mode": "If it were always the most probable state, there would be nothing random about it.", "truth": "The toy model has not seen any archive data."}),
            one("deterministic", "Which view returns one endpoint for a given cue and update order?", O(("hopfield", "the Hopfield settle"), ("boltzmann", "the Boltzmann sampler")), "hopfield",
                feedback={"boltzmann": "A sampler produces draws that vary with the random seed."}))


def _cmp_custom(answers: dict, card: Card | None) -> dict:
    if _bm_config(card) is None:
        return {"ok": False, "fields": {}, "messages": ["Choose a temperature, a seed and a sample count in the sampling step first - this step checks YOUR distribution."]}
    return {"ok": True}


_add(Gate("m8_compare", "CC2-M8", "Compare the two model families",
          "Compare the deterministic Hopfield result with the Boltzmann model's exact distribution at your chosen temperature.", (), fields_for=_cmp_fields, custom=_cmp_custom,
          hints=("The sample is a finite list of draws; the exact distribution is a calculation over all eight states.",), worked="Read P(111) from the exact table; a sample is one draw; only the Hopfield settle gives a single endpoint.",
          pass_message="The two outputs are distinguished correctly."))

_LIMITS = O(("spurious", "a spurious attractor"), ("inverse", "inverse-pattern ambiguity"), ("schedule", "dependence on the update order"), ("interference", "interference between stored patterns"),
            ("sampling", "finite-sample variability"))
_EVIDENCE = O(("endpoint_spurious", "my trace ended at a stable state that is no stored pattern or inverse"), ("endpoint_inverse", "my trace ended at the inverse of a stored pattern"),
              ("schedule_differs", "another update order ends at a different state for the same cue and memory set"), ("set_overlap", "some single-unit corruption of a stored pattern settles elsewhere in this set"),
              ("sample_gap", "the sample frequencies differ from the exact probabilities"))
_PAIRS = {"spurious": "endpoint_spurious", "inverse": "endpoint_inverse", "schedule": "schedule_differs", "interference": "set_overlap", "sampling": "sample_gap"}


def _limit_fields(card: Card | None) -> tuple[Field, ...]:
    return (one("limit", "A limitation your evidence supports", _LIMITS, frozenset(_PAIRS), wrong="Pick the limitation your own trace or table shows."),
            one("evidence", "The evidence from your run", _EVIDENCE, frozenset(_PAIRS.values()), wrong="Pick the observation you can point to."))


def _limit_custom(answers: dict, card: Card | None) -> dict:
    lim, ev = answers.get("limit"), answers.get("evidence")
    cfg = _config(card)
    if lim in (None, "") or ev in (None, ""):
        return {"ok": False, "fields": {}, "messages": []}
    if cfg is None:
        return {"ok": False, "fields": {}, "messages": [_NEED_CFG]}
    if _PAIRS.get(lim) != ev:
        return {"ok": False, "fields": {"evidence": {"state": WRONG, "message": "That observation does not support that limitation - match the claim to what you can show."}}, "messages": []}
    o = hopfield_outcome(*cfg)
    holds = {"spurious": o["kind"] == "spurious", "inverse": o["kind"] == "inverse", "schedule": schedule_differs(*cfg), "interference": interference_evidence(cfg[0]),
             "sampling": True}[lim]
    if not holds:
        return {"ok": False, "fields": {"evidence": {"state": WRONG, "message": "Your own run does not show that - choose a limitation your configuration actually demonstrates."}}, "messages": []}
    return {"ok": True}


_add(Gate("m8_limit", "CC2-M8", "Diagnose the limitation", "Choose a limitation and the observation that supports it. The pair must hold for the configuration YOU ran.", (), fields_for=_limit_fields, custom=_limit_custom,
          hints=("Look at your own trace: what kind of state did it end in?",), worked="Match the endpoint kind (or the schedule comparison, or the sample gap) to the limitation.", pass_message="A limitation and the evidence that supports it."))

def _dossier_custom(answers: dict, card: Card | None) -> dict:
    from components.cognitive_computing import cc2_journal as J                      # local import: the journal module imports this one
    fails = [n for n, ok in J.core_checks(card or {}).items() if not ok]
    if fails:
        return {"ok": False, "fields": {}, "messages": ["The dossier cannot be confirmed until these checks pass: " + ", ".join(fails)]}
    return {"ok": True}


_add(Gate("m8_dossier", "CC2-M8", "Confirm the handover dossier",
          "Everything below is recomputed from your inputs. Confirm that you have reviewed each part.",
          (many("review", "I have reviewed…", O(("hopfield", "the Hopfield configuration and trace"), ("energy", "the energy values"), ("boltzmann", "the exact distribution and sample settings"), ("limits", "the stated limitation")),
                {"hopfield", "energy", "boltzmann", "limits"}, wrong="Review every part of the dossier before confirming.", lo=4, hi=4),),
          custom=_dossier_custom, pass_message="Dossier confirmed."))


def _defend_custom(answers: dict, card: Card | None) -> dict:
    from components.cognitive_computing import cc2_journal as J
    fails = [n for n, ok in J.core_checks(card or {}).items() if not ok]
    if fails:
        return {"ok": False, "fields": {}, "messages": ["Complete every earlier piece of evidence first: " + ", ".join(fails)]}
    if not J.gate_passed(card or {}, "m8_dossier"):
        return {"ok": False, "fields": {}, "messages": ["Confirm the dossier first."]}
    return {"ok": True}


_add(Gate("m8_defend", "CC2-M8", "Defend the design",
          "Aster needs a best guess for the stored pattern nearest a damaged cue, and also wants to know how plausible other states are. Answer three questions, then commit the journal.",
          (one("stable", "A stable Hopfield endpoint may still be wrong because…", O(("assumptions", "stability only means no unit wants to change - it need not be the intended memory"),
                                                                                   ("bug", "the network always has an arithmetic bug"), ("energy", "energy descent proves the intended memory")), "assumptions",
               feedback={"bug": "The arithmetic can be exactly right and the endpoint still unintended.", "energy": "Energy descent shows settling, not which minimum is reached."}),
           one("sample", "A Boltzmann sample is not a certainty because…", O(("draw", "it is a random draw whose frequencies only approximate the exact probabilities"), ("exact", "it equals the exact distribution"), ("T0", "temperature is zero")), "draw",
               feedback={"exact": "Compare an exact probability with a small-sample frequency.", "T0": "Temperature is strictly positive in this model."}),
           many("method", "A sound plan for Aster's two questions", O(("hopfield", "use the Hopfield settle for a single best-guess endpoint"), ("dist", "use an exact distribution for plausibility of states"),
                                                                       ("limits", "report the limitations, including that a stable endpoint may be spurious"), ("trust", "trust whichever result looks cleaner")),
                {"hopfield", "dist", "limits"}, feedback={"trust": "Choosing by appearance ignores the evidence you collected."}, lo=1, hi=4)),
          custom=_defend_custom, hints=("Think about which model gives which kind of output, and what each can fail to tell you.",),
          worked="Hopfield gives one deterministic endpoint (which may be spurious); the Boltzmann model gives probabilities (a sample is a draw); a sound plan uses both and reports limitations.",
          pass_message="Defended. The journal can now be committed."))



def check_gate(gate_id: str, answers: dict | None, card: Card | None = None) -> dict:
    """Pure validation: {passed, fields: {fid: {state, message, rows?}}, messages, answered}. Missing answers never pass."""
    gate = GATES[gate_id]
    answers = dict(answers or {})
    results = {f.id: check_field(f, answers) for f in gate_fields(gate, card)}
    ok = bool(results) and all(r["state"] == OK for r in results.values())
    messages: list[str] = []
    if gate.custom is not None:
        extra = gate.custom(answers, card)
        results.update(extra.get("fields", {}))
        messages.extend(extra.get("messages", []))
        ok = bool(results) and all(r["state"] == OK for r in results.values()) and bool(extra.get("ok", True))
    answered = any(r["state"] != MISSING for r in results.values())
    return {"passed": bool(ok), "fields": results, "messages": messages, "answered": answered}
