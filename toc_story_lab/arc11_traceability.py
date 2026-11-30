"""Arc 11 traceability matrix ("Make the Rules Computable": Normal Forms,
Grammar Simplification, and CYK).

Course-scoped documentation (per CLAUDE.md §91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place. `ARC11_TRACEABILITY` is a tuple of per-mission
records; every `mission_id`, `concepts` entry, and `sandbox_tools` entry
named here is a real, resolvable ID in this course's own mission/concept/
sandbox registries.
"""

from __future__ import annotations

ARC11_TRACEABILITY = (
    {
        "mission_id": "TOC-11.1",
        "title": "Why Change the Rules?",
        "syllabus_requirement": "Motivate grammar transformation: a representation can change while its meaning is preserved, using the spec's own S->A,A->B,B->0C,C->1 example.",
        "arc_objective": "Establish the arc's central invariant - language preservation - via a real, synchronized before/after transformation comparison, before any normal form is named.",
        "stage_modes": [
            "intro_two_grammars", "compare_generation", "same_destination_different_route",
            "why_algorithm_prefers_structure", "transform_lab_apply", "inspect_evidence_after",
            "identify_invariant", "misconception_check", "completion",
        ],
        "concepts": ["grammar_transformation", "language_preservation"],
        "formal_terms": ["grammar transformation", "language preservation"],
        "visual_components": ["grammar_transformation_lab.py (Grammar Transformation Lab, synchronized before/after panels)"],
        "sandbox_tools": [],
        "assessment": "Compared a real transformed grammar's bounded-language evidence against the original and correctly judged the invariant preserved.",
        "misconceptions_targeted": [
            "Normalization changes the language.",
        ],
    },
    {
        "mission_id": "TOC-11.2",
        "title": "Clean Up the Grammar",
        "syllabus_requirement": "Nullable symbols, epsilon-elimination, unit productions, productive symbols, and reachable symbols, each discovered before formalized.",
        "arc_objective": "Build every diagnostic building block the cleaning pipeline needs, each verified against real fixed-point computations on genuine multi-step examples.",
        "stage_modes": [
            "nullable_discover", "nullable_formalize", "epsilon_elim_single", "epsilon_elim_multi",
            "unit_discover", "unit_removal", "productive_discover", "productive_verify",
            "reachable_discover", "distinguish_reachable_productive", "useless_symbol_definition",
            "cleanup_recap", "completion",
        ],
        "concepts": ["nullable_symbol", "epsilon_production", "unit_production", "productive_symbol", "reachable_symbol", "useless_symbol"],
        "formal_terms": ["nullable", "epsilon-elimination", "unit production", "productive symbol", "reachable symbol", "useless symbol"],
        "visual_components": ["grammar_cleanup_lab.py (Grammar Cleanup Lab, real fixed-point analyses)"],
        "sandbox_tools": [],
        "assessment": "Computed nullable/productive/reachable sets via real fixed-point iteration on multi-step chain and cycle examples; correctly distinguished reachable from productive.",
        "misconceptions_targeted": [
            "Reachable and productive mean the same thing.",
            "A recursive symbol is automatically productive.",
            "Unit production means any short production.",
        ],
    },
    {
        "mission_id": "TOC-11.3",
        "title": "Remove the Redundancy",
        "syllabus_requirement": "Combine nullable/epsilon/unit/productive/reachable analysis into one systematic cleaning pipeline, with the order verified rather than assumed.",
        "arc_objective": "Run the real cleaning pipeline end to end with learner decisions at each step, concretely demonstrating why epsilon-elimination must precede unit-elimination.",
        "stage_modes": [
            "conveyor_intro", "pipeline_nullable_decision", "pipeline_epsilon_result", "pipeline_unit_decision",
            "pipeline_unit_result", "pipeline_productivity_decision", "pipeline_reachability_decision",
            "pipeline_final_clean", "transformation_order_check", "completion",
        ],
        "concepts": ["grammar_simplification", "transformation_order"],
        "formal_terms": ["grammar simplification", "transformation order"],
        "visual_components": ["grammar_cleaning_conveyor.py (Grammar Cleaning Conveyor, real pipeline with learner decisions)"],
        "sandbox_tools": ["toc_grammar_cleaning_sandbox"],
        "assessment": "Made genuine cleaning decisions verified against the real engine; confirmed a concrete new unit production created by epsilon-elimination, motivating the required order.",
        "misconceptions_targeted": [
            "Normalization changes the language (reinforced with a concrete useless-symbol removal).",
        ],
    },
    {
        "mission_id": "TOC-11.4",
        "title": "Build the Normal Form",
        "syllabus_requirement": "Chomsky Normal Form via exactly 5 required cases, a real construction workbench, a real is_cnf() checker, and a required CNF-does-not-preserve-tree-shape demonstration.",
        "arc_objective": "Make CNF a genuine, constructible, checkable transformation - and directly refute the misconception that CNF preserves the original parse tree's shape.",
        "stage_modes": [
            "cnf_motivation", "cnf_definition", "cnf_case1_terminal_nonterminal", "cnf_case2_long_rhs",
            "cnf_case3_long_with_terminals", "cnf_case4_epsilon", "cnf_case5_unit_useless", "cnf_workbench_build",
            "cnf_workbench_verify", "cnf_checker_practice", "cnf_tree_comparison_intro",
            "cnf_tree_comparison_misconception", "cnf_full_pipeline_walkthrough", "completion",
        ],
        "concepts": ["chomsky_normal_form", "binarization", "terminal_isolation"],
        "formal_terms": ["Chomsky Normal Form", "binarization", "terminal isolation"],
        "visual_components": ["cnf_construction_studio.py (CNF Construction Studio, real conversion pipeline + is_cnf() checker)"],
        "sandbox_tools": ["toc_cnf_builder_sandbox"],
        "assessment": "Converted real productions through all 5 CNF cases; built and verified an original CNF grammar; compared real parse trees proving CNF changes tree shape.",
        "misconceptions_targeted": [
            "CNF means exactly two symbols on every RHS.",
            "Helper variables are terminals.",
            "CNF preserves the exact parse tree.",
        ],
    },
    {
        "mission_id": "TOC-11.5",
        "title": "Make Every Step Start With a Terminal",
        "syllabus_requirement": "Greibach Normal Form kept conceptual: a general classifier plus an honestly scope-limited converter that refuses left-recursive grammars.",
        "arc_objective": "Teach GNF's shape and its contrast with CNF without overclaiming conversion power, honoring the non-negotiable scope-honesty requirement.",
        "stage_modes": [
            "gnf_definition", "gnf_lens_classify_basic", "gnf_lens_classify_tricky", "cnf_vs_gnf_compare",
            "gnf_conversion_demo", "gnf_left_recursion_scope", "gnf_verify", "misconception_recap", "completion",
        ],
        "concepts": ["greibach_normal_form", "left_recursion"],
        "formal_terms": ["Greibach Normal Form", "left recursion"],
        "visual_components": ["gnf_lens.py (GNF Lens, real classifier + scope-honest converter)"],
        "sandbox_tools": ["toc_gnf_lens_sandbox"],
        "assessment": "Correctly classified GNF-shaped vs non-GNF productions including tricky cases; ran a real conversion; confirmed the converter honestly refuses a left-recursive grammar.",
        "misconceptions_targeted": [
            "GNF is basically the same as CNF.",
            "GNF means the RHS contains a terminal somewhere.",
        ],
    },
    {
        "mission_id": "TOC-11.6",
        "title": "The Grammar Computation Engine",
        "syllabus_requirement": "Motivate dynamic programming over arbitrary derivation search; define precisely what a CYK cell represents; explain why CYK needs CNF.",
        "arc_objective": "Deliver 'the single most important sentence in this arc' - a CYK cell is a SET OF NONTERMINALS, never the substring itself - before any table-filling begins.",
        "stage_modes": [
            "membership_question", "why_derivation_search_awkward", "dynamic_programming_idea",
            "cyk_cell_meaning_formalize", "cyk_cell_vs_substring_misconception", "why_cnf_required",
            "complexity_intro", "cyk_algorithm_steps_overview", "transition_to_table", "completion",
        ],
        "concepts": ["dynamic_programming", "cyk_cell"],
        "formal_terms": ["dynamic programming", "CYK cell"],
        "visual_components": ["grammar_computation_engine.py (Grammar Computation Engine, conceptual bridge to CYK)"],
        "sandbox_tools": [],
        "assessment": "Stated precisely what a CYK cell represents; explained why CYK requires CNF; correctly ordered the CYK procedure's real steps.",
        "misconceptions_targeted": [
            "CYK just tries all derivations.",
            "A CYK cell stores the substring.",
            "Any grammar can be fed directly into CYK.",
        ],
    },
    {
        "mission_id": "TOC-11.7",
        "title": "Fill the Table, Find the Structure",
        "syllabus_requirement": "The CYK Table Lab: a genuine table (never a decorative triangle), structured cell/split/witness inspection, algorithmic acceptance, and real parse-tree reconstruction.",
        "arc_objective": "This arc's signature mission - fill a real CYK table cell by cell using toc_cyk_model.run_cyk, reconstruct a real parse tree, and connect it back to Arc 10's own ParseTree object.",
        "stage_modes": [
            "what_is_a_cell", "length1_initialization", "why_larger_spans", "choose_split", "inspect_child_cells",
            "combine_nonterminals", "select_production", "verify_witness", "fill_complete_span",
            "discover_dp_reuse", "track_provenance", "determine_acceptance", "reconstruct_tree",
            "compare_to_arc10_tree", "completion",
        ],
        "concepts": ["cyk_algorithm", "witness", "backpointer"],
        "formal_terms": ["CYK algorithm", "witness", "backpointer"],
        "visual_components": ["cyk_table_lab.py (CYK Table Lab, real dynamic-programming table over toc_cyk_model)"],
        "sandbox_tools": ["toc_cyk_table_sandbox"],
        "assessment": "Filled a real CYK table cell by cell with correct splits and witnesses; determined acceptance algorithmically; reconstructed a tree matching Arc 10's ParseTree shape with correct yield.",
        "misconceptions_targeted": [
            "CYK splits don't matter.",
            "Absence from bounded derivation search proves rejection.",
        ],
    },
    {
        "mission_id": "TOC-11.8",
        "title": "The Computable Grammar Case File",
        "syllabus_requirement": "Final integrated investigation: inspect -> identify problems -> simplify -> normalize -> verify -> run CYK -> interpret -> reconstruct, recorded in the persistent Case File.",
        "arc_objective": "Close the arc with one complete, traceable investigation on a genuinely awkward grammar, spanning every transformation built in this arc to a final, verified conclusion.",
        "stage_modes": [
            "inspect_awkward_grammar", "identify_transformation_problems", "simplify_it", "normalize_it",
            "verify_normal_form", "run_cyk_and_interpret", "reconstruct_and_conclude", "completion",
        ],
        "concepts": ["computable_grammar"],
        "formal_terms": ["language preservation (applied)", "CYK (applied)"],
        "visual_components": ["computable_grammar_case_file.py (Computable Grammar Case File, full simplify->CNF->CYK->reconstruct pipeline)"],
        "sandbox_tools": [],
        "assessment": "Diagnosed real transformation problems; ran the full pipeline end to end; recorded one complete, traceable Case File conclusion with a reconstructed tree whose yield matches the target string.",
        "misconceptions_targeted": [
            "Passing all tests proves language equivalence.",
        ],
    },
)
