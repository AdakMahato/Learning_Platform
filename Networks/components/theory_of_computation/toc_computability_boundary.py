"""Theory of Computation - Arc 15 model layer, part 8 (the computability
boundary map - spec S9/S30/S91).

A small, DATA-DRIVEN hierarchy - never a hand-drawn decorative diagram
(spec S66). The nested chain REGULAR ⊂ CONTEXT_FREE ⊂ DECIDABLE ⊂
RECOGNIZABLE is a real strict-containment chain (each level is a genuine
superset of the previous, established across this course's own earlier
arcs); NOT_RECOGNIZABLE sits entirely outside RECOGNIZABLE, not "above"
it in the same containment sense - `is_nested_subset_of` only ever
compares the first four levels for exactly this reason.

Every example named here is a real language this course has already
established the classification for in an earlier arc (Arc 1-14), or in
this arc's own diagonalization/complement work - never introduced fresh
here without justification.
"""

from __future__ import annotations

from dataclasses import dataclass

NESTED_LEVELS = ("REGULAR", "CONTEXT_FREE", "DECIDABLE", "RECOGNIZABLE")
NOT_RECOGNIZABLE = "NOT_RECOGNIZABLE"
ALL_LEVELS = NESTED_LEVELS + (NOT_RECOGNIZABLE,)


@dataclass(frozen=True)
class BoundaryExample:
    level: str
    language_label: str
    justification: str
    established_in: str


BOUNDARY_EXAMPLES: dict[str, BoundaryExample] = {
    "REGULAR": BoundaryExample(
        "REGULAR", "0*1*",
        "Recognized by a DFA with finitely many states - no counting is required.",
        "Arc 3-4 (DFA/NFA)",
    ),
    "CONTEXT_FREE": BoundaryExample(
        "CONTEXT_FREE", "0^n1^n",
        "Recognized by a PDA using its stack to count, but proved non-regular by the Pumping Lemma (Arc 7-8).",
        "Arc 9-10 (PDA/CFG); non-regularity proved Arc 8",
    ),
    "DECIDABLE": BoundaryExample(
        "DECIDABLE", "0^n1^n2^n",
        "Recognized (and decided) by the Arc 14 mark-sweep-return Turing machine, but proved beyond every PDA/CFG "
        "by the CFL Pumping Lemma (Arc 13).",
        "Arc 14 (Turing machine); non-context-freeness proved Arc 13",
    ),
    "RECOGNIZABLE": BoundaryExample(
        "RECOGNIZABLE", "HALT",
        "A real recognizer exists (simulate M on w; accept if it halts), but no decider can exist (Arc 15 "
        "diagonalization).",
        "Arc 15 (this arc)",
    ),
    "NOT_RECOGNIZABLE": BoundaryExample(
        "NOT_RECOGNIZABLE", "complement(HALT)",
        "If this were also recognizable, dovetailing it with HALT's own recognizer would decide HALT - "
        "contradicting HALT's undecidability.",
        "Arc 15 (this arc)",
    ),
}


def level_index(level: str) -> int:
    return NESTED_LEVELS.index(level)


def is_nested_subset_of(inner: str, outer: str) -> bool:
    """True iff `inner` is one of the 4 nested levels and is contained in
    (or equal to) `outer`, also one of the 4 nested levels. NOT_RECOGNIZABLE
    is never a valid argument here - it sits outside the nested chain."""
    if inner not in NESTED_LEVELS or outer not in NESTED_LEVELS:
        return False
    return level_index(inner) <= level_index(outer)


def classify_relationship(a: str, b: str) -> str:
    if a == b:
        return f"{a} = {b} (same level)"
    if a in NESTED_LEVELS and b in NESTED_LEVELS:
        if is_nested_subset_of(a, b):
            return f"{a} ⊂ {b} (every {a} language is also {b})"
        return f"{b} ⊂ {a} (every {b} language is also {a})"
    return f"{a} and {b} are not comparable in the nested chain (one is NOT_RECOGNIZABLE)"


# ============================================================================
# ARC 15 REMEDIATION ADDITIONS (additive; everything above is unchanged).
#
# A catalog of problems for the boundary map (Mission 15.8). Each problem carries its TIGHTEST level plus the argument that places
# it there. `belongs_to` is derived from the nested chain; the tests compare it with a separately hand-derived matrix.
# ============================================================================

@dataclass(frozen=True)
class Problem:
    key: str
    title: str
    level: str                      # the tightest class it belongs to (one of ALL_LEVELS)
    why_in: str                     # why it is in that class
    why_not_lower: str              # why it is not in the next smaller class (or why nothing recognizes it)
    kind: str                       # "language" | "decision problem about programs"


PROBLEMS_15_8: dict = {
    "EVEN_ONES": Problem("EVEN_ONES", "binary strings with an even number of 1s", "REGULAR",
                         "a DFA with two states (even / odd so far) accepts exactly these strings", "it is regular already: nothing smaller in the chain is claimed", "language"),
    "PALINDROMES": Problem("PALINDROMES", "binary palindromes", "CONTEXT_FREE",
                           "the grammar S -> 0S0 | 1S1 | 0 | 1 | epsilon generates exactly them", "not regular: remembering the first half takes unbounded memory (Pumping Lemma)", "language"),
    "ANBNCN": Problem("ANBNCN", "0^n 1^n 2^n", "DECIDABLE",
                      "a Turing machine can mark one 0, one 1 and one 2 per sweep and always halts", "not context-free: no pair of pumpable regions can keep three counts equal (CFL Pumping Lemma)", "language"),
    "A_DFA": Problem("A_DFA", "A_DFA: does this DFA accept this string?", "DECIDABLE",
                     "simulate the DFA on the string: it takes exactly |w| steps", "(a decision problem about programs; its instances are descriptions)", "decision problem about programs"),
    "E_DFA": Problem("E_DFA", "E_DFA: does this DFA accept no string at all?", "DECIDABLE",
                     "mark the states reachable from the start; the language is empty iff no accept state is marked", "(a decision problem about programs)", "decision problem about programs"),
    "HALT": Problem("HALT", "HALT: does machine M halt on input w?", "RECOGNIZABLE",
                    "simulate M on w and accept if the simulation halts", "no decider exists: diagonalization (Mission 15.4)", "decision problem about programs"),
    "A_TM": Problem("A_TM", "A_TM: does machine M accept input w?", "RECOGNIZABLE",
                    "simulate M on w and accept if M accepts", "no decider exists: HALT reduces to it (Mission 15.5)", "decision problem about programs"),
    "PCP": Problem("PCP", "PCP: does this domino set have a match?", "RECOGNIZABLE",
                   "search all sequences by length; accept when a match appears", "no decider exists: it carries computation histories (Mission 15.6)", "decision problem about programs"),
    "NONEMPTY_TM": Problem("NONEMPTY_TM", "does machine M accept at least one string?", "RECOGNIZABLE",
                           "dovetail M over all strings; accept as soon as any run accepts", "undecidable by Rice's Theorem (nontrivial and semantic)", "decision problem about programs"),
    "CO_HALT": Problem("CO_HALT", "complement of HALT: does M run forever on w?", "NOT_RECOGNIZABLE",
                       "(it is outside the recognizable languages)", "a recognizer for it together with HALT's recognizer would, dovetailed, decide HALT", "decision problem about programs"),
    "E_TM": Problem("E_TM", "E_TM: does machine M accept no string at all?", "NOT_RECOGNIZABLE",
                    "(it is the complement of NONEMPTY_TM)", "NONEMPTY_TM is recognizable but not decidable, so its complement cannot be recognizable", "decision problem about programs"),
    "EQ_TM": Problem("EQ_TM", "EQ_TM: do machines M1 and M2 accept the same language?", "NOT_RECOGNIZABLE",
                     "(neither this problem nor its complement is recognizable)", "both EQ_TM and its complement can be shown unrecognizable by reductions from the complement of A_TM and from A_TM", "decision problem about programs"),
}


def belongs_to(problem_key: str, cls: str) -> bool:
    """Is the problem a member of the class `cls` (one of the four nested classes)? A REGULAR problem is also CONTEXT_FREE, DECIDABLE and RECOGNIZABLE."""
    lvl = PROBLEMS_15_8[problem_key].level
    if lvl == NOT_RECOGNIZABLE or cls not in NESTED_LEVELS:
        return False
    return level_index(lvl) <= level_index(cls)


COMPLEMENT_RECOGNIZABLE = {"CO_HALT": True, "E_TM": True, "EQ_TM": False}      # only needed for the unrecognizable problems


def placement_questions(problem_key: str) -> list:
    """The questions that place a problem, answered from its level: (question, answer)."""
    lvl = PROBLEMS_15_8[problem_key].level
    decider = lvl in ("REGULAR", "CONTEXT_FREE", "DECIDABLE")
    recognizer = decider or lvl == "RECOGNIZABLE"
    comp = True if decider else False if lvl == "RECOGNIZABLE" else COMPLEMENT_RECOGNIZABLE[problem_key]
    return [("Is there a decider (a machine that always halts with the right answer)?", decider),
            ("Is there a recognizer (a machine that accepts exactly the members)?", recognizer),
            ("Is the complement recognizable?", comp)]


def brute_force_growth(n: int) -> int:
    """Number of assignments a brute-force SAT decider must try for n variables: decidable, yet 2^n."""
    return 2 ** n


# ============================================================================
# CHOMSKY HIERARCHY LENS (additive). A second, DIFFERENT classification from the computability chain above:
#   Chomsky classes sort LANGUAGES/GRAMMARS by the form of the rules (equivalently, by the memory a machine needs);
#   the computability chain sorts what machines can DECIDE or RECOGNIZE.
# Containment: Type-3 (regular) ⊂ Type-2 (context-free) ⊂ Type-1 (context-sensitive) ⊂ Type-0 (unrestricted).
# (The empty string is handled by the usual convention for context-sensitive grammars; it does not change any class here.)
# ============================================================================

CHOMSKY_ORDER = ("TYPE_3", "TYPE_2", "TYPE_1", "TYPE_0")           # smallest class first
CHOMSKY_NAMES = {"TYPE_3": "Type-3: regular", "TYPE_2": "Type-2: context-free", "TYPE_1": "Type-1: context-sensitive", "TYPE_0": "Type-0: unrestricted"}
CHOMSKY_MODEL = {"TYPE_3": "finite automaton", "TYPE_2": "pushdown automaton", "TYPE_1": "linear-bounded automaton (a Turing machine confined to the input's length)", "TYPE_0": "Turing machine"}
CHOMSKY_RULE_SHAPE = {"TYPE_3": "A → wB or A → w (one nonterminal on the left, at most one on the far right)", "TYPE_2": "A → anything (one nonterminal on the left)",
                      "TYPE_1": "α → β with |α| ≤ |β| (no rule shrinks the string)", "TYPE_0": "α → β with no restriction"}


def chomsky_contains(inner: str, outer: str) -> bool:
    """Is every `inner` language also an `outer` language? (Type-3 ⊂ Type-2 ⊂ Type-1 ⊂ Type-0, each also contained in itself.)"""
    return CHOMSKY_ORDER.index(inner) <= CHOMSKY_ORDER.index(outer)


@dataclass(frozen=True)
class ChomskyGrammar:
    key: str
    title: str
    productions: tuple            # ((lhs, rhs), ...); uppercase letters are nonterminals, everything else terminals; rhs "" is the empty string
    language_label: str
    language_member: object       # predicate over terminal strings: the language the grammar was DESIGNED to generate
    language_class: str           # the smallest Chomsky class of the LANGUAGE (established by an argument elsewhere in the course, see `why`)
    why: str
    form_cap_extra: int = 0       # extra sentential-form length allowed when generating (for rules that shrink the string)


def _prod_text(p) -> str:
    return f"{p[0]} → {p[1] or 'ε'}"


def classify_grammar_form(productions, start: str = "S") -> str:
    """The smallest class whose RULE SHAPE the grammar satisfies. This is about the grammar's FORM, not about the language it generates."""
    import re as _re
    if all(len(l) == 1 and l.isupper() for l, _ in productions):
        if all(_re.fullmatch(r"[^A-Z]*[A-Z]?", r) for _, r in productions):
            return "TYPE_3"
        return "TYPE_2"
    start_on_right = any(start in r for _, r in productions)
    for l, r in productions:
        if len(l) > len(r) and not (l == start and r == "" and not start_on_right):
            return "TYPE_0"
    return "TYPE_1"


def generate_strings(productions, max_len: int, start: str = "S", form_cap_extra: int = 0, limit: int = 200000) -> set:
    """All terminal strings of length <= max_len derivable from `start`, searching sentential forms up to max_len + form_cap_extra long (breadth first).
    For grammars whose rules never shrink the string the cap is exact; with shrinking rules it is a BOUNDED search (evidence, not proof)."""
    cap = max_len + form_cap_extra
    seen, frontier, out = {start}, [start], set()
    while frontier and len(seen) < limit:
        nxt = []
        for form in frontier:
            for l, r in productions:
                i = form.find(l)
                while i != -1:
                    new = form[:i] + r + form[i + len(l):]
                    if len(new) <= cap and new not in seen:
                        seen.add(new)
                        nxt.append(new)
                        if not any(c.isupper() for c in new) and len(new) <= max_len:
                            out.add(new)
                    i = form.find(l, i + 1)
        frontier = nxt
    if not any(c.isupper() for c in start):
        out.add(start)
    return out


CHOMSKY_GRAMMARS: dict = {
    "even_ones": ChomskyGrammar("even_ones", "Grammar G1", (("S", "0S"), ("S", "1T"), ("S", ""), ("T", "0T"), ("T", "1S")), "binary strings with an even number of 1s",
                                lambda w: w.count("1") % 2 == 0, "TYPE_3", "a DFA with two states (even / odd so far) accepts exactly these strings (Arc 3)", form_cap_extra=2),
    "palindromes": ChomskyGrammar("palindromes", "Grammar G2", (("S", "0S0"), ("S", "1S1"), ("S", "0"), ("S", "1"), ("S", "")), "binary palindromes",
                                  lambda w: w == w[::-1], "TYPE_2", "a pushdown automaton recognizes it; it is not regular by the Pumping Lemma (Arcs 8-10)", form_cap_extra=2),
    "anbncn": ChomskyGrammar("anbncn", "Grammar G3", (("S", "0SBC"), ("S", "0BC"), ("CB", "BC"), ("0B", "01"), ("1B", "11"), ("1C", "12"), ("2C", "22")), "0^n 1^n 2^n (n ≥ 1) - the Case #015 language",
                             lambda w: len(w) % 3 == 0 and len(w) > 0 and w == "0" * (len(w) // 3) + "1" * (len(w) // 3) + "2" * (len(w) // 3), "TYPE_1",
                             "a context-sensitive grammar generates it (G3, no rule shrinks the string), and it is not context-free by the CFL Pumping Lemma (Arc 13)"),
    "a_star_shrinking": ChomskyGrammar("a_star_shrinking", "Grammar G4", (("S", "aS"), ("S", "T"), ("aT", "")), "strings of a's (a*)",
                                       lambda w: set(w) <= {"a"}, "TYPE_3", "a one-state finite automaton accepts it - even though G4's own rules (a rule that erases) have the Type-0 form",
                                       form_cap_extra=3),
}

# Language placements for the synthesis: key -> (title, smallest Chomsky class, computability level or None, why)
CHOMSKY_LANGUAGES: dict = {
    "even_ones": ("binary strings with an even number of 1s", "TYPE_3", "DECIDABLE", "accepted by a DFA"),
    "palindromes": ("binary palindromes", "TYPE_2", "DECIDABLE", "generated by a context-free grammar, not regular"),
    "anbncn": ("0^n 1^n 2^n", "TYPE_1", "DECIDABLE", "generated by a context-sensitive grammar, not context-free"),
    "a_star": ("a* (strings of a's)", "TYPE_3", "DECIDABLE", "accepted by a one-state finite automaton"),
    "halt": ("HALT (the encodings <M,w> of halting pairs)", "TYPE_0", "RECOGNIZABLE", "recognized by a Turing machine; it is not decidable, and every context-sensitive language is decidable, so it is not context-sensitive"),
}

# Statements relating the two lenses: (statement, holds?). Hand-derived; "holds" is a statement of the standard results this course names.
LENS_STATEMENTS: tuple = (
    ("Every regular language is context-free, every context-free language is context-sensitive, and every context-sensitive language is unrestricted (Type-0).", True),
    ("The Type-0 (unrestricted) grammars generate exactly the Turing-recognizable languages.", True),
    ("Every context-sensitive language is decidable.", True),
    ("Every decidable language is context-sensitive.", False),
    ("HALT is a Type-0 language that is not context-sensitive.", True),
    ("A grammar whose rules have the Type-0 form must generate a language that is not context-free.", False),
    ("'Decidable' and 'Type-1' name the same class of languages.", False),
)


def chomsky_containment_chain() -> str:
    return " ⊂ ".join(CHOMSKY_NAMES[c].split(":")[0] for c in CHOMSKY_ORDER)
