"""Arc 4 traceability matrix ("What If There Are Multiple Possibilities?":
NFA and epsilon-NFA).

Course-scoped documentation (per CLAUDE.md S91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place, matching the Arc 6-12 traceability files'
structure exactly. `ARC4_TRACEABILITY` is a tuple of per-mission records;
every `mission_id`, `concepts` entry, and `sandbox_tools` entry named here
is a real, resolvable ID in this course's own mission/concept/sandbox
registries - `stage_modes` for every record below was extracted directly
from the real TOC-4.N.yaml files (never hand-typed from memory), the same
verification discipline used for Arc 6-12 (stabilization-pass Phase 6).

Written retroactively (Arc 4 was implemented before this course adopted
the traceability-file requirement in Arc 6), so this reflects the
ACTUALLY-implemented arc, not a blueprint.
"""

from __future__ import annotations

ARC4_TRACEABILITY = (
    {
        "mission_id": "TOC-4.1",
        "title": "The Machine Doesn't Have to Choose Yet",
        "syllabus_requirement": "Introduce nondeterminism as a genuinely legal situation with more than one destination, and define it precisely (never as randomness).",
        "arc_objective": "Confront deterministic commitment head-on, then let the learner explore a real branching computation tree - including one dying branch and one succeeding branch - before naming nondeterminism.",
        "stage_modes": ["text", "retrieve_determinism", "two_destinations", "name_nondeterministic", "not_random", "computation_tree", "computation_tree", "consolidate", "completion"],
        "concepts": ["nondeterminism", "nfa"],
        "formal_terms": ["nondeterminism", "NFA"],
        "visual_components": ["nfa_foundations.py (two_destinations/name_nondeterministic/not_random/computation_tree modes)"],
        "sandbox_tools": [],
        "assessment": "Observed a genuinely legal two-destination situation; named and defined nondeterminism precisely; explored a real computation tree with both a dying and a succeeding branch; explained why nondeterminism is not randomness.",
        "misconceptions_targeted": [
            "Nondeterminism means the machine picks a transition at random.",
            "A DFA and an NFA differ only in how many states they have.",
        ],
    },
    {
        "mission_id": "TOC-4.2",
        "title": "Keep All the Possibilities",
        "syllabus_requirement": "Establish the active state set as the operational model of NFA execution, including merging and the empty set.",
        "arc_objective": "Move the learner from tracking one current state to tracking a SET of possible current states, showing duplicate merging, a branch quietly disappearing, and the empty active set as a normal, well-defined reject.",
        "stage_modes": ["text", "one_vs_many", "name_active_set", "frontier_update", "duplicate_merge", "branch_no_transition", "empty_active_set", "execute", "consolidate", "completion"],
        "concepts": ["active_state_set", "nfa_acceptance"],
        "formal_terms": ["active state set"],
        "visual_components": ["nfa_synchronized_view.py, nfa_active_sets.py (one_vs_many/name_active_set/frontier_update/duplicate_merge/branch_no_transition/empty_active_set/execute modes)"],
        "sandbox_tools": ["toc_nfa_explorer", "toc_nfa_string_conveyor"],
        "assessment": "Updated the active state set for a full input; explained why duplicate destinations merge into one set entry; explained why one branch's missing transition removes only that branch; interpreted an empty active state set as a normal reject.",
        "misconceptions_targeted": [
            "An NFA is really just a DFA that happens to track more than one state.",
            "A branch losing its transition means the whole machine crashes.",
        ],
    },
    {
        "mission_id": "TOC-4.3",
        "title": "When a Path Is Enough",
        "syllabus_requirement": "Pin down NFA (existential) acceptance precisely, and contrast it directly against DFA acceptance.",
        "arc_objective": "Show that reaching an accepting state before the input ends decides nothing, that one successful path is enough regardless of other failing branches, and that all branches failing means reject.",
        "stage_modes": ["text", "early_accept", "computation_tree", "computation_tree", "computation_tree", "existential_idea", "dfa_vs_nfa_table", "not_random", "completion"],
        "concepts": ["nfa_acceptance", "nondeterminism"],
        "formal_terms": ["existential acceptance"],
        "visual_components": ["nfa_foundations.py, nfa_acceptance.py (early_accept/computation_tree/existential_idea/dfa_vs_nfa_table modes)"],
        "sandbox_tools": ["toc_nfa_computation_tree"],
        "assessment": "Confirmed that reaching an accepting state mid-input decides nothing yet; confirmed one complete accepting path suffices even with other failing branches; confirmed all-branches-failing means reject; stated the existential acceptance rule precisely.",
        "misconceptions_targeted": [
            "An NFA needs every branch to reach acceptance.",
            "Touching an accepting state at any point during execution is sufficient for acceptance.",
        ],
    },
    {
        "mission_id": "TOC-4.4",
        "title": "Move Without Reading",
        "syllabus_requirement": "Introduce epsilon-transitions and build up epsilon-closure, including through a cycle.",
        "arc_objective": "Recall ε as the empty string from Arc 1, then show a transition that changes state without consuming input, building epsilon-closure from a single hop to a full, cycle-safe expansion.",
        "stage_modes": ["text", "retrieve_epsilon", "epsilon_transition_intro", "input_cursor_unchanged", "not_alphabet_symbol", "zero_or_more", "name_closure", "epsilon_cycle_demo", "closure_of_set", "execute", "completion"],
        "concepts": ["epsilon_transition", "epsilon_closure"],
        "formal_terms": ["epsilon-transition", "epsilon-closure"],
        "visual_components": ["nfa_synchronized_view.py, nfa_epsilon.py (epsilon_transition_intro/input_cursor_unchanged/not_alphabet_symbol/zero_or_more/name_closure/epsilon_cycle_demo/closure_of_set modes)"],
        "sandbox_tools": ["toc_nfa_epsilon_closure_explorer"],
        "assessment": "Confirmed the input cursor never moves on an epsilon-transition; confirmed epsilon is not itself an alphabet symbol; computed epsilon-closure of a single state and of a whole set, including through a cycle; executed a complete closure-consume-closure step.",
        "misconceptions_targeted": [
            "An epsilon-transition consumes the empty string as if it were a real symbol.",
            "Epsilon-closure of a cyclic set of states never terminates.",
        ],
    },
    {
        "mission_id": "TOC-4.5",
        "title": "Build a Nondeterministic Machine",
        "syllabus_requirement": "Have the learner construct NFAs themselves at decreasing levels of guidance, including epsilon-forking, then debug a missing guess-branch.",
        "arc_objective": "Build three NFAs with decreasing scaffolding - the classic 'search, then guess' technique, then a machine with a missing guess-branch to diagnose and repair.",
        "stage_modes": ["text", "build", "build", "build", "audit", "debugger", "choice", "text", "completion"],
        "concepts": ["nfa", "epsilon_nfa", "nondeterminism"],
        "formal_terms": ["guess-branch", "epsilon-forking"],
        "visual_components": ["nfa_construction_workbench.py (build/audit/debugger modes)"],
        "sandbox_tools": ["toc_nfa_free_build", "toc_nfa_debugger_practice"],
        "assessment": "Constructed a complete NFA using the search-then-guess technique; constructed an NFA with given states but own transitions; constructed an NFA entirely from own state names, deciding when epsilon-forking helps; diagnosed and repaired a missing guess-branch.",
        "misconceptions_targeted": [
            "Every NFA needs an epsilon-transition somewhere to be genuinely nondeterministic.",
            "A missing guess-branch is the same class of bug as a missing DFA transition (it is not - one branch simply never gets attempted, not a crash).",
        ],
    },
    {
        "mission_id": "TOC-4.6",
        "title": "Think in Sets of States",
        "syllabus_requirement": "Synthesize NFA and epsilon-NFA execution into one coherent model, closing Arc 4's capstone with an independent construction and defense.",
        "arc_objective": "Walk one input symbol's full closure-consume-closure cycle explicitly, then have the learner build, audit, and defend a complete NFA for an unfamiliar language, justifying every nondeterministic and epsilon choice made.",
        "stage_modes": ["text", "full_cycle_walkthrough", "position_contrast", "execute", "final_acceptance", "synthesis", "text", "build", "audit", "defense", None, "question", "choice", "text", "completion"],
        "concepts": ["active_state_set", "epsilon_nfa", "nfa_acceptance"],
        "formal_terms": ["closure-consume-closure cycle", "final acceptance rule"],
        "visual_components": ["nfa_capstone.py (full_cycle_walkthrough/position_contrast/final_acceptance/synthesis/defense modes)", "nfa_construction_workbench.py, nfa_synthesis.py, nfa_synchronized_view.py (reused)", "case_file.py"],
        "sandbox_tools": ["toc_nfa_free_build"],
        "assessment": "Walked a full closure-consume-closure cycle explicitly; contrasted how symbol and epsilon transitions affect input position; executed a complete epsilon-NFA run start to finish; constructed a complete NFA for an unfamiliar language independently and justified every design choice.",
        "misconceptions_targeted": [
            "Symbol transitions and epsilon-transitions affect the input position the same way.",
            "Justifying a finished machine is optional once it passes its own tests.",
        ],
    },
)
