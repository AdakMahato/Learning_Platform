"""Arc 2 traceability matrix ("Remembering Just Enough": Finite-State
Machines).

Course-scoped documentation (per CLAUDE.md S91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place, matching the Arc 6-12 traceability files'
structure exactly. `ARC2_TRACEABILITY` is a tuple of per-mission records;
every `mission_id`, `concepts` entry, and `sandbox_tools` entry named here
is a real, resolvable ID in this course's own mission/concept/sandbox
registries - `stage_modes` for every record below was extracted directly
from the real TOC-2.N.yaml files (never hand-typed from memory), the same
verification discipline used for Arc 6-12 (stabilization-pass Phase 6).

Written retroactively (Arc 2 was implemented before this course adopted
the traceability-file requirement in Arc 6), so this reflects the
ACTUALLY-implemented arc, not a blueprint.
"""

from __future__ import annotations

ARC2_TRACEABILITY = (
    {
        "mission_id": "TOC-2.1",
        "title": "The String Starts Arriving",
        "syllabus_requirement": "Motivate finite-state machines by making input arrive sequentially, one symbol at a time, rather than as a complete string.",
        "arc_objective": "Revisit Arc 1's even-1s case under a sequential-arrival constraint, and let a 'remember everything' machine visibly run into a memory-growth problem before any fix is offered.",
        "stage_modes": ["text", "arrival", "naive_memory", "choice", "completion"],
        "concepts": ["sequential_input", "language", "membership"],
        "formal_terms": ["sequential input", "naive (unbounded) memory"],
        "visual_components": ["sequential_input.py (arrival/naive_memory modes - symbols arriving one at a time; naive memory growing in lockstep)"],
        "sandbox_tools": [],
        "assessment": "Observed naive memory grow with input length and identified this as a genuine problem to be solved, not merely described.",
        "misconceptions_targeted": [
            "A machine processing sequential input can just look at the complete string once it has all arrived.",
        ],
    },
    {
        "mission_id": "TOC-2.2",
        "title": "What Can We Forget?",
        "syllabus_requirement": "Introduce the state as a named memory situation, and connect it to Arc 1's epsilon as the starting point of any history.",
        "arc_objective": "Show that two DIFFERENT histories can require the SAME relevant memory, motivating a state as a compression of history rather than history itself.",
        "stage_modes": ["history_compare", "state_intro", "memory_cards", "initial_state", "state_update", "choice", "completion"],
        "concepts": ["state", "transition", "empty_string", "hypothesis"],
        "formal_terms": ["state", "transition", "initial state"],
        "visual_components": ["memory_cards.py (history_compare/state_intro/memory_cards/initial_state/state_update modes - step through symbol-by-symbol state updates)"],
        "sandbox_tools": [],
        "assessment": "Discovered that different histories can share one memory situation; predicted state updates including updates that leave the state unchanged; connected ε to the machine's own starting state.",
        "misconceptions_targeted": [
            "A state must record which specific history led to it.",
            "The current state is a compact summary of relevant history, not the full input prefix read so far.",
        ],
    },
    {
        "mission_id": "TOC-2.3",
        "title": "Build the Memory",
        "syllabus_requirement": "Develop the idea of a finite, fixed memory budget through a divisibility-style case, and confront both over- and under-compression.",
        "arc_objective": "Let the learner discover remainder-based memory themselves (without modulo notation up front), then deliberately experience a memory design that is too generous and one that is too stingy.",
        "stage_modes": ["text", "discover_case", "memory_cards", "memory_budget", "memory_budget", "finite_growth", "over_compression", "under_compression", "one_state_many_histories", "choice", "completion"],
        "concepts": ["state", "finite_infinite_language", "counterexample"],
        "formal_terms": ["finite-state memory", "memory budget"],
        "visual_components": ["memory_design_workbench.py (discover_case/memory_budget/over_compression/under_compression/one_state_many_histories modes)", "memory_cards.py (memory_cards mode)"],
        "sandbox_tools": [],
        "assessment": "Discovered a remainder-based memory design without being given modulo notation first; reasoned about a fixed memory budget's sufficiency; experienced both a safe over-compression and a broken under-compression firsthand.",
        "misconceptions_targeted": [
            "Finite-state means the input must be short.",
            "Finite-state specifically means exactly two states.",
            "Merging two histories into one state is always safe as long as memory is saved.",
        ],
    },
    {
        "mission_id": "TOC-2.4",
        "title": "Can the Future Tell Them Apart?",
        "syllabus_requirement": "Build the intuition behind state sufficiency: a memory summary is sufficient when it gives everything needed for every possible continuation.",
        "arc_objective": "Let the learner test whether some future continuation exposes a difference between two histories - on both a pair that cannot be separated and a pair that can - then discover a state can summarize more than one relevant fact.",
        "stage_modes": ["tester", "tester", "sufficiency", "combined_memory", "memory_cards", "choice", "completion"],
        "concepts": ["state_sufficiency", "evidence_vs_proof", "subset"],
        "formal_terms": ["state sufficiency", "evidence", "proof"],
        "visual_components": [
            "future_distinction_tester.py (tester/sufficiency/combined_memory modes - fixed mission-authored history pairs and continuation lists)",
            "future_distinction_lab.py (stabilization-pass Sandbox addition - the same continuation_distinguishes engine, but with the target language, both histories, and every continuation chosen by the learner, plus a bounded automatic search for a distinguishing continuation)",
            "memory_cards.py (step through the combined-memory case)",
        ],
        "sandbox_tools": ["toc_future_distinction_lab"],
        "assessment": "Tested future continuations against a history pair that could share memory and one that could not; defined state sufficiency precisely; discovered a state can combine more than one relevant fact.",
        "misconceptions_targeted": [
            "Surviving several continuations without finding a separator proves two histories can safely share a state.",
            "A state can only ever track one relevant fact at a time.",
        ],
    },
    {
        "mission_id": "TOC-2.5",
        "title": "Remember Just Enough",
        "syllabus_requirement": "Formalize transition, execution, start state, and accepting state, and define the finite-state machine, closing Arc 2's capstone.",
        "arc_objective": "Have the learner independently design memory for an unfamiliar language, deliberately try to break it, then formalize every piece into the finite-state-machine definition before bridging into Arc 3's deterministic formalization.",
        "stage_modes": ["text", "workbench", "state_meaning_check", "consolidation", "fsm_definition", "light_formalization", "graph_preview", None, "bridge", "question", "completion"],
        "concepts": ["finite_state_machine", "state", "transition", "hypothesis", "counterexample", "evidence_vs_proof"],
        "formal_terms": ["finite-state machine", "transition", "start state", "accepting state"],
        "visual_components": ["memory_capstone.py (workbench/state_meaning_check/fsm_definition/light_formalization/graph_preview modes - independent memory design + formal definitions)", "case_file.py (the closing Case File entry)"],
        "sandbox_tools": [],
        "assessment": "Independently designed a semantic memory representation for an unfamiliar language; deliberately attempted to break and, where needed, repaired it; stated the formal definitions of transition, execution, start state, and accepting state; correctly explained what 'finite' does and does not mean.",
        "misconceptions_targeted": [
            "A finite-state machine must have very few states to count as 'finite'.",
            "Formalizing a memory design changes what it means, rather than just naming what was already there.",
        ],
    },
)
