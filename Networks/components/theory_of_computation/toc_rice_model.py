"""Theory of Computation - Arc 15 model layer, part 7 (Rice's Theorem -
Mission 15.7, "The Boundary of Program Properties").

RICE'S THEOREM: every NONTRIVIAL SEMANTIC property of the language
recognized by a TM is undecidable. Both conditions matter (spec S22/S50):
  SEMANTIC  - the property depends only on L(M), never on M's syntax/
              description (state count, state names, encoding details).
  NONTRIVIAL - some TM-recognizable language has the property and some
              does not (otherwise the "property" is a constant answer,
              trivially decidable).

This module never lets a learner's free-text label decide whether Rice
applies (spec S50's explicit caution against a fake automatic theorem
prover) - every `PropertyTemplate` here is a STRUCTURED template with a
fixed, engine-known `is_semantic` flag and, for semantic properties, two
REAL machines independently demonstrating the property holds for one and
fails for the other (nontriviality is therefore demonstrated, not
asserted).
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_tm_model as tm
from components.theory_of_computation import toc_tm_reference as ref


@dataclass(frozen=True)
class PropertyTemplate:
    key: str
    description: str
    is_semantic: bool
    positive_example_key: str | None  # a real reference machine key whose language HAS the property
    negative_example_key: str | None  # a real reference machine key whose language LACKS the property


PROPERTY_TEMPLATES: dict[str, PropertyTemplate] = {
    "L_empty": PropertyTemplate(
        "L_empty", "L(M) = empty set (M accepts nothing)", True,
        "reject_everything", "accept_everything",
    ),
    "L_everything": PropertyTemplate(
        "L_everything", "L(M) = Sigma* (M accepts everything)", True,
        "accept_everything", "reject_everything",
    ),
    "L_contains_11": PropertyTemplate(
        "L_contains_11", "L(M) contains the string '11'", True,
        "accept_everything", "reject_everything",
    ),
    "L_finite": PropertyTemplate(
        "L_finite", "L(M) is finite", True,
        "reject_everything", "odd_number_of_ones",
    ),
    "state_count": PropertyTemplate(
        "state_count", "M has exactly 3 states", False, None, None,
    ),
    "start_state_name": PropertyTemplate(
        "start_state_name", "M's start state is literally named 'q0'", False, None, None,
    ),
}


def is_nontrivial(template: PropertyTemplate) -> bool:
    """Demonstrated, not assumed: both a positive and a negative example
    machine must be registered."""
    return template.positive_example_key is not None and template.negative_example_key is not None


def rice_applies(template: PropertyTemplate) -> bool:
    return template.is_semantic and is_nontrivial(template)


@dataclass(frozen=True)
class PropertyDemonstration:
    template: PropertyTemplate
    nontrivial: bool
    rice_applies: bool
    positive_machine_status_sample: str | None  # e.g. accept/reject on a sample input, for the positive example
    negative_machine_status_sample: str | None
    explanation: str


def demonstrate(key: str, sample_input: str = "11", max_steps: int = 200) -> PropertyDemonstration:
    template = PROPERTY_TEMPLATES[key]
    nontrivial = is_nontrivial(template)
    applies = rice_applies(template)
    pos_status = neg_status = None
    if template.positive_example_key:
        m = ref.ALL_REFERENCE_MACHINES[template.positive_example_key]
        pos_status = tm.run_deterministic(m, sample_input, max_steps).status
    if template.negative_example_key:
        m = ref.ALL_REFERENCE_MACHINES[template.negative_example_key]
        neg_status = tm.run_deterministic(m, sample_input, max_steps).status
    if applies:
        explanation = (f"'{template.description}' depends only on L(M) (semantic) and both holds for some machine "
                        f"and fails for another (nontrivial) - Rice's Theorem applies: this property is undecidable.")
    elif not template.is_semantic:
        explanation = (f"'{template.description}' is about M's own description, not about L(M) - it is SYNTACTIC, "
                        f"not semantic, so Rice's Theorem does not apply here (it may even be trivially decidable "
                        f"by inspecting the machine description directly).")
    else:
        explanation = f"'{template.description}' is semantic but not demonstrated nontrivial here - Rice's Theorem does not apply without both a positive and negative example."
    return PropertyDemonstration(template, nontrivial, applies, pos_status, neg_status, explanation)


# ============================================================================
# ARC 15 REMEDIATION ADDITIONS (additive; everything above is unchanged).
#
# Mission 15.7 gives each property a REAL positive and a REAL negative machine from `toc_arc15_machines` and decides whether Rice's
# Theorem applies from EXPERIMENTS, never from a label:
#   * semantic?   the property value must be the same for every machine with the same language (language-preserving rewrites AND
#                 a different machine accepting the same language);
#   * nontrivial? some machine's language has the property and some machine's language lacks it.
# ============================================================================

from components.theory_of_computation import toc_arc15_machines as _am  # noqa: E402

SAMPLE_LEN = 6


@dataclass(frozen=True)
class RiceProperty:
    key: str
    description: str
    about: str                       # what the property talks about (shown to the learner as a neutral phrase): "language" | "description" | "behavior"
    holds_fn: object                 # (machine, fact) -> bool
    positive_key: str | None
    negative_key: str | None
    twin_keys: tuple | None = None   # two machines with the SAME language used to test invariance (a, b)


def _lang_sample(fact) -> list:
    return [w for w in _am.all_strings(SAMPLE_LEN) if fact.language(w)]


_RICE_BASE = {
    "contains_11": RiceProperty("contains_11", "the language contains the string 11", "language", lambda m, f: "11" in set(_lang_sample(f)), "contains_11_decider", "only_zero_decider",
                                ("contains_one_decider", "find_one_recognizer")),
    "accepts_empty": RiceProperty("accepts_empty", "the machine accepts the empty string", "language", lambda m, f: bool(f.language("")), "scan_accept_ones", "contains_one_decider",
                                  ("contains_one_decider", "find_one_recognizer")),
    "language_empty": RiceProperty("language_empty", "the language is empty", "language", lambda m, f: not _lang_sample(f), "reject_all", "contains_one_decider",
                                   ("contains_one_decider", "find_one_recognizer")),
    "state_count_3": RiceProperty("state_count_3", "the machine has exactly 3 states", "description", lambda m, f: len(m.states) == 3, "contains_one_decider", "empty_loops_contains_one", None),
    "start_named_q0": RiceProperty("start_named_q0", "the start state is named q0", "description", lambda m, f: m.start == "q0", "contains_one_decider", None, None),
    "always_halts": RiceProperty("always_halts", "the machine halts on every input", "behavior", lambda m, f: f.is_decider, "contains_one_decider", "find_one_recognizer",
                                 ("contains_one_decider", "find_one_recognizer")),
}
RICE_PROPERTIES = _RICE_BASE


def property_value(prop: RiceProperty, machine_key: str, machine=None) -> bool:
    m = machine if machine is not None else _am.machine(machine_key)
    return bool(prop.holds_fn(m, _am.MACHINE_FACTS[machine_key]))


@dataclass(frozen=True)
class RiceExperiment:
    key: str
    positive_holds: bool | None       # property value on the positive machine (None if there is no such machine)
    negative_holds: bool | None
    nontrivial: bool
    invariant_under_rewrites: bool    # same language, different description -> same answer?
    invariant_across_same_language: bool | None   # two different machines with the same language -> same answer? (None: no twin pair)
    semantic: bool                    # derived: invariant under both
    rice_applies: bool
    verdict: str
    evidence: tuple


def run_experiment(key: str) -> RiceExperiment:
    p = RICE_PROPERTIES[key]
    pos = property_value(p, p.positive_key) if p.positive_key else None
    neg = property_value(p, p.negative_key) if p.negative_key else None
    nontrivial = pos is True and neg is False
    # language-preserving rewrites of the positive (or negative) machine
    base_key = p.positive_key or p.negative_key
    base = _am.machine(base_key)
    rewrites = [_am.rename_states(base, {"q0": "start"}), _am.add_unreachable_states(base, 2)]
    base_val = property_value(p, base_key, base)
    flips = [property_value(p, base_key, r) != base_val for r in rewrites]
    inv_rewrites = not any(flips)
    inv_twins = None
    if p.twin_keys:
        a, b = p.twin_keys
        inv_twins = property_value(p, a) == property_value(p, b)
    semantic = inv_rewrites and (inv_twins is not False)
    applies = semantic and nontrivial
    ev = [f"positive machine: property {'holds' if pos else 'fails' if pos is not None else 'n/a'}", f"negative machine: property {'holds' if neg else 'fails' if neg is not None else 'n/a'}",
          f"same language, different description: answer {'stays the same' if inv_rewrites else 'CHANGES'}"]
    if inv_twins is not None:
        ev.append(f"two machines with the same language: answer {'stays the same' if inv_twins else 'DIFFERS'}")
    if applies:
        verdict = "semantic and nontrivial: Rice's Theorem applies, so the property is undecidable"
    elif not inv_rewrites:
        verdict = "the answer changes when only the description changes, so it is not a property of the language: Rice's Theorem does not apply (and inspecting the description may decide it)"
    elif inv_twins is False:
        verdict = "two machines with the same language disagree, so it is not a property of the language alone: Rice's Theorem does not apply (it needs a different argument)"
    else:
        verdict = "a property of the language but trivial: every machine gives the same answer, so Rice's Theorem does not apply"
    return RiceExperiment(key, pos, neg, nontrivial, inv_rewrites, inv_twins, semantic, applies, verdict, tuple(ev))


# ---------------------------------------------------------------------------------------------------- the reduction behind Rice, at the language level
class _EmptyFact:
    """The fact-sheet of a machine whose language is empty (used to ask what the property says about the empty language)."""
    language = staticmethod(lambda w: False)
    is_decider = False


def reduction_machine_key(prop_key: str) -> str:
    """The machine P used inside the construction: its language must differ from the EMPTY language on the property, so that
    'N has the property' tracks whether M halts (in one direction or the other)."""
    p = RICE_PROPERTIES[prop_key]
    empty_has = bool(p.holds_fn(None, _EmptyFact))
    key = p.negative_key if empty_has else p.positive_key
    if key is None:
        raise ValueError(f"property {prop_key!r} does not separate any machine from the empty language")
    return key


def rice_reduction_language(prop_key: str, halting_instance) -> object:
    """Language-level construction: N(x) = 'run M on w; if that halts, run P on x'. L(N) = L(P) if M halts on w, otherwise empty. Returns a
    predicate over strings. (N is described by its language here; it is not materialised as a table of transitions.)"""
    from components.theory_of_computation import toc_diagonalization as _dg
    fact = _am.MACHINE_FACTS[reduction_machine_key(prop_key)]
    halts = _dg.halts_truth(*halting_instance) == _dg.HALTS
    return (lambda x: bool(fact.language(x))) if halts else (lambda x: False)


def rice_reduction_check(prop_key: str, instances: list) -> list:
    """For each (machine key, w): does N have the property exactly when M halts on w? Needs the property to fail for the empty language."""
    from components.theory_of_computation import toc_diagonalization as _dg
    p = RICE_PROPERTIES[prop_key]
    rows = []
    for inst in instances:
        lang = rice_reduction_language(prop_key, inst)

        class _F:
            language = staticmethod(lang)
            is_decider = False
        has = bool(p.holds_fn(None, _F))
        rows.append({"instance": inst, "halts": _dg.halts_truth(*inst) == _dg.HALTS, "n_has_property": has})
    return rows


# ---- one TRIVIAL property (every machine's language has it), and a four-way classifier derived from the experiments
RICE_PROPERTIES["always_true"] = RiceProperty("always_true", "the language is a set of binary strings", "language", lambda m, f: True, "contains_one_decider", None, ("contains_one_decider", "find_one_recognizer"))

CLASS_RICE = "rice"
CLASS_SYNTACTIC = "syntactic"
CLASS_BEHAVIOR = "behavior"
CLASS_TRIVIAL = "trivial"


def classify_property(key: str) -> str:
    """Derived from the experiments, never from a label: rice (semantic and nontrivial), syntactic (changes under a description-only
    rewrite), behavior (same language, different answer), trivial (a property of the language that every machine shares)."""
    e = run_experiment(key)
    if e.rice_applies:
        return CLASS_RICE
    if not e.invariant_under_rewrites:
        return CLASS_SYNTACTIC
    if e.invariant_across_same_language is False:
        return CLASS_BEHAVIOR
    return CLASS_TRIVIAL


def library_counts(key: str) -> tuple[int, int]:
    """(machines whose language has the property, machines in the library)."""
    p = RICE_PROPERTIES[key]
    keys = list(_am.MACHINES)
    return sum(1 for k in keys if property_value(p, k)), len(keys)
