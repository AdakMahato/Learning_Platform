"""Arc 9 traceability matrix ("Give It a Stack": Pushdown Automata,
finite control + stack memory).

Course-scoped documentation (per CLAUDE.md §91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only job
is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place. `ARC9_TRACEABILITY` is a tuple of per-mission
records; every `mission_id`, `concepts` entry, and `sandbox_tools` entry
named here is a real, resolvable ID in this course's own mission/concept/
sandbox registries.
"""

from __future__ import annotations

ARC9_TRACEABILITY = (
    {
        "mission_id": "TOC-9.1",
        "title": "The Memory Upgrade",
        "syllabus_requirement": "Motivate a stack as the smallest useful memory upgrade beyond finite state, without jumping straight to unrestricted memory.",
        "arc_objective": "Bridge directly from Arc 8's proof that 0^n1^n is not regular to a genuine need for growable, disciplined memory - naming 'stack' only at the very end.",
        "stage_modes": [
            "recall_0n1n", "more_states_fails", "growing_memory", "compare_memory_and_scope",
            "stack_concept_intro", "push_pop_experiment", "compare_finite_vs_stack",
            "propose_obligations", "introduce_pda_name", "completion",
        ],
        "concepts": ["pda_stack", "lifo", "pda_finite_control", "pushdown_automaton"],
        "formal_terms": ["stack", "LIFO", "finite control", "pushdown automaton"],
        "visual_components": ["memory_upgrade.py (real push/pop experiment via toc_stack_model)"],
        "sandbox_tools": ["toc_stack_push_pop_sandbox"],
        "assessment": "Structured comparison of memory models, a real push/pop experiment, and correct identification of finite control's vs the stack's role.",
        "misconceptions_targeted": [
            "A PDA is a DFA with more states.",
            "Adding a stack gives unrestricted computational power.",
        ],
    },
    {
        "mission_id": "TOC-9.2",
        "title": "Meet the Stack",
        "syllabus_requirement": "Teach stack anatomy, the input/stack alphabet distinction, and push/pop/replacement operations via a real interactive Stack Console.",
        "arc_objective": "Establish top-only access as the defining, disciplined restriction that makes a stack analyzable, before any PDA transition is introduced.",
        "stage_modes": [
            "stack_anatomy", "input_vs_stack_alphabet", "push_experiment", "pop_experiment",
            "top_only_access_challenge", "replacement", "separate_operations_and_conditions",
            "invalid_stack_action", "stack_operation_prediction", "formalize_stack_semantics", "completion",
        ],
        "concepts": ["pda_stack_symbol", "top_only_access", "pda_push", "pda_pop", "pda_replacement"],
        "formal_terms": ["stack alphabet Γ", "top", "bottom marker", "push", "pop", "replacement"],
        "visual_components": ["stack_console.py (real Stack Console: push/pop/replace/validate)"],
        "sandbox_tools": ["toc_stack_console_sandbox"],
        "assessment": "Real, validated stack operations; a genuinely rejected invalid action; a correctly predicted operation result.",
        "misconceptions_targeted": [
            "A PDA can inspect arbitrary stack positions.",
            "Push means consume input / pop means consume input.",
            "The input alphabet and stack alphabet must be identical.",
        ],
    },
    {
        "mission_id": "TOC-9.3",
        "title": "One Step, One Configuration",
        "syllabus_requirement": "Introduce the configuration (q, w, α) and genuine transition semantics, only after intuitive stack manipulation.",
        "arc_objective": "Ground every future PDA execution in real, precomputed configuration sequences - never scripted narration - and teach epsilon transitions as distinct from empty-stack conditions.",
        "stage_modes": [
            "configuration_intro", "state_and_input_components", "stack_component", "read_top_condition",
            "transition_result", "epsilon_transition", "configuration_step", "computation_path_notation",
            "predict_next_configuration", "debugger", "independent_trace", "completion",
        ],
        "concepts": ["pda_configuration", "pda_transition_relation", "epsilon_transition_pda", "computation_path"],
        "formal_terms": ["configuration (q,w,α)", "δ(q,a,X)", "epsilon transition", "C0 ⊢ C1 ⊢ C2"],
        "visual_components": ["configuration_timeline.py (real step-by-step execution + debugger)"],
        "sandbox_tools": ["toc_configuration_step_sandbox"],
        "assessment": "Correctly predicted full next configurations (all three components); correctly diagnosed an injected stack-symbol defect.",
        "misconceptions_targeted": [
            "Epsilon input means empty stack.",
            "Empty input means empty stack.",
        ],
    },
    {
        "mission_id": "TOC-9.4",
        "title": "Build the Matcher",
        "syllabus_requirement": "Build a complete 0^n1^n PDA framed around stack obligations, with an explicit, stated stack invariant.",
        "arc_objective": "Show finite control and the stack performing genuinely different jobs (phase tracking vs obligation counting) on the arc's primary construction.",
        "stage_modes": [
            "identify_and_translate_obligation", "build_push_transition", "enter_second_phase", "read_pop",
            "repeat_matching", "too_many_1s", "too_many_0s", "accept_epsilon_case", "enforce_order",
            "stack_invariant_stage", "build_debug_defend", "completion",
        ],
        "concepts": ["pda_stack_invariant", "pda_finite_control", "pda_stack_role"],
        "formal_terms": ["stack invariant", "phase"],
        "visual_components": ["pda_matcher_builder.py (Stack Obligation Builder, real construction + failure diagnosis)"],
        "sandbox_tools": ["toc_matcher_test_sandbox"],
        "assessment": "Correctly built real transitions, diagnosed too-many-1s/0s and out-of-order failures against the real engine, stated the exact stack invariant.",
        "misconceptions_targeted": [
            "One stack symbol can represent arbitrary old information with random access.",
            "Finite control is unnecessary once a stack exists.",
        ],
    },
    {
        "mission_id": "TOC-9.5",
        "title": "The Machine That Must Guess",
        "syllabus_requirement": "Teach nondeterministic PDA guessing via a real bounded computation tree, on a language with no marked midpoint.",
        "arc_objective": "Extend Arc 4's NFA-branching intuition ('one history, multiple possible states') to 'one configuration, multiple possible configurations, each with its own stack'.",
        "stage_modes": [
            "midpoint_problem_and_guess", "multiple_branches", "successful_branch", "failed_branches",
            "stack_role", "symbol_matching", "existential_acceptance", "computation_tree",
            "branch_debugger", "build_npda", "completion",
        ],
        "concepts": ["nondeterministic_pda", "computation_tree", "computation_branch", "existential_acceptance"],
        "formal_terms": ["nondeterministic PDA", "computation tree", "existential acceptance"],
        "visual_components": ["npda_guessing.py (Computation Tree signature experience, real bounded search)"],
        "sandbox_tools": ["toc_computation_tree_sandbox"],
        "assessment": "Correctly traced a successful branch, correctly interpreted an all-branches-fail result as genuine rejection.",
        "misconceptions_targeted": [
            "Every PDA is deterministic.",
            "Nondeterminism means randomness.",
            "Every accepting branch must succeed / one failed branch means rejection.",
        ],
    },
    {
        "mission_id": "TOC-9.6",
        "title": "How Does a PDA Accept?",
        "syllabus_requirement": "Teach final-state and empty-stack acceptance as independent conventions, then the formal 7-tuple.",
        "arc_objective": "Prevent acceptance-condition confusion by making the three underlying conditions (input exhausted / stack empty / accepting state) explicitly independent, tested on real machines.",
        "stage_modes": [
            "two_acceptance_conventions", "three_independent_conditions", "classify_examples",
            "final_state_execution", "empty_stack_execution", "acceptance_debugger", "npda_acceptance",
            "formal_pda_definition", "formal_semantics_check", "completion",
        ],
        "concepts": ["final_state_acceptance_pda", "empty_stack_acceptance", "pushdown_automaton", "pda_transition_relation"],
        "formal_terms": ["final-state acceptance", "empty-stack acceptance", "P = (Q,Σ,Γ,δ,q0,Z0,F)"],
        "visual_components": ["pda_acceptance.py (Acceptance Mode Comparator + formal tuple inspector)"],
        "sandbox_tools": ["toc_acceptance_comparator_sandbox"],
        "assessment": "Correctly classified all four stack/state combinations; correctly mapped a real transition to δ(q,a,X).",
        "misconceptions_targeted": [
            "A PDA always needs empty-stack acceptance.",
            "A PDA always needs final-state acceptance.",
            "Input exhaustion automatically means acceptance.",
            "Empty stack automatically means acceptance.",
        ],
    },
    {
        "mission_id": "TOC-9.7",
        "title": "The Stack Machine Investigator",
        "syllabus_requirement": "Capstone investigation on a fresh language with no machine given, requiring diagnosis, construction, attack, and defense.",
        "arc_objective": "Transfer every Arc 9 skill (memory diagnosis, invariant statement, transition construction, tool-selection judgment about nondeterminism) to a^n b^m c^n, a language not used earlier in the arc.",
        "stage_modes": [
            "case_introduction", "memory_diagnosis_and_invariant", "stack_alphabet", "push_phase",
            "pop_match_phase", "optional_guess", "accepted_execution", "attack_the_machine",
            "final_defense", "completion",
        ],
        "concepts": ["pda_stack_invariant", "tool_selection", "transfer_regularity"],
        "formal_terms": ["stack invariant", "tool selection"],
        "visual_components": ["pda_investigator.py (5-question fresh capstone case, real engine throughout)"],
        "sandbox_tools": [],
        "assessment": "Correctly diagnosed memory need and invariant, built real transitions, correctly judged nondeterminism unnecessary, predicted every adversarial attack string correctly.",
        "misconceptions_targeted": [
            "Every PDA needs nondeterminism.",
            "More expressive means more practical (added complexity - guessing - only when the language actually requires it).",
        ],
    },
)
