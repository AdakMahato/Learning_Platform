"""Arc 16 traceability matrix ("The Case You Haven't Seen": Final
Investigation).

Course-scoped documentation (per CLAUDE.md's traceability requirement),
not generic platform code - read by nothing at runtime, imported by
nothing else. Its only job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place. `ARC16_TRACEABILITY` is a tuple of per-mission
records; every `mission_id`, `concepts` entry, and `sandbox_tools` entry
named here is a real, resolvable ID - validated programmatically against
the real mission YAML files, the real (Arc 1-15) concept registry, and
the real Sandbox catalog. Arc 16 introduces NO new theory and NO new
concepts (per its own design contract): every `concepts` entry below is
an EXISTING concept ID already registered by an earlier arc.
"""

from __future__ import annotations

ARC16_TRACEABILITY = (
    {
        "mission_id": "TOC-16.1",
        "title": "Open the Case",
        "syllabus_requirement": "Final investigation, not new content: transfer full regular-language investigation "
                                 "method to a genuinely unfamiliar problem.",
        "arc_objective": "Identify the input universe and alphabet of an unfamiliar regular language from its formal "
                          "statement alone, generate real evidence, and distinguish evidence from proof before "
                          "committing to a hypothesis.",
        "stage_modes": [
            "identify_input_universe", "identify_alphabet_valid_strings", "generate_positive_examples",
            "generate_negative_examples", "identify_membership_dependency", "estimate_required_memory",
            "choose_candidate_model", "distinguish_evidence_from_proof", "write_first_hypothesis",
            "formulate_investigation_plan",
        ],
        "concepts": ["dfa_formal_definition", "recognized_language"],
        "formal_terms": ["alphabet", "membership", "hypothesis"],
        "visual_components": ["arc16_open_the_case.py (real toc_arc16_case_pool.CASE_REGULAR membership_predicate)"],
        "sandbox_tools": [],
        "assessment": "Generated real positive/negative examples, estimated required memory, and explicitly rejected "
                      "'enough passing tests = proof' before writing a first hypothesis.",
        "misconceptions_targeted": ["Testing enough strings proves correctness."],
    },
    {
        "mission_id": "TOC-16.2",
        "title": "Find the Smallest Machine",
        "syllabus_requirement": "Transfer DFA product construction and minimization reasoning to an unfamiliar "
                                 "two-constraint regular language.",
        "arc_objective": "Decompose a language into two independent memory components, combine them via a real "
                          "product construction, attack the result, and diagnose a planted transition defect in an "
                          "independently supplied machine.",
        "stage_modes": [
            "formal_specification_parsing", "boundary_specimens", "distinguish_independent_constraints",
            "construct_modulo_component", "construct_suffix_component", "combine_product_state",
            "execute_learner_machine", "attack_adversarial_inputs", "diagnose_planted_defect",
            "compare_minimize_states", "formal_constructive_conclusion",
        ],
        "concepts": ["dfa_formal_definition", "minimized_dfa"],
        "formal_terms": ["product construction", "distinguishability"],
        "visual_components": ["arc16_smallest_machine.py (real toc_arc16_case_pool.build_regular_reference_dfa + "
                               "toc_dfa_model.accepts)"],
        "sandbox_tools": [],
        "assessment": "Constructed a real 9-state product DFA, survived adversarial testing, and found a real input "
                      "exposing a planted defect in a different machine.",
        "misconceptions_targeted": ["Different-looking minimal DFAs cannot both be correct."],
    },
    {
        "mission_id": "TOC-16.3",
        "title": "Can One Stack Coordinate This?",
        "syllabus_requirement": "Transfer CFG construction and the regular Pumping Lemma to an unfamiliar disjunctive "
                                 "context-free language.",
        "arc_objective": "Discover a disjunctive membership condition, construct and combine two real CFG branches, "
                          "verify membership via bounded derivation search, and prove non-regularity with a witness "
                          "chosen so no legal decomposition survives.",
        "stage_modes": [
            "inspect_block_structure", "generate_discriminating_examples", "discover_disjunctive_structure",
            "isolate_branch_a", "construct_grammar_branch_a", "isolate_branch_b", "construct_grammar_branch_b",
            "combine_branches", "derive_and_inspect", "inspect_npda_interpretation",
            "attack_regularity_hypothesis", "formal_classification",
        ],
        "concepts": ["cfg_yield", "pumping_lemma", "pda_stack"],
        "formal_terms": ["context-free grammar", "union construction", "pumping length"],
        "visual_components": ["arc16_stack_coordination.py (real toc_arc16_case_pool.CASE_CFL + pool.generates "
                               "bounded-derivation oracle)"],
        "sandbox_tools": [],
        "assessment": "Constructed a real union grammar verified against an independent oracle, and proved "
                      "non-regularity with every legal decomposition broken.",
        "misconceptions_targeted": ["One failed pumping decomposition proves non-regularity."],
    },
    {
        "mission_id": "TOC-16.4",
        "title": "Break the Stack",
        "syllabus_requirement": "Transfer the CFL Pumping Lemma's universal-decomposition discipline to an "
                                 "unfamiliar non-context-free language (w#w).",
        "arc_objective": "Diagnose exactly why a single LIFO stack cannot coordinate a same-order copy check, reject "
                          "'construction failure proves impossibility,' and attack every legal decomposition of a "
                          "chosen witness.",
        "stage_modes": [
            "inspect_specimens", "test_finite_state_hypothesis", "identify_long_distance_dependency",
            "attempt_stack_interpretation", "inspect_stack_failure", "decide_construction_failure_proves_impossibility",
            "select_proof_method", "choose_pumping_length", "construct_witness", "inspect_every_decomposition",
            "universal_decomposition_attack", "complete_contradiction",
        ],
        "concepts": ["cfl_pumping_lemma", "cfl_decomposition", "pumping_contradiction"],
        "formal_terms": ["CFL Pumping Lemma", "universal decomposition"],
        "visual_components": ["arc16_break_the_stack.py (real toc_arc16_case_pool.CASE_NON_CFL, every legal |y| "
                               "pumping attacked programmatically)"],
        "sandbox_tools": [],
        "assessment": "Proved w#w is not context-free by attacking every legal decomposition of a correctly-chosen "
                      "witness, not just one.",
        "misconceptions_targeted": ["\"I could not build a DFA/PDA\" proves non-regularity."],
    },
    {
        "mission_id": "TOC-16.5",
        "title": "A Tape Can Still Decide It",
        "syllabus_requirement": "Establish that expressiveness (CFL) and decidability are independent axes, using "
                                 "the SAME language just proved non-context-free.",
        "arc_objective": "Design, trace, and verify a real mark-and-compare Turing Machine decider for w#w that "
                          "halts on every input, reconciling 'not context-free' with 'decidable.'",
        "stage_modes": [
            "reopen_prior_result", "what_cfl_failure_does_not_imply", "design_tm_strategy",
            "mark_compare_symbols", "handle_unequal_halves", "handle_missing_multiple_delimiters",
            "execute_real_tm", "test_positive_negative_cases", "show_halts_on_every_input",
            "reconcile_boundary", "update_case_file_boundary",
        ],
        "concepts": ["turing_machine", "tm_transition_function", "decidability"],
        "formal_terms": ["Turing Machine", "decider"],
        "visual_components": ["arc16_tape_decides.py (real toc_arc16_ww_machine.build_ww_decider, verified "
                               "1093/1093 exhaustively)"],
        "sandbox_tools": [],
        "assessment": "Executed a real TM decider on positive, negative, and malformed inputs; confirmed it halts on "
                      "every tested input.",
        "misconceptions_targeted": ["More expressive means more practical.",
                                     "A Turing machine is literally a modern processor."],
    },
    {
        "mission_id": "TOC-16.6",
        "title": "When No Decider Can Exist",
        "syllabus_requirement": "Transfer mapping-reduction construction to an unfamiliar wrapped acceptance "
                                 "problem, choosing between reduction and Rice's Theorem without being told.",
        "arc_objective": "Build a real recognizer for K, observe genuine nontermination on a non-member, and "
                          "construct and verify a real mapping reduction from HALT, diagnosing a broken reduction "
                          "and justifying reduction over Rice's Theorem.",
        "stage_modes": [
            "parse_machine_input_encoding", "identify_operational_question", "build_inspect_recognizer_behavior",
            "observe_nontermination_on_nonmembers", "distinguish_recognizer_from_decider", "choose_proof_strategy",
            "construct_source_problem", "construct_mapping_function", "prove_function_computable",
            "verify_membership_equivalence", "inspect_broken_reduction", "distinguish_reduction_from_rice",
            "formal_classification_and_defense",
        ],
        "concepts": ["turing_recognizable_language", "a_tm", "halting_problem", "mapping_reduction", "rices_theorem"],
        "formal_terms": ["mapping reduction", "A ≤m B", "Rice's Theorem"],
        "visual_components": ["arc16_no_decider.py (real toc_reduction_model.build_halt_to_atm_machine/"
                               "halt_to_atm_membership + toc_decidability_model.recognize_a_tm, on wrapped "
                               "toc_arc16_case_pool.CASE_RECOGNIZABLE_UNDECIDABLE instances)"],
        "sandbox_tools": [],
        "assessment": "Built a real recognizer, verified HALT<=mK equivalence on a real machine, and diagnosed a "
                      "deliberately broken reduction.",
        "misconceptions_targeted": ["Undecidable means individual instances cannot be answered.",
                                     "Rice's theorem applies to any property of a machine."],
    },
    {
        "mission_id": "TOC-16.7",
        "title": "The Examination Board",
        "syllabus_requirement": "Final independent assessment (MODE B): four sealed, unlabeled cases spanning the "
                                 "full boundary, no hints, no revealed direction.",
        "arc_objective": "Select a sealed case, independently form a hypothesis, identify the dependency structure, "
                          "select the weakest sufficient model and a matching proof strategy, and submit a defended "
                          "formal classification.",
        "stage_modes": [
            "inspect_case", "form_hypothesis", "generate_useful_tests", "identify_dependency_structure",
            "select_weakest_model", "build_model", "execute_and_inspect", "attack_the_result",
            "choose_assemble_proof_strategy", "submit_formal_classification",
        ],
        "concepts": ["recognized_language", "cfl_pumping_lemma", "decidability", "rices_theorem"],
        "formal_terms": ["classification", "proof strategy"],
        "visual_components": ["arc16_examination_board.py (real toc_arc16_case_pool.FINAL_CASE_POOL, 4 sealed cases)"],
        "sandbox_tools": [],
        "assessment": "Correctly classified and defended a sealed case using a model within its real "
                      "admissible_model_types and the exact matching proof_strategy.",
        "misconceptions_targeted": ["Undecidable means slow.", "Every CFL has a deterministic PDA."],
    },
    {
        "mission_id": "TOC-16.8",
        "title": "The Case You Haven't Seen",
        "syllabus_requirement": "Final independent assessment (MODE B): one fully unfamiliar case, seeded once, "
                                 "full reasoning chain required, mandatory cross-stage state propagation.",
        "arc_objective": "Independently formalize, hypothesize, experiment, model, construct, attack, diagnose, "
                          "prove, and defend a single final case, with every later stage genuinely reading state "
                          "written by an earlier one via `arc16_168_shared`.",
        "stage_modes": [
            "receive_case", "formalize_the_question", "form_hypothesis", "run_experiments", "select_model",
            "construct_the_artifact", "execute_and_attack", "diagnose_and_repair", "select_proof_strategy",
            "assemble_proof_and_classification", "final_defense",
        ],
        "concepts": ["recognized_language", "cfl_pumping_lemma", "decidability", "mapping_reduction", "rices_theorem"],
        "formal_terms": ["final defense", "load-bearing step"],
        "visual_components": ["arc16_final_case_defense.py (deterministic session-seeded selection from "
                               "toc_arc16_case_pool.FINAL_CASE_POOL, full cross-stage shared-state chain)"],
        "sandbox_tools": [],
        "assessment": "Submitted a complete final defense (claim/evidence/model/construction/attack/proof "
                      "method/limitations) matching the real expected_classification, recorded in the Case File "
                      "regardless of correctness.",
        "misconceptions_targeted": ["The Chomsky hierarchy is merely vocabulary to memorize."],
    },
)
