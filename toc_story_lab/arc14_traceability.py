"""Arc 14 traceability matrix ("Give It a Tape": Turing Machines,
Computation, Simulation, and the Universal Machine).

Course-scoped documentation (per CLAUDE.md §91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place. `ARC14_TRACEABILITY` is a tuple of per-mission
records; every `mission_id`, `concepts` entry, and `sandbox_tools` entry
named here is a real, resolvable ID in this course's own mission/concept/
sandbox registries - validated programmatically (never from memory) in
this session against the real mission YAML files.
"""

from __future__ import annotations

ARC14_TRACEABILITY = (
    {
        "mission_id": "TOC-14.1",
        "title": "Why Give a Machine a Tape?",
        "syllabus_requirement": "Motivate the Turing machine through the Arc 13 boundary rather than starting from the formal 7-tuple.",
        "arc_objective": "Retrieve exactly what ran out for the stack, then earn the tape's defining capability (freely-ordered, revisitable access) through real writes, rewrites, and both-direction movement before any formal notation.",
        "stage_modes": [
            "retrieve_boundary", "retrieve_pda", "compare_memory_access", "write_something", "leave_and_return",
            "rewrite", "move_both_directions", "working_memory", "revisit_pattern", "formal_bridge",
        ],
        "concepts": ["turing_machine", "tm_tape"],
        "formal_terms": ["Turing machine", "tape"],
        "visual_components": ["tm_motivation_lab.py (real toc_tm_model writes/rewrites/moves, real toc_pda_model replay)"],
        "sandbox_tools": [],
        "assessment": "Correctly identified that access pattern, not raw memory size, is the load-bearing PDA-vs-TM difference; performed a real tape write and confirmed a marker survives being left and revisited.",
        "misconceptions_targeted": [
            "A Turing machine is just a stronger PDA.",
        ],
    },
    {
        "mission_id": "TOC-14.2",
        "title": "The Machine Anatomy",
        "syllabus_requirement": "Introduce every formal TM component (tape, alphabets, blank, head, transition, configuration, halting statuses) via observed behavior before the formal 7-tuple.",
        "arc_objective": "Build the full formal vocabulary M = (Q, Σ, Γ, δ, q0, q_accept, q_reject) from real, already-observed machine behavior - never a dense definition presented cold.",
        "stage_modes": [
            "tape", "input_alphabet", "tape_alphabet", "blank_symbol", "head", "read_write_move",
            "state", "transition", "configuration", "accept_reject_continue", "formal_tuple",
        ],
        "concepts": ["tm_head", "tm_blank_symbol", "tm_transition_function", "tm_configuration"],
        "formal_terms": ["input alphabet (Σ)", "tape alphabet (Γ)", "blank symbol", "transition function (δ)", "configuration"],
        "visual_components": ["tm_anatomy.py (real toc_tm_model/tm_graph rendering of a real reference machine)"],
        "sandbox_tools": ["toc_tm_tape_lab"],
        "assessment": "Remediation pass: 6 of 11 stages converted from static exposition to real graded puzzles - predicted the head's real read symbol, distinguished Σ from Γ via a real multiselect, identified real states among decoys, predicted a real transition's write/next-state before reveal, and manipulated the real head/tape directly; correctly related Σ ⊆ Γ; assembled the formal 7-tuple in the standard order; observed all three real halting/continuing statuses on a real machine.",
        "misconceptions_targeted": [
            "A Turing machine reads the whole tape.",
            "More states give unbounded memory.",
        ],
    },
    {
        "mission_id": "TOC-14.3",
        "title": "Make the Tape Work",
        "syllabus_requirement": "Teach the tape as mutable working memory via the MARK -> MOVE -> SEARCH -> RETURN -> REWRITE -> REPEAT pattern, made visible through actual execution.",
        "arc_objective": "Make the recurring multi-pass tape algorithm pattern concrete and real (never taught only as a list) via a hand-built two-block scanner, before the three-block flagship.",
        "stage_modes": [
            "mark_a_symbol", "scan_right", "detect_condition", "scan_left", "return_to_remembered_position",
            "introduce_work_symbols", "modify_original_input", "preserve_vs_destroy", "build_repeated_scan_pattern",
            "track_head_position", "inspect_one_transition_detail", "mini_open_ended_program",
        ],
        "concepts": ["tm_tape", "tm_configuration"],
        "formal_terms": ["working symbol", "mark-sweep-return"],
        "visual_components": ["tm_tape_workshop.py (real toc_tm_reference.zero_n_one_n execution + free-form tape workshop)"],
        "sandbox_tools": ["toc_tm_machine_builder"],
        "assessment": "Distinguished a preserving mark from a destructive overwrite; correctly reasoned about a mini tape program's behavior before running it.",
        "misconceptions_targeted": [],
    },
    {
        "mission_id": "TOC-14.4",
        "title": "Mark, Sweep, Return",
        "syllabus_requirement": "The flagship investigation: build, execute, and debug the real 0^n1^n2^n Turing machine, establishing its correctness invariant explicitly.",
        "arc_objective": "Recognize L = {0^n1^n2^n}, exactly what Arc 13 proved lies beyond every PDA and CFG, via a real mark-sweep-return construction with an order-check pre-pass, then debug 5 deliberately broken variants from real configuration traces.",
        "stage_modes": [
            "mark_first_0", "search_matching_1", "search_matching_2", "return", "repeat_cycle",
            "detect_missing_partner", "detect_extra_partner", "detect_wrong_ordering", "acceptance_cleanup",
            "establish_invariant", "debug_broken_transition", "completed_machine",
        ],
        "concepts": ["mark_sweep_return"],
        "formal_terms": ["mark-sweep-return algorithm", "correctness invariant"],
        "visual_components": ["tm_three_region_matcher.py (real toc_tm_reference.build_zero_n_one_n_two_n execution + 5 real faulty variants)"],
        "sandbox_tools": ["toc_tm_three_block_matcher"],
        "assessment": "Confirmed real rejections from a missing partner, an extra partner, and wrong ordering; stated the X/Y/Z-count invariant explicitly; diagnosed a broken variant from its real trace and recorded a real Case File conclusion.",
        "misconceptions_targeted": [
            "A machine that marks and re-scans symbols is not 'cheating.'",
        ],
    },
    {
        "mission_id": "TOC-14.5",
        "title": "Program a Computation",
        "syllabus_requirement": "Move beyond recognizers into transformers; establish the honest non-halting/execution-limit vocabulary before Mission 14.6 needs it.",
        "arc_objective": "Distinguish recognition from transformation via a real unary-increment machine, build and debug a macro abstraction over real transitions, and commit to the one honest conclusion a truncated run supports.",
        "stage_modes": [
            "recognizer_vs_transformer", "unary_increment", "copy_duplicate_region", "separator_handling",
            "scan_mark_return_abstraction", "algorithmic_macro_idea", "macro_expansion", "debug_macro",
            "intentionally_looping_machine", "accept_reject_continue", "simulation_bound_vs_behavior",
            "trace_analysis", "open_ended_mini_task",
        ],
        "concepts": ["tm_recognizer_vs_transformer", "tm_non_halting", "tm_execution_bound"],
        "formal_terms": ["transformer", "execution limit"],
        "visual_components": ["tm_program_lab.py (real toc_tm_reference.unary_increment/looping_machine + a real 2-tape copy demo)"],
        "sandbox_tools": ["toc_tm_program_lab", "toc_tm_execution_debugger"],
        "assessment": "Predicted and verified a transformer's real output; correctly identified a missing case in a macro expansion; committed to 'did not halt within the observed bound' as the only honest conclusion from a truncated run.",
        "misconceptions_targeted": [
            "If a machine has not halted yet, it never will.",
            "Step-limit reached means reject.",
        ],
    },
    {
        "mission_id": "TOC-14.6",
        "title": "One Machine, Many Representations",
        "syllabus_requirement": "Show that TM variants (stay-put, multi-tape, nondeterministic) differ in organization/convenience without changing computational power, via real simulation, never a slogan.",
        "arc_objective": "Demonstrate each variant with a real construction: STAY simulated via a real L/R-only rewrite, a genuine 2-tape execution with a real combined-track encoding, and existential acceptance over a real bounded computation tree.",
        "stage_modes": [
            "stay_put_move", "simulate_stay_with_lr", "multiple_tapes", "multi_tape_execution",
            "encode_multiple_tapes_on_one", "one_tape_simulation", "nondeterministic_branching",
            "existential_acceptance", "compare_convenience_vs_power", "representation_equivalence",
            "formal_conclusion",
        ],
        "concepts": ["tm_stay_put_move", "tm_multi_tape", "tm_nondeterministic"],
        "formal_terms": ["multi-tape Turing machine", "existential acceptance", "nondeterministic Turing machine"],
        "visual_components": ["tm_variant_lab.py (real toc_tm_variants.simulate_stay_with_lr/MultiTapeTM/build_computation_tree)"],
        "sandbox_tools": ["toc_tm_variant_lab"],
        "assessment": "Remediation pass: 4 of 11 stages converted to real predict-then-reveal/count-the-real-tuple checks (STAY direction, tape count from a real transition tuple, leaf-verdict count of a real computation tree, convenience-vs-power classification); confirmed a real L/R-only simulation of STAY behaves identically to the original; ran a real 2-tape copy machine and read its combined-track snapshot; stated existential acceptance precisely for a real 2-branch machine.",
        "misconceptions_targeted": [
            "Nondeterminism gives free extra memory.",
            "Multi-tape machines are automatically more computationally powerful.",
        ],
    },
    {
        "mission_id": "TOC-14.7",
        "title": "Machines That Describe Machines",
        "syllabus_requirement": "Lead into universal computation: machine description -> encoded string -> data, built up piece by piece before the full Universal Machine.",
        "arc_objective": "Build a canonical, deterministic, round-trippable machine encoding piece by piece (state, symbol, transition, entire machine, machine+input), then simulate one real decoded step and compare direct vs. simulated execution.",
        "stage_modes": [
            "transition_rule_as_data", "encode_a_state", "encode_a_symbol", "encode_a_transition",
            "encode_entire_machine", "encode_machine_plus_input", "interpreter_idea", "simulate_one_step",
            "simulated_tape", "machine_as_data", "compare_direct_and_simulated", "universal_machine_concept",
        ],
        "concepts": ["tm_machine_encoding", "universal_turing_machine"],
        "formal_terms": ["machine encoding (⟨M⟩)", "⟨M, w⟩"],
        "visual_components": ["tm_encoding_lab.py (real toc_tm_encoding.encode/decode + toc_tm_universal.simulate_universal)"],
        "sandbox_tools": ["toc_tm_encoding_lab"],
        "assessment": "Remediation pass: 7 of 12 stages converted to real graded puzzles - identified the correct field-ordered encoding among real decoys, flagged unsafe state names against the real reserved separators, predicted a real interpreter step before reveal, and predicted direct-vs-universal agreement before running both; encoded a real machine end to end and confirmed a real round-trip decode; simulated one real interpreted step and inspected the real simulated tape; correctly stated the machine-as-data realization.",
        "misconceptions_targeted": [
            "A machine description is fundamentally different from ordinary input.",
        ],
    },
    {
        "mission_id": "TOC-14.8",
        "title": "Case Files: The Universal Case File",
        "syllabus_requirement": "Final integrated capstone: construct, encode, run directly and universally, compare, modify the encoding, and test an unfamiliar machine.",
        "arc_objective": "Combine every skill built in this arc - construction, tape reasoning, execution, debugging, encoding, simulation - into one investigation, closing with a real Case File conclusion spanning Arc 8 through Arc 14.",
        "stage_modes": [
            "choose_machine", "encode_it", "choose_input", "run_direct", "run_universal",
            "compare_behaviors", "modify_encoded_machine", "test_unfamiliar_machine", "final_case_file_conclusion",
        ],
        "concepts": ["universal_turing_machine", "direct_vs_universal_simulation"],
        "formal_terms": ["U(⟨M, w⟩)", "direct vs. universal simulation"],
        "visual_components": ["tm_universal_case_file.py (full construct->encode->run-direct->run-universal->compare->modify->test-unfamiliar->conclude pipeline)"],
        "sandbox_tools": ["toc_tm_universal_machine"],
        "assessment": "Verified direct and universal execution agree on a real chosen machine; observed the Universal Machine follow a genuinely modified encoded description; applied the full pipeline to a new 'swap first two symbols' transformer never used earlier in the arc.",
        "misconceptions_targeted": [
            "Universal computation means the universal machine magically knows another machine.",
        ],
    },
)
