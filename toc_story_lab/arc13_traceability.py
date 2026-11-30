"""Arc 13 traceability matrix ("When a Stack Isn't Enough": CFL Pumping
Lemma, closure properties, and the CFL boundary).

Course-scoped documentation (per CLAUDE.md S91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place. `ARC13_TRACEABILITY` is a tuple of per-mission
records; every `mission_id`, `concepts` entry, and `sandbox_tools` entry
named here is a real, resolvable ID in this course's own mission/concept/
sandbox registries.
"""

from __future__ import annotations

ARC13_TRACEABILITY = (
    {
        "mission_id": "TOC-13.1",
        "title": "What Can One Stack Actually Hold?",
        "syllabus_requirement": "Establish what a single stack can and cannot coordinate before introducing any CFL-specific formal machinery.",
        "arc_objective": "Ground the arc in stack CAPABILITY: retrieve a working single-obligation PDA, distinguish one obligation family from two simultaneous ones, and reach a formal conclusion motivating the rest of the arc.",
        "stage_modes": [
            "retrieve_machine", "obligation_lifecycle", "one_outstanding_family", "two_kinds_of_information",
            "obligation_timeline", "stack_order_attack", "grammar_attempt", "multiple_coordination_pressure",
            "candidate_strategies", "formal_conclusion",
        ],
        "concepts": ["simultaneous_obligations", "one_stack_limitation"],
        "formal_terms": ["stack obligation", "LIFO order"],
        "visual_components": ["stack_capability_lab.py (real toc_pda_model execution + toc_cfl_memory_pressure_model obligation timeline)"],
        "sandbox_tools": [],
        "assessment": "Retrieved and explained a real single-obligation PDA's execution; identified the LIFO stack-order attack that breaks a naive multi-obligation strategy; reached a formal conclusion.",
        "misconceptions_targeted": [
            "A PDA is simply a machine that stores the whole input.",
        ],
    },
    {
        "mission_id": "TOC-13.2",
        "title": "Two Debts, One Stack",
        "syllabus_requirement": "Put a specific language under real memory PRESSURE: build genuinely different strategies for 0ⁿ1ⁿ2ⁿ and let each one fail on a real counterexample.",
        "arc_objective": "Make failure concrete and repeatable: two hand-built, deliberately flawed PDA strategies, each broken on a specific, verified counterexample, followed by the nondeterminism-doesn't-add-memory result.",
        "stage_modes": [
            "one_obligation", "two_reusable_obligations", "shared_encoding", "retrieval_collision", "strategy_repair",
            "nondeterminism_temptation", "branches_no_extra_memory", "counterstrategy_search",
            "evidence_vs_proof_checkpoint", "why_proof_tool", "bridge_to_pumping",
        ],
        "concepts": ["memory_pressure", "simultaneous_obligations"],
        "formal_terms": ["memory pressure", "existential acceptance (revisited)"],
        "visual_components": ["memory_pressure_lab.py (two real, hand-verified flawed PDA strategies + toc_cfl_memory_pressure_model)"],
        "sandbox_tools": ["toc_memory_pressure_lab"],
        "assessment": "Tested two real strategies against specific counterexamples (\"0012\", \"0122\") found by hand-tracing; correctly labeled repeated failure as evidence, not proof.",
        "misconceptions_targeted": [
            "NPDA has extra memory because it branches.",
            "Testing enough strings proves correctness.",
        ],
    },
    {
        "mission_id": "TOC-13.3",
        "title": "A Language That Resists the Stack",
        "syllabus_requirement": "Complete the EXPERIMENT/FAILURE phase with two further, genuinely different strategy attempts before formally motivating the CFL Pumping Lemma.",
        "arc_objective": "Close out engineering-level attempts (bounded finite-control states; a richer stack symbol) and make the 'my strategy failed' vs. 'all strategies fail' distinction explicit, then preview the exact CFL Pumping Lemma statement.",
        "stage_modes": [
            "replay_easy_pda", "extend_to_pressure", "inspect_stack_transcript", "try_extra_states",
            "try_richer_stack_symbols", "my_strategy_vs_all_strategies", "formally_motivate_pumping_lemma", "completion",
        ],
        "concepts": ["one_stack_limitation", "cfl_pumping_lemma"],
        "formal_terms": ["finite control", "pumping length (previewed)"],
        "visual_components": ["stack_resistant_language.py (a bounded-counter PDA + a compound-symbol PDA, both real and hand-verified to fail)"],
        "sandbox_tools": [],
        "assessment": "Tested a bounded-states strategy and a richer-stack-symbol strategy against real counterexamples; correctly classified the claim's status as EXPERIMENTALLY SUPPORTED, not PROVED.",
        "misconceptions_targeted": [
            "PDAs cannot count.",
        ],
    },
    {
        "mission_id": "TOC-13.4",
        "title": "Building the CFL Pumping Machine",
        "syllabus_requirement": "Build the CFL Pumping Lemma's exact statement piece by piece (PROOF phase begins): five-piece decomposition, two pumpable regions, the exact quantifier order, and a real pumping experiment.",
        "arc_objective": "Construct u/v/w/x/y for a real witness, verify decomposition constraints, pump at multiple values of i, and repeatedly distinguish one broken decomposition from a complete proof - including a positive control and a deliberately misleading successful pump.",
        "stage_modes": [
            "retrieve_regular_pumping_lemma", "five_pieces", "two_pumpable_regions", "pumping_window",
            "exact_theorem_conditions", "quantifier_tracker", "valid_invalid_decompositions",
            "why_one_decomposition_insufficient", "pump_i_0", "pump_i_2", "language_invariant_inspector",
            "positive_control", "misleading_successful_pump", "structured_theorem_assembly",
            "independent_theorem_explanation",
        ],
        "concepts": ["cfl_pumping_lemma", "cfl_decomposition", "two_pumpable_regions"],
        "formal_terms": ["CFL Pumping Lemma", "uvwxy decomposition", "pumping window"],
        "visual_components": ["cfl_pumping_machine.py (real toc_cfl_pumping_model decomposition, pump, and quantifier-order checks)"],
        "sandbox_tools": ["toc_cfl_pumping_machine"],
        "assessment": "Built a real u/v/w/x/y split satisfying |vwx|<=p and |vx|>=1; pumped at i=0 and i=2 against the actual language predicate; assembled the theorem's structured proof-block order.",
        "misconceptions_targeted": [
            "One successful pump proves CFL.",
            "No pumping decomposition found means not CFL.",
        ],
    },
    {
        "mission_id": "TOC-13.5",
        "title": "Attack Every Decomposition",
        "syllabus_requirement": "The flagship non-CFL proof: exhaustively discharge every structural class of decomposition for 0ⁿ1ⁿ2ⁿ, explicitly rejecting invalid shortcut arguments (S16's BAD ARGUMENT categories).",
        "arc_objective": "Re-derive the geometric fact bounding what a window can touch, enumerate every structural class from real witness positions (never hardcoded per-language labels), discharge each with a real breaking i, and complete a full universally-quantified proof.",
        "stage_modes": [
            "geometric_fact_review", "structural_classes_overview", "case_within_0", "case_within_1", "case_within_2",
            "case_crosses_01", "case_crosses_12", "case_board_tracker", "bad_argument_one_decomposition",
            "bad_argument_vague_reason", "bad_argument_bounded_search", "full_proof_completion",
            "case_file_record", "mission_recap",
        ],
        "concepts": ["cfl_decomposition", "decomposition_case_analysis", "pumping_contradiction"],
        "formal_terms": ["structural decomposition class", "pumping contradiction", "universal decomposition coverage"],
        "visual_components": ["cfl_decomposition_attack.py (real toc_cfl_pumping_model exhaustive check + position-derived WitnessRegion classification)"],
        "sandbox_tools": ["toc_cfl_decomposition_attack"],
        "assessment": "Discharged all 5 structural classes for witness 0^p1^p2^p by finding a real breaking i for each; explicitly rejected 3 named bad arguments; recorded a complete Case File conclusion.",
        "misconceptions_targeted": [
            "One bad decomposition proves non-CFL.",
            "A large finite test set passed counts as proof.",
            "Search terminated with no counterexample means no counterexample exists.",
        ],
    },
    {
        "mission_id": "TOC-13.6",
        "title": "The CFL Closure Factory",
        "syllabus_requirement": "Build the CFL TOOLKIT: grammar-level closure under union, concatenation, star, and reversal; intersection with a regular language; and the non-closure-under-intersection/complement results.",
        "arc_objective": "Construct every closure operation as a real, checkable grammar or product-automaton transformation, then build two concrete CFGs whose intersection reconstructs the already-proven non-CFL 0ⁿ1ⁿ2ⁿ, and chain that into non-closure under complement.",
        "stage_modes": [
            "union", "concatenation", "star", "reversal", "regular_intersection", "why_regular_filtering_safe",
            "construct_l1", "construct_l2", "intersect_l1_l2", "obtain_0n1n2n", "structured_closure_proof",
            "choose_closure_strategically",
        ],
        "concepts": [
            "cfl_closure_union", "cfl_closure_concatenation", "cfl_closure_star", "cfl_closure_reversal",
            "cfl_regular_intersection", "cfl_non_closure_intersection", "cfl_non_closure_complement",
            "closure_based_impossibility_proof",
        ],
        "formal_terms": ["closure property", "PDA-DFA product construction", "De Morgan bridge"],
        "visual_components": ["cfl_closure_factory.py (real toc_cfl_closure_model grammar constructions + genuine PDA x DFA product)"],
        "sandbox_tools": ["toc_cfl_closure_factory", "toc_cfl_intersection_counterexample"],
        "assessment": "Built and tested real closure grammars for all four operations; constructed L1={0ⁱ1ⁱ2ʲ} and L2={0ⁱ1ʲ2ʲ} and verified their intersection coincides with 0ⁿ1ⁿ2ⁿ via independent predicates; assembled the complement non-closure chain.",
        "misconceptions_targeted": [
            "CFLs closed under union implies closed under every set operation.",
        ],
    },
    {
        "mission_id": "TOC-13.7",
        "title": "Mapping the CFL Boundary",
        "syllabus_requirement": "Apply the full toolkit across several unfamiliar-looking languages (BOUNDARY phase begins): some deceptively complicated but CFL, some deceptively simple but not.",
        "arc_objective": "Classify a run of languages using PDA/CFG construction attempts and pumping pressure as evidence, correctly place aⁿbᵐcⁿ (context-free) and {ww} (not, via the classic 4-block witness) on the boundary, then transfer the process to a new case.",
        "stage_modes": [
            "pre_classification", "pda_challenge", "cfg_challenge", "pumping_pressure",
            "apparently_complicated_but_cfl", "apparently_simple_but_non_cfl", "evidence_vs_proof",
            "transfer_problem", "boundary_map",
        ],
        "concepts": ["cfl_pumping_lemma", "decomposition_case_analysis"],
        "formal_terms": ["CFL boundary", "classic {ww} witness"],
        "visual_components": ["cfl_boundary_lab.py (real construction/pumping checks across multiple reference languages)"],
        "sandbox_tools": ["toc_cfl_boundary_lab"],
        "assessment": "Correctly classified aⁿbᵐcⁿ as context-free and {ww} as non-context-free (via witness 0^p1^p0^p1^p, verified all_broken=True); transferred the full process to an unfamiliar language.",
        "misconceptions_targeted": [
            "\"I could not build a PDA\" proves non-context-free.",
        ],
    },
    {
        "mission_id": "TOC-13.8",
        "title": "Case Files: Crossing the CFL Boundary",
        "syllabus_requirement": "Final integrated capstone (BOUNDARY phase completes): diagnose, attempt, identify pressure, choose a strategy, produce a witness, discharge every case, defend against a false strategy, and record a structured final conclusion.",
        "arc_objective": "Transfer every skill built in this arc to an unfamiliar case (L = aⁿbⁿcⁿdⁿ, verified computationally to give a clean exhaustive proof after the master-prompt-suggested aⁱbʲcⁱdʲ was tested and rejected), closing with one complete, defended Case File entry.",
        "stage_modes": [
            "diagnose_memory_requirements", "attempt_construction", "identify_construction_pressure",
            "choose_proof_strategy", "produce_witness", "discharge_cases_or_closure",
            "defend_against_false_strategy", "record_final_conclusion",
        ],
        "concepts": ["cfl_pumping_lemma", "decomposition_case_analysis"],
        "formal_terms": ["CFL Pumping Lemma (applied)", "decomposition case analysis (applied)"],
        "visual_components": ["arc13_capstone.py (full diagnose->attempt->prove->defend pipeline on a new case)"],
        "sandbox_tools": [],
        "assessment": "Diagnosed the full memory requirement of aⁿbⁿcⁿdⁿ; tested and defeated the 'just one more letter' false strategy; produced a real witness and exhaustively discharged every decomposition case; recorded a complete, defended conclusion.",
        "misconceptions_targeted": [
            "A language that generalizes a known CFL pattern by one more letter is automatically still context-free.",
        ],
    },
)
