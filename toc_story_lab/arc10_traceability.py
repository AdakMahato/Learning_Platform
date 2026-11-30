"""Arc 10 traceability matrix ("Build the Rules": Context-Free Grammars
and Structured Languages).

Course-scoped documentation (per CLAUDE.md §91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place. `ARC10_TRACEABILITY` is a tuple of per-mission
records; every `mission_id`, `concepts` entry, and `sandbox_tools` entry
named here is a real, resolvable ID in this course's own mission/concept/
sandbox registries.
"""

from __future__ import annotations

ARC10_TRACEABILITY = (
    {
        "mission_id": "TOC-10.1",
        "title": "From Patterns to Rules",
        "syllabus_requirement": "Discover recursive rules for generating a structured language via S -> 0S1 | ε, before naming CFG formally.",
        "arc_objective": "Bridge from the Case File's 0^n1^n investigation to a rule that GENERATES its members, established via hands-on growth before any formal notation.",
        "stage_modes": [
            "observe_pattern", "predict_next", "identify_recursive_step", "match_rule_pieces",
            "build_by_growth", "build_and_stop", "not_a_reading_machine", "misconception_check", "completion",
        ],
        "concepts": ["context_free_grammar", "derivation"],
        "formal_terms": ["context-free grammar", "recursive rule"],
        "visual_components": ["string_growth_lab.py (String Growth Lab, real engine-driven growth)"],
        "sandbox_tools": ["toc_string_growth_sandbox"],
        "assessment": "Real, engine-verified string construction; structured prediction and recursive-step identification.",
        "misconceptions_targeted": [
            "A grammar is a machine that reads input.",
            "Nonterminals are part of the final string.",
        ],
    },
    {
        "mission_id": "TOC-10.2",
        "title": "Anatomy of a Grammar",
        "syllabus_requirement": "Formalize G = (V, Sigma, P, S) after intuition; contrast right-linear grammar against general CFG shape.",
        "arc_objective": "Name every piece of the rule system just used, and make the ONE explicit comparison against Arc 5's restricted right-linear form.",
        "stage_modes": [
            "name_the_parts", "terminals_vs_nonterminals", "start_symbol_role", "production_shape",
            "formal_tuple_assembly", "recall_right_linear_form", "contrast_with_right_linear",
            "beyond_one_nonterminal", "formalize_definition", "completion",
        ],
        "concepts": ["nonterminal", "terminal", "production", "start_symbol", "context_free_grammar"],
        "formal_terms": ["nonterminal", "terminal", "production", "start symbol", "G = (V, Sigma, P, S)"],
        "visual_components": ["grammar_anatomy_inspector.py (Grammar Anatomy Inspector, real Grammar object inspection)"],
        "sandbox_tools": ["toc_grammar_anatomy_sandbox"],
        "assessment": "Correctly classified real symbols, assembled the formal 4-tuple, and identified the right-linear/general-CFG structural difference.",
        "misconceptions_targeted": [
            "A CFG's left-hand side can be anything.",
        ],
    },
    {
        "mission_id": "TOC-10.3",
        "title": "Grow a String, One Rule at a Time",
        "syllabus_requirement": "Introduce sentential forms, one-step derivation (=>) and multi-step derivation (=>*), refuting 'grammar reads input'.",
        "arc_objective": "Ground every future derivation in real, engine-computed steps - never scripted narration - and apply evidence-vs-proof to bounded derivation search.",
        "stage_modes": [
            "sentential_form_intro", "sentential_vs_string", "one_step_notation", "choose_and_apply",
            "explain_why_valid", "continue_derivation", "reach_completion_and_star_notation",
            "not_a_reading_machine", "nonterminals_never_final", "bounded_search_honesty", "verify_a_trace", "completion",
        ],
        "concepts": ["sentential_form", "one_step_derivation", "bounded_derivation_search"],
        "formal_terms": ["sentential form", "one-step derivation ⇒", "derivation ⇒*"],
        "visual_components": ["derivation_workbench.py (real step-by-step derivation engine)"],
        "sandbox_tools": ["toc_derivation_workbench_sandbox"],
        "assessment": "Correctly distinguished sentential forms from completed strings; explained step validity; verified a derivation step independently.",
        "misconceptions_targeted": [
            "One failed derivation attempt proves non-membership.",
            "Grammar is a machine that reads input (reinforced).",
        ],
    },
    {
        "mission_id": "TOC-10.4",
        "title": "One String, One Structure",
        "syllabus_requirement": "Teach parse trees as the structural representation of a derivation; show the same tree can arise from different derivation orders.",
        "arc_objective": "Make the derivation-vs-tree distinction concrete and directly demonstrate the arc's central guardrail with a real construction.",
        "stage_modes": [
            "from_derivation_to_tree", "tree_anatomy", "yield_definition", "identify_leaf_and_production",
            "build_your_own_tree", "same_choices_different_order", "tree_vs_derivation_distinction",
            "epsilon_leaf", "multi_nonterminal_branch", "read_productions_from_tree", "yield_independent_check", "completion",
        ],
        "concepts": ["parse_tree", "cfg_yield"],
        "formal_terms": ["parse tree", "yield"],
        "visual_components": ["parse_tree_studio.py (Parse Tree Studio, real tree construction via toc_cfg_engine)"],
        "sandbox_tools": ["toc_parse_tree_studio_sandbox"],
        "assessment": "Built a real tree via engine calls; independently verified yield(tree); directly confirmed same-choices/different-order builds the identical tree.",
        "misconceptions_targeted": [
            "Different derivation orders mean ambiguity.",
            "Parse tree and derivation are the same thing.",
        ],
    },
    {
        "mission_id": "TOC-10.5",
        "title": "Left, Right, or Same Tree?",
        "syllabus_requirement": "Teach leftmost/rightmost derivation via engine-generated (never hardcoded) sequences, synchronized to one parse tree.",
        "arc_objective": "Directly repair the misconception that leftmost/rightmost produce different structures, using real engine-generated derivations of the same target.",
        "stage_modes": [
            "intro_two_conventions", "leftmost_definition", "rightmost_definition", "engine_leftmost_trace",
            "engine_rightmost_trace", "compare_intermediate_forms", "confirm_same_final_tree",
            "synchronized_tree_scrub", "why_same_tree", "predict_next_expansion", "completion",
        ],
        "concepts": ["leftmost_derivation", "rightmost_derivation"],
        "formal_terms": ["leftmost derivation", "rightmost derivation"],
        "visual_components": ["derivation_comparator.py (Leftmost/Rightmost Comparator, engine-generated both ways)"],
        "sandbox_tools": ["toc_derivation_comparator_sandbox"],
        "assessment": "Compared real engine-generated leftmost/rightmost traces; confirmed identical resulting tree structure via canonical-key comparison.",
        "misconceptions_targeted": [
            "Leftmost/rightmost produce different structures.",
        ],
    },
    {
        "mission_id": "TOC-10.6",
        "title": "When One String Has Two Structures",
        "syllabus_requirement": "Teach ambiguity via E -> E+E|E*E|(E)|id targeting id+id*id, with a required same-tree/different-order negative control.",
        "arc_objective": "Establish ambiguity as a property of TREE STRUCTURE, never derivation order, with a real engine-run search and an explicit negative control case.",
        "stage_modes": [
            "intro_two_trees_same_string", "compare_structures", "define_ambiguous_grammar",
            "non_ambiguous_control_case", "find_ambiguity_yourself", "interpret_operator_grouping",
            "predict_then_verify_new_grammar", "scope_boundary", "evidence_vs_proof", "misconception_recap", "completion",
        ],
        "concepts": ["ambiguous_grammar", "unambiguous_grammar"],
        "formal_terms": ["ambiguous grammar", "unambiguous grammar"],
        "visual_components": ["ambiguity_lab.py (Ambiguity Lab, real find_ambiguity search)"],
        "sandbox_tools": ["toc_ambiguity_lab_sandbox"],
        "assessment": "Discovered 2 real distinct trees for id+id*id; correctly judged a same-tree/different-order case as NOT ambiguous.",
        "misconceptions_targeted": [
            "Different derivation orders mean ambiguity (direct negative control).",
            "One failed derivation attempt proves non-membership (evidence vs proof stage).",
        ],
    },
    {
        "mission_id": "TOC-10.7",
        "title": "Build the Grammar",
        "syllabus_requirement": "Genuine Grammar Construction Workbench using structured controls for 4 challenge families (0^n1^n, balanced parens, mirror-with-separator, ambiguous arithmetic).",
        "arc_objective": "Transfer every prior skill into constructing real grammars, assessed on behavior (positive/negative examples) never exact production wording.",
        "stage_modes": [
            "workbench_intro", "build_anbn", "test_anbn", "build_balanced_parens", "test_balanced_parens",
            "build_mirror_separator", "test_mirror_separator", "build_arithmetic", "test_arithmetic",
            "check_arithmetic_ambiguity", "repair_overgeneration", "reflect_on_construction", "completion",
        ],
        "concepts": ["grammar_construction"],
        "formal_terms": ["grammar construction"],
        "visual_components": ["grammar_construction_workbench.py (structured-control Grammar Construction Workbench)"],
        "sandbox_tools": ["toc_grammar_construction_sandbox"],
        "assessment": "Constructed and tested 4 real grammars via evaluate_examples; diagnosed a specific overgeneration production.",
        "misconceptions_targeted": [
            "More productions always more accurate.",
        ],
    },
    {
        "mission_id": "TOC-10.8",
        "title": "Grammar Debugging / Case File",
        "syllabus_requirement": "Intentionally flawed grammars; diagnose UNDERGENERATION/OVERGENERATION/CORRECT-FOR-TEST-SET; final traceable Case File entry.",
        "arc_objective": "Close the arc's investigation with a genuine evidence-vs-proof trap and one complete, traceable Case File entry spanning spec to conclusion.",
        "stage_modes": [
            "diagnose_undergeneration", "diagnose_overgeneration", "evidence_vs_proof_trap", "repair_the_grammar",
            "build_full_case_trace", "case_file_entry", "bridge_to_arc11", "completion",
        ],
        "concepts": ["grammar_debugging"],
        "formal_terms": ["undergeneration", "overgeneration"],
        "visual_components": ["grammar_debugging.py (flawed-grammar diagnosis + full Case File trace)"],
        "sandbox_tools": [],
        "assessment": "Diagnosed 3 distinct grammar flaws using real test evidence; recorded one complete traceable case in the Case File.",
        "misconceptions_targeted": [
            "Passing all test strings proves language equality.",
            "Recursive grammar must terminate (implicitly addressed via epsilon-loop/explosion safety throughout the arc's engine).",
        ],
    },
)
