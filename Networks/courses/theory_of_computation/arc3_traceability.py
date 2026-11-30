"""Arc 3 traceability matrix ("Build the Checker": Deterministic Finite
Automata).

Course-scoped documentation (per CLAUDE.md S91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place, matching the Arc 6-12 traceability files'
structure exactly. `ARC3_TRACEABILITY` is a tuple of per-mission records;
every `mission_id`, `concepts` entry, and `sandbox_tools` entry named here
is a real, resolvable ID in this course's own mission/concept/sandbox
registries - `stage_modes` for every record below was extracted directly
from the real TOC-3.N.yaml files (never hand-typed from memory), the same
verification discipline used for Arc 6-12 (stabilization-pass Phase 6).

Written retroactively (Arc 3 was implemented before this course adopted
the traceability-file requirement in Arc 6), so this reflects the
ACTUALLY-implemented arc, not a blueprint.
"""

from __future__ import annotations

ARC3_TRACEABILITY = (
    {
        "mission_id": "TOC-3.1",
        "title": "From Memory to Machine",
        "syllabus_requirement": "Turn Arc 2's semantic memory model into an actual deterministic transition system, and discover determinism from first principles.",
        "arc_objective": "Reconnect the even-1s memory design to a real transition system the learner assembles themselves, and let determinism emerge as the answer to 'why can't a state/symbol pair have two destinations?' rather than being stated up front.",
        "stage_modes": ["text", "retrieve_memory", "update_memory", "graph_the_memory", "discover_determinism", "lookup_transition", "consolidate_memory_link", "completion"],
        "concepts": ["determinism", "transition_function"],
        "formal_terms": ["determinism", "transition function"],
        "visual_components": ["dfa_foundations.py (retrieve_memory/update_memory/graph_the_memory/discover_determinism/lookup_transition modes)"],
        "sandbox_tools": [],
        "assessment": "Predicted and verified every transition update against the even-1s memory rule; assembled a real machine graph from own transition choices; discovered why one state/symbol pair cannot have two destinations.",
        "misconceptions_targeted": [
            "A transition system built from a memory design is a different, unrelated object from that memory design.",
        ],
    },
    {
        "mission_id": "TOC-3.2",
        "title": "Complete, or It Isn't a Checker",
        "syllabus_requirement": "Establish completeness as a formal DFA requirement, distinguishing a recoverable rejecting state from a genuine dead state.",
        "arc_objective": "Watch a deliberately incomplete machine hit an undefined situation firsthand, locate the gap with a coverage matrix, and repair it - establishing that a dead state is a convenience, never a requirement.",
        "stage_modes": ["text", "missing_transition_investigation", "coverage_matrix", "ends_in_b_example", "at_most_two_example", "dead_state_question", "repair_activity", "completion"],
        "concepts": ["completeness", "dead_state"],
        "formal_terms": ["completeness", "dead state"],
        "visual_components": ["dfa_completeness.py (missing_transition_investigation/coverage_matrix/dead_state_question/repair_activity modes)"],
        "sandbox_tools": [],
        "assessment": "Located a missing transition using a real coverage matrix; distinguished a currently-rejecting-but-recoverable state from a genuine dead state; repaired a real missing transition and confirmed completeness afterward.",
        "misconceptions_targeted": [
            "Every DFA must have an explicit dead state.",
            "A state the machine is currently rejecting from is automatically a dead state.",
        ],
    },
    {
        "mission_id": "TOC-3.3",
        "title": "The Formal Machine",
        "syllabus_requirement": "Assemble the formal 5-tuple D = (Q, Σ, δ, q0, F) and define the language recognized by a DFA, L(D).",
        "arc_objective": "Name the already-familiar transition lookup as δ and assemble the full formal tuple, confirming F can hold any number of states and that acceptance depends only on the final state reached.",
        "stage_modes": ["text", "delta_intro", "formal_tuple_intro", "f_is_a_set", "start_state_epsilon", "formal_assembly", "final_state_emphasis", "recognized_language", "completion"],
        "concepts": ["transition_function", "dfa_formal_definition", "accepting_state", "recognized_language"],
        "formal_terms": ["δ (delta)", "D = (Q, Σ, δ, q0, F)", "L(D)"],
        "visual_components": ["dfa_formalization.py (delta_intro/formal_tuple_intro/f_is_a_set/start_state_epsilon/formal_assembly/final_state_emphasis/recognized_language modes)"],
        "sandbox_tools": [],
        "assessment": "Assembled and decomposed the formal 5-tuple; confirmed F may hold zero, one, several, or all states; connected q0 to ε; stated L(D) precisely.",
        "misconceptions_targeted": [
            "F must contain exactly one state.",
            "Acceptance depends on which states were visited along the way, not only the final state.",
        ],
    },
    {
        "mission_id": "TOC-3.4",
        "title": "See It Run",
        "syllabus_requirement": "Provide a synchronized graph/table/state-meaning/execution-trace view, with predict-then-verify execution including a genuine dead-state run.",
        "arc_objective": "Let the learner explore one machine through every representation at once, then predict a run before verifying it, including a run that dies in a real dead state.",
        "stage_modes": ["text", "explore", "execute", "explore", "execute", "choice", "completion"],
        "concepts": ["dfa_formal_definition", "dead_state"],
        "formal_terms": ["execution trace", "formal state label (q0, q1, ...)"],
        "visual_components": ["synchronized_machine_view.py (explore/execute modes - graph, transition table, state meanings, and execution trace kept in sync)"],
        "sandbox_tools": ["toc_dfa_explorer", "toc_dfa_string_conveyor"],
        "assessment": "Predicted a machine's next state before advancing and verified it against the real transition; stepped a real execution trace to a final ACCEPT/REJECT verdict, including a genuine dead-state run.",
        "misconceptions_targeted": [
            "The graph, transition table, and execution trace are three different machines rather than three views of the same one.",
        ],
    },
    {
        "mission_id": "TOC-3.5",
        "title": "Build the Checker",
        "syllabus_requirement": "Have the learner construct complete, deterministic DFAs themselves at decreasing levels of guidance, then audit and debug a real machine.",
        "arc_objective": "Move from fully-scaffolded to fully-independent construction across four machines, then audit a finished machine against a formal checklist and repair one with a genuinely wrong (not missing) transition.",
        "stage_modes": ["text", "build", "build", "build", "build", "audit", "debugger", None, None, "choice", "text", "completion"],
        "concepts": ["dfa_formal_definition", "determinism", "completeness"],
        "formal_terms": ["construction checklist", "semantic error"],
        "visual_components": ["dfa_construction_workbench.py (build/audit/debugger modes)", "case_file.py"],
        "sandbox_tools": ["toc_dfa_free_build", "toc_dfa_debugger_practice"],
        "assessment": "Constructed four complete, deterministic DFAs at decreasing scaffolding levels; audited a finished machine against the formal checklist; diagnosed and repaired a machine with a semantically wrong transition.",
        "misconceptions_targeted": [
            "A machine that looks complete and runs without crashing must be correct.",
            "Debugging a DFA only means finding missing transitions, never wrong ones.",
        ],
    },
    {
        "mission_id": "TOC-3.6",
        "title": "The Capstone",
        "syllabus_requirement": "Close Arc 3 with an independent construction-and-defense investigation on an unfamiliar language.",
        "arc_objective": "Have the learner build, audit, and defend a complete DFA for a language they have never seen a memory design for, distinguishing their own tests (evidence) from a formal guarantee (proof).",
        "stage_modes": ["text", "build", "audit", "defense", None, None, "question", "choice", "text", "completion"],
        "concepts": ["dfa_formal_definition", "evidence_vs_proof"],
        "formal_terms": ["construction checklist", "evidence", "proof"],
        "visual_components": ["dfa_capstone.py (defense mode - justify state meanings, start state, a key transition, and accepting states)", "dfa_construction_workbench.py (build/audit modes reused)", "case_file.py"],
        "sandbox_tools": ["toc_dfa_free_build"],
        "assessment": "Constructed a complete, deterministic DFA for an unfamiliar language; audited it without further scaffolding; justified state meanings, start state, a key transition, and accepting states in own words; distinguished passing own tests from a formal guarantee.",
        "misconceptions_targeted": [
            "A machine's correctness depends on the names chosen for its states, not its transition structure.",
            "Passing every test the learner thought to try is the same as a formal guarantee of correctness.",
        ],
    },
)
