"""Arc 8 traceability matrix ("Prove It Can't Be Done": Pumping Lemma,
closure properties, decision procedures).

Course-scoped documentation (per CLAUDE.md §91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only job
is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place. `ARC8_TRACEABILITY` is a tuple of per-mission
records; every `mission_id`, `concepts` entry, and `sandbox_tools` entry
named here is a real, resolvable ID in this course's own mission/concept/
sandbox registries.
"""

from __future__ import annotations

ARC8_TRACEABILITY = (
    {
        "mission_id": "TOC-8.1",
        "title": "Finite Memory, Infinite Length",
        "syllabus_requirement": "Discover the Pumping Lemma's decomposition via forced state repetition on a real machine, before stating the theorem formally.",
        "arc_objective": "Connect Arc 7's pigeonhole argument to a concrete x/y/z decomposition, and show that pumping a real regular language's decomposition always stays accepted.",
        "stage_modes": [
            "repetition_motivation", "locate_repeat", "extract_xyz", "pump_it", "why_always_true",
            "constraint_check", "formal_statement_match", "case_file_record", "completion",
        ],
        "concepts": ["pumping_length", "decomposition", "pumping_cycle", "pumping_lemma"],
        "formal_terms": ["pumping length p", "decomposition x,y,z", "|xy| <= p", "|y| > 0"],
        "visual_components": ["pumping_machine.py (real DFA execution + decomposition extraction + pump control)"],
        "sandbox_tools": ["toc_pump_control_sandbox"],
        "assessment": "Locate a real repeated configuration, extract a genuine decomposition, pump it, and match the formal quantifier statement.",
        "misconceptions_targeted": [
            "A long string requires unbounded memory (corrected: forced repetition is exactly why finite memory suffices for regular languages).",
        ],
    },
    {
        "mission_id": "TOC-8.2",
        "title": "Who Chooses What?",
        "syllabus_requirement": "Track the Pumping Lemma's quantifier structure explicitly, then reverse control of w/i for the disproof use case.",
        "arc_objective": "Establish who controls p, w, the decomposition, and i in both the theorem's own statement and its adversarial disproof use, and build a complete first non-regularity claim for 0^n1^n.",
        "stage_modes": [
            "order_the_theorem", "who_controls_theorem", "role_reversal_intro", "order_the_game",
            "who_controls_game", "choose_p_misconception", "choose_w_practice", "handle_all_decompositions",
            "why_not_pick_one", "choose_i_for_each", "contradiction_statement", "first_claim_record",
            "reflect_transfer", "completion",
        ],
        "concepts": ["quantifier_order", "universal_decomposition", "existential_witness", "pumping_lemma"],
        "formal_terms": ["∃p", "∀w", "∃x,y,z", "∀i"],
        "visual_components": ["quantifier_tracker.py (ordered quantifier blocks + adversarial control game)"],
        "sandbox_tools": ["toc_quantifier_order_sandbox"],
        "assessment": "Correct ordering of both quantifier structures, correct control attribution, and handling every valid decomposition of a concrete witness.",
        "misconceptions_targeted": [
            "We can choose p to be convenient.",
            "One broken decomposition is enough to complete a non-regularity proof.",
        ],
    },
    {
        "mission_id": "TOC-8.3",
        "title": "Build the Proof Yourself",
        "syllabus_requirement": "Assemble a complete, structured, checkable Pumping Lemma proof - guided first, then independently on a fresh language.",
        "arc_objective": "Move from a claim (8.2) to a fully assembled, block-by-block proof, then transfer the same strategy to 0^n1^n2^n without guidance.",
        "stage_modes": [
            "intro_proof_blocks", "order_abstract_roles", "guided_fill_assumption_witness",
            "guided_fill_constraint_universal", "guided_fill_pumping_nonmembership",
            "guided_fill_contradiction_conclusion", "guided_full_assembly", "independent_choose_witness",
            "independent_full_proof", "case_file_defense", "completion",
        ],
        "concepts": ["proof_block", "non_membership", "witness_selection", "transfer_regularity"],
        "formal_terms": ["ASSUMPTION", "WITNESS", "CONSTRAINT", "UNIVERSAL DECOMPOSITION", "PUMPING CHOICE", "NON-MEMBERSHIP", "CONTRADICTION", "CONCLUSION"],
        "visual_components": ["proof_builder.py (8 semantic proof-block roles, guided then independent assembly)"],
        "sandbox_tools": ["toc_proof_assembly_sandbox"],
        "assessment": "Independently assembled proof for 0^n1^n2^n is verified computationally (every valid decomposition genuinely breaks), never just template-matched.",
        "misconceptions_targeted": [
            "A proof strategy that worked once is a coincidence, not a transferable method.",
        ],
    },
    {
        "mission_id": "TOC-8.4",
        "title": "Necessary, Not Sufficient",
        "syllabus_requirement": "Explicitly teach the Pumping Lemma's limitation: necessary but not sufficient for regularity.",
        "arc_objective": "Show a genuinely non-regular language surviving a poorly chosen witness, then correctly diagnose an insufficient-information situation.",
        "stage_modes": [
            "regular_language_challenge", "misconception_passing_proves_regular", "misleading_witness",
            "fix_the_witness", "verify_better_witness_breaks", "necessary_not_sufficient_synthesis",
            "insufficient_information_case", "case_file_diagnosis", "completion",
        ],
        "concepts": ["necessary_condition", "sufficient_condition", "insufficient_information_verdict", "witness_selection"],
        "formal_terms": ["necessary condition", "sufficient condition"],
        "visual_components": ["pumping_limitations.py ({0^i1^j:i>j} misleading-vs-working-witness contrast)"],
        "sandbox_tools": ["toc_misleading_witness_sandbox"],
        "assessment": "Correctly reject 'surviving pumping proves regularity,' fix a misleading witness, and identify an insufficient-information case.",
        "misconceptions_targeted": [
            "The Pumping Lemma proves regularity.",
            "A witness surviving a pumping attempt proves regularity.",
        ],
    },
    {
        "mission_id": "TOC-8.5",
        "title": "Build the Machine That Combines Them",
        "syllabus_requirement": "Implement closure properties (union, intersection, difference, complement, concatenation, star, reversal) as real automaton constructions.",
        "arc_objective": "Build every closure operation as an executable machine via two independent construction families (product construction; epsilon-composition + subset construction), cross-validated against each other.",
        "stage_modes": [
            "intro_closure_properties", "complement_completeness_check", "complement_construction",
            "product_dfa_visualizer", "intersection_verify", "union_two_ways", "difference_construction",
            "concatenation_construction", "star_construction", "reversal_construction",
            "closure_argument_writing", "case_file_record", "completion",
        ],
        "concepts": ["closure_property", "product_construction", "dfa_complement", "concatenation_closure", "star_closure", "reversal_closure"],
        "formal_terms": ["product construction", "complement", "concatenation", "Kleene star", "reversal"],
        "visual_components": ["closure_factory.py (product/epsilon-composition constructions + Product DFA Visualizer)"],
        "sandbox_tools": ["toc_product_visualizer_sandbox"],
        "assessment": "Every construction verified against real test strings; union built and cross-checked two independent ways.",
        "misconceptions_targeted": [
            "A DFA can be complemented directly without checking completeness first.",
            "Concatenation membership follows from a global property of the whole string rather than a real split point.",
        ],
    },
    {
        "mission_id": "TOC-8.6",
        "title": "Answer It, Don't Guess It",
        "syllabus_requirement": "Implement decision procedures (membership, emptiness, universality, finiteness, equivalence, inclusion) as terminating finite algorithms.",
        "arc_objective": "Ground every decision problem in a real graph algorithm, with Guardrail 6 (reachable-but-unproductive cycles) as a first-class dedicated stage.",
        "stage_modes": [
            "intro_decision_problems", "membership_run", "emptiness_lab", "universality_lab",
            "finiteness_guardrail_lab", "finiteness_real_infinite", "equivalence_lab", "inclusion_lab",
            "decision_pipeline_builder", "completion",
        ],
        "concepts": ["decision_emptiness", "decision_universality", "decision_finiteness", "decision_equivalence", "decision_inclusion", "independent_witness"],
        "formal_terms": ["emptiness", "universality", "finiteness", "equivalence", "inclusion"],
        "visual_components": ["decision_lab.py (real reachability/cycle-detection algorithms + Decision Pipeline Builder)"],
        "sandbox_tools": ["toc_decision_pipeline_sandbox"],
        "assessment": "Guardrail 6 dedicated stage (reachable-but-unproductive cycle correctly classified as finite); every witness independently re-verified.",
        "misconceptions_targeted": [
            "Any reachable cycle in a machine's graph means the language is infinite.",
            "A witness from a constructed (product/difference) machine can be trusted without independent verification.",
        ],
    },
    {
        "mission_id": "TOC-8.7",
        "title": "The Regularity Case Files",
        "syllabus_requirement": "Capstone investigation requiring tool selection across construction, the Pumping Lemma, closure, decision procedures, and honest 'insufficient information' verdicts.",
        "arc_objective": "Transfer every Arc 8 tool across five fresh, graduated-difficulty cases, none solvable by recognizing a familiar textbook example.",
        "stage_modes": [
            "case_a_classify", "case_b_classify", "case_c_classify", "case_d_classify", "case_e_classify",
            "tool_selection_synthesis", "structured_defense", "completion",
        ],
        "concepts": ["tool_selection", "proof_strategy", "transfer_regularity"],
        "formal_terms": ["tool selection"],
        "visual_components": ["regularity_case_files.py (5 fresh cases A-E, each verified against a real machine or proof)"],
        "sandbox_tools": [],
        "assessment": "Correct tool selected and verified for each of 5 cases; consolidated cross-case matching; structured final defense.",
        "misconceptions_targeted": [
            "The surface form of a language (not its actual structure) determines which tool applies.",
            "Every case must resolve to 'regular' or 'not regular' - insufficient information is never an acceptable answer.",
        ],
    },
)
