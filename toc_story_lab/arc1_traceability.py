"""Arc 1 traceability matrix ("Can This String Pass?": Languages, Alphabets
and Membership).

Course-scoped documentation (per CLAUDE.md S91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place, matching the Arc 6-12 traceability files'
structure exactly. `ARC1_TRACEABILITY` is a tuple of per-mission records;
every `mission_id`, `concepts` entry, and `sandbox_tools` entry named here
is a real, resolvable ID in this course's own mission/concept/sandbox
registries - `stage_modes` for every record below was extracted directly
from the real TOC-1.N.yaml files (never hand-typed from memory), the same
verification discipline used for Arc 6-12 (stabilization-pass Phase 6).

Written retroactively (Arc 1 was implemented before this course adopted
the traceability-file requirement in Arc 6), so this reflects the
ACTUALLY-implemented arc, not a blueprint.
"""

from __future__ import annotations

ARC1_TRACEABILITY = (
    {
        "mission_id": "TOC-1.1",
        "title": "The Specimen Tray",
        "syllabus_requirement": "Introduce symbols, alphabets, and strings, and ground the whole arc in an investigative, hypothesis-first stance before any formal notation.",
        "arc_objective": "Let the learner classify unlabeled strings by their own judgment first, so a hypothesis is something THEY form, not something handed to them.",
        "stage_modes": ["text", None, "build", "symbol", "alphabet", "string_intro", "validity", "choice", "completion"],
        "concepts": ["symbol", "alphabet", "string", "hypothesis"],
        "formal_terms": ["symbol", "alphabet (Sigma)", "string", "hypothesis"],
        "visual_components": [
            "specimen_tray.py (Specimen Tray - classify strings before any rule is revealed)",
            "hypothesis_lens.py (Hypothesis Lens - build mode, record a first hypothesis)",
            "symbol_alphabet_string.py (symbol/alphabet/string-validity introductions)",
        ],
        "sandbox_tools": ["toc_build_a_string"],
        "assessment": "Classified a real tray of strings by own judgment; formed and recorded a testable hypothesis; validated candidate strings against a given alphabet.",
        "misconceptions_targeted": [
            "A hypothesis must already be correct before it can be tested.",
            "An alphabet is the same thing as a string.",
        ],
    },
    {
        "mission_id": "TOC-1.2",
        "title": "Anatomy of a String",
        "syllabus_requirement": "Formalize string length and the empty string, and give the minimum vocabulary of sets needed for languages.",
        "arc_objective": "Untangle three easily-confused zero-like objects (epsilon, the empty set, and the singleton set containing epsilon) before they can be silently conflated later.",
        "stage_modes": ["anatomy", "empty_string", "triad", "set_intro", "choice", "completion"],
        "concepts": ["string_length", "empty_string", "empty_set"],
        "formal_terms": ["|w| (string length)", "epsilon (empty string)", "empty set (∅)", "singleton set ({ε})"],
        "visual_components": [
            "symbol_alphabet_string.py (anatomy mode - click through a string's positions)",
            "epsilon_and_sets.py (empty_string/triad modes - epsilon vs ∅ vs {ε})",
        ],
        "sandbox_tools": ["toc_string_anatomy_explorer"],
        "assessment": "Determined a string's length using |w| notation on real positions; correctly distinguished ε, ∅, and {ε} from one another.",
        "misconceptions_targeted": [
            "The empty string ε and the empty set ∅ are the same object.",
            "A string of zero symbols is not really a valid string.",
        ],
    },
    {
        "mission_id": "TOC-1.3",
        "title": "All the Strings There Could Be",
        "syllabus_requirement": "Introduce Sigma-star and define a language as a set of strings, distinct from its description.",
        "arc_objective": "Show Sigma-star as a never-ending, systematically-generated collection before defining a language as a chosen slice of it.",
        "stage_modes": ["text", "sigma_star", "language_intro", "subset", "choice", "completion"],
        "concepts": ["sigma_star", "language", "subset"],
        "formal_terms": ["Σ* (Sigma-star)", "language (L)", "L ⊆ Σ*"],
        "visual_components": [
            "epsilon_and_sets.py (sigma_star mode - all finite strings, length by length)",
            "language_and_membership.py (language_intro/subset modes)",
        ],
        "sandbox_tools": ["toc_sigma_star_explorer", "toc_language_workshop"],
        "assessment": "Explored Σ* length-by-length; distinguished a language's description from the language itself; confirmed L ⊆ Σ* for a real language.",
        "misconceptions_targeted": [
            "A language's written description IS the language.",
            "Σ* eventually stops growing.",
        ],
    },
    {
        "mission_id": "TOC-1.4",
        "title": "Does It Belong?",
        "syllabus_requirement": "Formalize membership (w ∈ L / w ∉ L), finite vs. infinite languages, and concatenation.",
        "arc_objective": "Ground w ∈ L in a worked example and a predict-before-reveal Membership Inspector, then immediately contrast it against the set-vs-set claim S ⊆ L before the two ever get confused in a later arc.",
        "stage_modes": ["membership", "membership_vs_subset", "finite_infinite", "concatenation", "choice", "completion"],
        "concepts": ["membership", "subset", "finite_infinite_language", "concatenation"],
        "formal_terms": ["w ∈ L", "w ∉ L", "finite language", "infinite language", "concatenation (wv)"],
        "visual_components": [
            "language_and_membership.py (membership mode - Membership Inspector; membership_vs_subset mode - stabilization-pass addition, element-question-vs-set-question contrast with a deliberate near-confusion trap)",
            "finite_infinite_concat.py (finite_infinite/concatenation modes)",
        ],
        "sandbox_tools": ["toc_language_workshop"],
        "assessment": "Used w ∈ L / w ∉ L with a real worked example; correctly distinguished an element question from a set question on a near-confusion case; distinguished finite from infinite languages; concatenated strings and confirmed order matters.",
        "misconceptions_targeted": [
            "w ∈ L and S ⊆ L are interchangeable ways of asking the same question.",
            "One element of S belonging to L is enough for S ⊆ L to hold.",
            "A language cannot be infinite if every string in it is finite.",
        ],
    },
    {
        "mission_id": "TOC-1.5",
        "title": "Attack Your Rule",
        "syllabus_requirement": "Teach the evidence-vs-proof distinction through deliberate counterexample-hunting, and let the learner construct a language themselves.",
        "arc_objective": "Turn hypothesis-testing adversarial: the learner must try to BREAK their own rule, not just confirm it, then build a language from scratch and repeat the loop twice more on unfamiliar cases.",
        "stage_modes": ["attack", None, None, "text", None, "build", "attack", "text", None, "build", "attack", None, "choice", "completion"],
        "concepts": ["counterexample", "evidence_vs_proof", "hypothesis"],
        "formal_terms": ["counterexample", "evidence", "proof"],
        "visual_components": [
            "hypothesis_lens.py (attack mode - deliberate counterexample search)",
            "specimen_tray.py (repeat the classify step on new cases)",
            "case_file.py (Case File recording each investigation)",
            "language_construction.py (build mode - construct a language from scratch)",
        ],
        "sandbox_tools": ["toc_language_workshop"],
        "assessment": "Deliberately searched for counterexamples rather than only confirming; explained what a counterexample does and does not prove; built a language from a chosen alphabet/rule; repeated the full investigation loop on two unfamiliar cases.",
        "misconceptions_targeted": [
            "Testing many strings that all fit a rule proves the rule correct.",
            "A counterexample only matters if you go looking for confirming examples first.",
        ],
    },
    {
        "mission_id": "TOC-1.6",
        "title": "Formalize the Case",
        "syllabus_requirement": "Consolidate every Arc 1 term into formal notation and close with an independent capstone investigation.",
        "arc_objective": "Restate the whole arc's vocabulary formally, then hand the learner a genuinely unfamiliar language to classify start-to-finish without further scaffolding, closing with the open question of what a machine would need to remember.",
        "stage_modes": ["consolidation", "reference_table", "text", None, "build", "attack", "triad", "sigma_star", "finite_infinite", "concatenation", "membership_check", "consolidation", None, "bridge", "question", "completion"],
        "concepts": ["symbol", "alphabet", "string", "empty_string", "sigma_star", "language", "membership", "concatenation", "evidence_vs_proof"],
        "formal_terms": ["Σ", "w", "|w|", "ε", "Σ*", "L", "w ∈ L", "wv"],
        "visual_components": [
            "final_investigation.py (consolidation/reference_table/bridge modes)",
            "hypothesis_lens.py, specimen_tray.py, epsilon_and_sets.py, finite_infinite_concat.py (independent capstone reuse)",
            "case_file.py (the closing Case File entry)",
        ],
        "sandbox_tools": ["toc_language_workshop", "toc_sigma_star_explorer"],
        "assessment": "Restated every Arc 1 term in formal notation; independently classified, tested, and reasoned about an unfamiliar language end to end; articulated what a machine would need to remember to answer membership questions symbol by symbol.",
        "misconceptions_targeted": [
            "Formal notation is a separate topic from the informal ideas already learned.",
            "Classifying a language requires seeing the whole string at once (the arc's own bridge into Arc 2's sequential-input framing).",
        ],
    },
)
