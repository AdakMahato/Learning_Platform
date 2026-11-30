"""Arc 6 traceability matrix ("Turn One Machine Into Another").

Course-scoped documentation (per CLAUDE.md §91), not generic platform
code: it is read by nothing at runtime and imported by nothing else. Its
only job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place, so a reviewer can walk every mission and confirm
nothing was built without an educational purpose and nothing the
blueprint required was skipped.

`ARC6_TRACEABILITY` is a tuple of per-mission records. Every `mission_id`,
`concepts` entry, and `sandbox_tools` entry named here is a real,
resolvable ID in this course's own mission/concept/sandbox registries -
this file does not introduce a second naming scheme.
"""

from __future__ import annotations

ARC6_TRACEABILITY = (
    {
        "mission_id": "TOC-6.1",
        "title": "Why Convert?",
        "syllabus_requirement": (
            "Arc 5 established that regex, NFA, DFA, regular grammar, Moore, and Mealy "
            "machines can all describe the same regular language. Arc 6 must now motivate "
            "and formalize CONVERTING between those representations."
        ),
        "arc_objective": "Establish the core invariant - form changes, language does not - before any algorithm is introduced.",
        "stage_modes": [
            "representation_map", "same_language_different_shape", "semantic_test",
            "classify_structural_semantic", "why_each_representation", "changes_and_contract",
            "route_selection", "investigation_brief", "completion",
        ],
        "concepts": ["conversion", "invariant", "representation"],
        "formal_terms": ["representation", "conversion", "invariant", "L(source) = L(target)"],
        "visual_components": ["conversion_map.py (representation map, side-by-side machine comparison)"],
        "sandbox_tools": ["toc_conversion_map_sandbox", "toc_semantic_equivalence_sandbox"],
        "assessment": "Structured classification (structural change vs. semantic change) + route selection + investigation-brief commitment, recorded in the Case File.",
        "misconceptions_targeted": [
            "Bounded agreement between two representations on a specimen set is not a formal proof of equivalence.",
        ],
    },
    {
        "mission_id": "TOC-6.2",
        "title": "Build the ε-NFA from a Regex",
        "syllabus_requirement": "Regex -> ε-NFA conversion via Thompson construction.",
        "arc_objective": "Teach Thompson construction as a genuine recursive algorithm over the regex AST, not a lookup table of pictures.",
        "stage_modes": [
            "blueprint", "fragment_interface", "literal_fragment", "epsilon_fragment",
            "empty_fragment", "concat_fragment", "union_fragment", "star_fragment",
            "predict_sequence", "watch_full_build", "debugger", "verify",
            "independent_construction", "completion",
        ],
        "concepts": ["fragment", "thompson_construction"],
        "formal_terms": ["fragment", "fragment interface (start/accept)", "Thompson construction", "ε-NFA"],
        "visual_components": ["thompson_studio.py", "nfa_graph.py (fragment-by-fragment rendering)"],
        "sandbox_tools": ["toc_thompson_builder_sandbox", "toc_thompson_debugger_sandbox"],
        "assessment": "Predict-then-verify on each construction rule (literal/ε/∅/concat/union/star), a debugger phase diagnosing an injected structural defect, and an independent from-scratch construction.",
        "misconceptions_targeted": [
            "Thompson gives one state per regex operator.",
            "ε means delete the transition.",
            "∅ and ε mean basically the same thing.",
        ],
    },
    {
        "mission_id": "TOC-6.3",
        "title": "Collapse Possibilities into a DFA",
        "syllabus_requirement": "ε-NFA -> DFA conversion via subset construction.",
        "arc_objective": "Show that subset construction is Arc 4's own active-state-set idea, frozen into a canonical DFA state identity.",
        "stage_modes": [
            "recall_frontier", "freeze_frontier", "start_subset", "symbol_move",
            "close_again", "build_transition", "accepting_subset", "discover_subsets",
            "duplicate_subset", "empty_subset", "complete_construction", "verify_debug",
            "completion",
        ],
        "concepts": ["nfa_state_subset", "subset_construction", "reachable_subset", "accepting_subset"],
        "formal_terms": ["subset", "ε-closure", "move", "reachable subset", "accepting subset", "empty subset"],
        "visual_components": ["subset_construction_board.py", "dfa_graph.py (subset-labeled states)"],
        "sandbox_tools": ["toc_subset_construction_sandbox"],
        "assessment": "Step-by-step worklist construction (start subset -> move -> closure -> new/duplicate subset detection) ending in a full DFA the learner must verify against the source NFA.",
        "misconceptions_targeted": [
            "Every path becomes a DFA state.",
            "A DFA state corresponds to one NFA state.",
            "Every powerset subset becomes a DFA state.",
            "An accepting subset needs all member states accepting.",
        ],
    },
    {
        "mission_id": "TOC-6.4",
        "title": "Remove What We Don't Need",
        "syllabus_requirement": "DFA minimization: unreachable-state removal and equivalent-state merging.",
        "arc_objective": "Teach minimization as a provable process (table-filling, cross-checked by partition refinement), never a visual-similarity heuristic.",
        "stage_modes": [
            "redundant_dfa", "reachability_first", "remove_unreachable", "compare_future_behavior",
            "pair_table", "initial_marking", "propagate", "one_witness_enough", "merge",
            "verify_reduced", "partition_refinement", "defend_minimal", "completion",
        ],
        "concepts": ["unreachable_state", "distinguishable_states", "equivalent_states", "table_filling", "partition_refinement", "minimized_dfa"],
        "formal_terms": ["unreachable state", "distinguishable states", "equivalent states", "table filling", "partition refinement", "minimized DFA"],
        "visual_components": ["minimization_lab.py (distinguishability table, partition view)"],
        "sandbox_tools": ["toc_minimization_sandbox", "toc_partition_refinement_sandbox"],
        "assessment": "Mark the table to a fixpoint with real base-case/propagation events, cross-validate against an independently-run partition refinement, then defend the final minimal DFA's minimality.",
        "misconceptions_targeted": [
            "Similar outgoing arrows means equivalent.",
            "Minimization deletes whatever looks unnecessary.",
            "Minimization can change the language.",
            "Unreachable state still matters to the accepted language.",
            "Different minimized DFAs can't both be correct.",
        ],
    },
    {
        "mission_id": "TOC-6.5",
        "title": "Turn a DFA Back into a Regex",
        "syllabus_requirement": "DFA -> regex conversion via GNFA state elimination.",
        "arc_objective": "Close the loop of the pipeline: show that even the DFA-to-regex direction is a genuine, checkable algorithm.",
        "stage_modes": [
            "why_gnfa", "gnfa_intro", "normalize", "edge_label_semantics", "eliminate_one",
            "loop_handling", "direct_plus_indirect", "elimination_order", "complete_example",
            "verify_final_regex", "completion",
        ],
        "concepts": ["gnfa", "path_expression", "state_elimination", "elimination_order"],
        "formal_terms": ["GNFA", "regex-labeled edge / path expression", "state elimination", "elimination order"],
        "visual_components": ["gnfa_workbench.py", "gnfa_graph.py"],
        "sandbox_tools": ["toc_gnfa_elimination_sandbox", "toc_elimination_order_sandbox"],
        "assessment": "Normalize a DFA into a GNFA, eliminate states one at a time (including the i==j self-loop case), and verify the final regex against the source DFA under two different elimination orders.",
        "misconceptions_targeted": [
            "State elimination has one canonical answer.",
            "Different elimination orders describe different languages.",
        ],
    },
    {
        "mission_id": "TOC-6.6",
        "title": "Run the Full Conversion Pipeline",
        "syllabus_requirement": "Capstone: carry an unfamiliar language through the entire Regex -> Thompson -> subset -> minimize -> GNFA -> regex pipeline.",
        "arc_objective": "Assess transfer across the whole pipeline on a fresh language, including diagnosing a deliberately broken stage and defending the final classification.",
        "stage_modes": ["specify", "thompson", "subset", "minimize", "back_to_regex", "break_pipeline", "defense", "completion"],
        "concepts": ["conversion", "invariant", "thompson_construction", "subset_construction", "minimized_dfa", "state_elimination"],
        "formal_terms": ["full pipeline: regex -> ε-NFA -> DFA -> reachable DFA -> minimized DFA -> GNFA -> regex"],
        "visual_components": ["arc6_capstone.py (all 5 prior visual components reused end-to-end)"],
        "sandbox_tools": [],
        "assessment": (
            "End-to-end construction on L=(01|10)* (fresh, not reused from Arc 3/4/5), a "
            "defect-diagnosis phase (identify which pipeline stage a planted bug broke), and "
            "structured (non-free-text-primary) defense questions."
        ),
        "misconceptions_targeted": [
            "Bounded tests prove equivalence (re-tested at capstone scale across the full pipeline).",
        ],
    },
)


def summarize() -> str:
    """A short human-readable audit view - not used at runtime, only for
    manual review (e.g. `python -c "from courses.theory_of_computation.arc6_traceability import summarize; print(summarize())"`)."""
    lines = []
    for m in ARC6_TRACEABILITY:
        lines.append(f"{m['mission_id']} - {m['title']}")
        lines.append(f"  requirement: {m['syllabus_requirement']}")
        lines.append(f"  objective:   {m['arc_objective']}")
        lines.append(f"  concepts:    {', '.join(m['concepts'])}")
        lines.append(f"  misconceptions: {len(m['misconceptions_targeted'])}")
    return "\n".join(lines)
