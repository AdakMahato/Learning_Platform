"""Arc 12 traceability matrix ("Same Language, Different Machine": CFG <->
PDA, NPDA, and the Power of Nondeterminism).

Course-scoped documentation (per CLAUDE.md S91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place. `ARC12_TRACEABILITY` is a tuple of per-mission
records; every `mission_id`, `concepts` entry, and `sandbox_tools` entry
named here is a real, resolvable ID in this course's own mission/concept/
sandbox registries.
"""

from __future__ import annotations

ARC12_TRACEABILITY = (
    {
        "mission_id": "TOC-12.1",
        "title": "Two Ways to Describe Structure",
        "syllabus_requirement": "Introduce the CFG/NPDA correspondence via a shared language, comparing structure before naming the equivalence theorem.",
        "arc_objective": "Establish the shared investigation: a grammar and a stack machine for the SAME language, compared structurally, ending only in an open question.",
        "stage_modes": [
            "intro_dual_representation", "generate_from_grammar", "run_the_pda", "compare_obligations",
            "structural_parallel", "test_multiple_strings", "mismatch_or_agreement_check", "could_this_be_systematic",
        ],
        "concepts": ["context_free_grammar", "nondeterministic_pda"],
        "formal_terms": ["context-free grammar", "nondeterministic pushdown automaton"],
        "visual_components": ["dual_representation_explorer.py (Dual Representation Explorer, real grammar + real PDA side by side)"],
        "sandbox_tools": ["toc_dual_representation_sandbox"],
        "assessment": "Compared real grammar sentential forms against real PDA stack contents; tested multiple strings for empirical agreement.",
        "misconceptions_targeted": [
            "A grammar reads the input (reinforced from Arc 10).",
        ],
    },
    {
        "mission_id": "TOC-12.2",
        "title": "From Rules to a Stack Machine",
        "syllabus_requirement": "Walk the CFG->NPDA construction discretely: unfinished work, stack obligations, RHS order, terminal matching, epsilon, multiple productions.",
        "arc_objective": "Make every piece of the construction concrete and real before it is formalized - RHS order and epsilon handling verified, never assumed.",
        "stage_modes": [
            "unfinished_grammar_work", "stack_as_unfinished_work", "push_nonterminal", "choose_and_replace_obligation",
            "handle_rhs", "terminal_appears", "match_terminal_input", "pop_symbol", "continue_derivation",
            "epsilon_production", "multiple_productions", "complete_trace", "repeat_another_grammar", "formalize_construction",
        ],
        "concepts": ["grammar_to_pda_construction", "stack_obligation"],
        "formal_terms": ["grammar-to-machine construction", "stack obligation"],
        "visual_components": ["derivation_stack_synchronizer.py (Derivation-to-Stack Synchronizer, real toc_cfg_to_pda construction)"],
        "sandbox_tools": [],
        "assessment": "Correctly ordered a right-hand side on the stack; correctly handled epsilon productions and multiple alternatives; traced a complete real run.",
        "misconceptions_targeted": [
            "A grammar production becomes exactly one PDA transition.",
            "Epsilon transitions mean consuming the ε character.",
        ],
    },
    {
        "mission_id": "TOC-12.3",
        "title": "Make the Machine Follow the Grammar",
        "syllabus_requirement": "Build the CFG-to-NPDA construction with structured controls, source-mapping metadata, and a deliberate construction bug to debug.",
        "arc_objective": "Turn the construction into something the learner builds and runs themselves, with real provenance answering 'why does this transition exist?'.",
        "stage_modes": [
            "construction_intro", "structured_transition_fields", "build_start_transition", "build_production_transition_single",
            "build_production_transition_multi", "build_terminal_transition", "source_mapping_intro", "run_constructed_machine",
            "debug_incorrect_construction", "rhs_order_check", "epsilon_production_construction", "full_construction_walkthrough",
        ],
        "concepts": ["grammar_to_pda_construction"],
        "formal_terms": ["grammar-to-machine construction"],
        "visual_components": ["cfg_to_npda_studio.py (CFG-to-NPDA Construction Studio, structured transition builder)"],
        "sandbox_tools": ["toc_cfg_to_npda_sandbox"],
        "assessment": "Built real transitions via structured controls, verified against the actual construction; diagnosed a real reversed-RHS bug.",
        "misconceptions_targeted": [
            "CFG->NPDA means the PDA executes grammar rules directly.",
        ],
    },
    {
        "mission_id": "TOC-12.4",
        "title": "From Stack Runs Back to Rules",
        "syllabus_requirement": "Introduce the PDA->CFG direction via normalization and the A[p,q] summary-variable construction, on a small real machine.",
        "arc_objective": "Make the reverse construction concrete via Arc 9's OWN zero_n_one_n_empty_stack machine - continuity, not a new abstract example.",
        "stage_modes": [
            "inspect_normalized_pda", "identify_stack_obligations", "inspect_computation_segment", "complete_obligation_removal",
            "introduce_summary_variable", "interpret_summary_variable", "construct_simple_production",
            "handle_nested_and_split_computation", "handle_alternatives", "build_small_grammar", "generate_with_grammar",
            "run_source_pda", "compare_pda_and_grammar", "formalize_relationship",
        ],
        "concepts": ["pda_to_grammar_construction", "computation_summary"],
        "formal_terms": ["machine-to-grammar construction", "computation summary"],
        "visual_components": ["pda_to_cfg_explorer.py (PDA-to-CFG Explorer, real toc_pda_transform construction)"],
        "sandbox_tools": ["toc_pda_to_cfg_sandbox"],
        "assessment": "Precisely interpreted A[p,q]; constructed real productions from push/pop pairs; compared a reconstructed grammar against its source PDA.",
        "misconceptions_targeted": [
            "PDA->CFG means every PDA transition becomes one grammar rule.",
            "A grammar variable is just a PDA state.",
        ],
    },
    {
        "mission_id": "TOC-12.5",
        "title": "The Equivalence Investigation",
        "syllabus_requirement": "Reveal the CFG/NPDA equivalence theorem via both real constructions, with structured (non-free-text) proof assembly for each direction.",
        "arc_objective": "State the theorem correctly qualified - equivalent expressive power, never 'the same object' - and distinguish evidence from proof.",
        "stage_modes": [
            "show_both_directions", "cfg_to_npda_recap", "npda_to_cfg_recap", "test_strings_both_directions",
            "evidence_vs_proof", "formalize_equivalence_theorem", "qualify_the_claim",
            "structured_proof_cfg_to_npda", "structured_proof_npda_to_cfg",
        ],
        "concepts": ["cfg_npda_equivalence", "expressive_power"],
        "formal_terms": ["CFG-NPDA equivalence", "expressive power"],
        "visual_components": ["equivalence_board.py (Equivalence Investigation Board, both real constructions side by side)"],
        "sandbox_tools": ["toc_equivalence_board_sandbox"],
        "assessment": "Ran real comparisons through both constructions; assembled the logical structure of each direction's proof via structured controls.",
        "misconceptions_targeted": [
            "CFG and PDA are literally the same object.",
            "If many sample strings work, CFG and PDA equivalence is proven.",
            "Equivalent models must have identical structures.",
        ],
    },
    {
        "mission_id": "TOC-12.6",
        "title": "When the Machine Needs to Guess",
        "syllabus_requirement": "Make nondeterminism operationally meaningful via w-wR, comparing a systematically-constructed NPDA against Arc 9's hand-built one.",
        "arc_objective": "Ground existential acceptance and the ambiguity/nondeterminism distinction in two independently-built machines that agree.",
        "stage_modes": [
            "midpoint_problem", "construct_npda_from_mirror_grammar", "observe_genuine_branching", "existential_acceptance",
            "compare_to_arc9_handbuilt", "ambiguity_vs_nondeterminism", "successful_vs_failed_branches",
            "computation_tree_inspection", "why_this_matters",
        ],
        "concepts": ["existential_acceptance", "npda_nondeterminism"],
        "formal_terms": ["existential acceptance", "nondeterministic pushdown automaton"],
        "visual_components": ["npda_choice_lab.py (real construction + Arc 9 cross-check + computation tree)"],
        "sandbox_tools": [],
        "assessment": "Constructed a genuinely nondeterministic NPDA; confirmed agreement with an independently hand-built machine; distinguished ambiguity from nondeterminism.",
        "misconceptions_targeted": [
            "NPDA needs every branch to accept.",
            "One accepting branch means the grammar is ambiguous.",
            "Multiple PDA branches automatically imply multiple parse trees.",
        ],
    },
    {
        "mission_id": "TOC-12.7",
        "title": "Deterministic or Nondeterministic?",
        "syllabus_requirement": "Compare DPDA and NPDA via real choice-point inspection and the real structural determinism check, building to the strict CFL result.",
        "arc_objective": "Distinguish local choice-point observation from global formal determinism, then state the strict DPDA-versus-CFL theorem.",
        "stage_modes": [
            "choice_point_intro", "inspect_configuration_choices", "classify_deterministic", "inspect_configuration_choices_npda",
            "classify_nondeterministic", "positive_case_0n1n", "guessing_case_mirror", "nfa_vs_npda_contrast",
            "strict_expressive_power_result", "dpda_conflict_diagnosis", "misconception_recap",
        ],
        "concepts": ["deterministic_pushdown_automaton", "expressive_power"],
        "formal_terms": ["deterministic pushdown automaton", "nondeterministic pushdown automaton"],
        "visual_components": ["dpda_vs_npda_lab.py (real toc_pda_choice_points inspection + toc_pda_model.find_nondeterminism)"],
        "sandbox_tools": ["toc_choice_point_sandbox"],
        "assessment": "Correctly classified real machines via the actual structural check; diagnosed a real epsilon-vs-input-symbol conflict.",
        "misconceptions_targeted": [
            "Nondeterminism always merely improves speed.",
            "DFA/NFA and DPDA/NPDA have the same expressive-power relationship.",
            "DPDA can recognize every CFL.",
        ],
    },
    {
        "mission_id": "TOC-12.8",
        "title": "Same Language, Different Machine",
        "syllabus_requirement": "Final integrated investigation on a genuinely unfamiliar language - construct, test, build the equivalent machine, check determinism, defend the conclusion.",
        "arc_objective": "Transfer every skill built in this arc to an unfamiliar case (L = a^n b c^n, never 0^n1^n again), closing with one complete, defended Case File entry.",
        "stage_modes": [
            "inspect_unfamiliar_specimens", "construct_cfg", "test_cfg", "construct_npda", "run_npda",
            "determinism_check", "defend_conclusion",
        ],
        "concepts": ["cfg_npda_equivalence", "grammar_to_pda_construction"],
        "formal_terms": ["CFG-NPDA equivalence (applied)", "grammar-to-machine construction (applied)"],
        "visual_components": ["same_language_different_machine.py (full construct->run->classify->defend pipeline on a new case)"],
        "sandbox_tools": [],
        "assessment": "Formed and tested a real hypothesis; constructed and ran a real CFG and NPDA for an unfamiliar language; classified determinism; defended a complete conclusion.",
        "misconceptions_targeted": [
            "Final-state and empty-stack acceptance can be mixed without consequence (addressed via the honest normalization pipeline throughout the arc).",
        ],
    },
)
