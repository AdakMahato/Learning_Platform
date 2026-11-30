"""Arc 7 traceability matrix ("When Memory Runs Out").

Course-scoped documentation (per CLAUDE.md §91 / spec §32), not generic
platform code - read by nothing at runtime, imported by nothing else. Its
only job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place. `ARC7_TRACEABILITY` is a tuple of per-mission
records; every `mission_id`, `concepts` entry, and `sandbox_tools` entry
named here is a real, resolvable ID in this course's own mission/concept/
sandbox registries.
"""

from __future__ import annotations

ARC7_TRACEABILITY = (
    {
        "mission_id": "TOC-7.1",
        "title": "The Machine That Keeps Forgetting",
        "syllabus_requirement": (
            "Revisit Arc 2's 'state = compact summary of the past' on a language (equal counts of 0s and "
            "1s) whose relevant summary keeps growing without bound."
        ),
        "arc_objective": "Establish the central causal chain (history -> required future behavior -> can it be compressed? -> collision -> separator) through direct experimentation, before any formal statement.",
        "stage_modes": [
            "intro_and_growth", "small_budget_fail", "saturation_bucket", "state_summary_reveal",
            "create_collision", "find_separator_stage", "try_cleverer_summary", "record_hypothesis",
            "formal_synthesis_bridge", "completion",
        ],
        "concepts": ["history", "state_summary", "state_collision", "separating_suffix"],
        "formal_terms": ["history", "state summary", "collision", "separating suffix"],
        "visual_components": ["memory_collision_lab.py (running-difference trace, bucket table, collision comparison)"],
        "sandbox_tools": ["toc_memory_collision_sandbox", "toc_cleverer_summary_sandbox"],
        "assessment": "Structured classification of required information, a genuine collision construction, a real separator search, and a recorded (never-proved) hypothesis.",
        "misconceptions_targeted": [
            "A machine has to remember the whole history.",
            "A collision alone proves impossibility (first exposure - fully addressed in 7.2/7.5).",
        ],
    },
    {
        "mission_id": "TOC-7.2",
        "title": "More States, Same Problem",
        "syllabus_requirement": "Directly kill the 'just add more states' misconception via escalating finite budgets and the pigeonhole principle.",
        "arc_objective": "Show that more states can postpone a collision but not eliminate it when arbitrarily many histories need distinct treatment; contrast with a genuinely finite-memory language (count mod 3).",
        "stage_modes": [
            "budget_4_and_8", "budget_16", "state_budget_challenge", "collision_visualization",
            "collision_proves_failure_check", "run_separator_search", "compare_finite_example",
            "compare_exact_vs_modulo", "vocabulary_intro", "mission_synthesis_bridge", "completion",
        ],
        "concepts": ["finite_state_set", "pigeonhole_principle", "state_collision", "finite_compression"],
        "formal_terms": ["finite summary", "distinguishable histories", "separating suffix", "memory requirement"],
        "visual_components": ["memory_budget_stress.py (pigeonhole table, N+1-history generator)"],
        "sandbox_tools": ["toc_state_budget_sandbox", "toc_pigeonhole_sandbox"],
        "assessment": "The State-Budget Challenge (learner-entered N, real N+1 history generation), a structured collision-proves-failure check, and an exact-vs-modulo classification.",
        "misconceptions_targeted": [
            "I tried enough states, so no DFA can work.",
            "A collision alone proves impossibility.",
            "Modulo counting cannot be done with finite memory.",
            "More states always eventually solve the problem.",
        ],
    },
    {
        "mission_id": "TOC-7.3",
        "title": "What Must a State Remember?",
        "syllabus_requirement": "The conceptual center: what exactly makes two histories require different states, formalized via the Future Behavior Matrix and a bounded witness/separator finder.",
        "arc_objective": "Build and read the Future Behavior Matrix, use find_separator without over-claiming equivalence, and assemble the full collision-to-contradiction causal chain.",
        "stage_modes": [
            "same_state_and_examples", "future_behavior_profile", "compare_profiles", "witness_finder",
            "choose_separator", "no_short_witness", "pigeonhole_pressure", "collision_separator_sequence",
            "reverse_engineer_memory", "classify_compressible", "formal_synthesis_bridge", "completion",
        ],
        "concepts": ["future_behavior", "distinguishable_histories", "indistinguishable_histories", "separating_suffix"],
        "formal_terms": ["future behavior", "distinguishable histories", "witness", "contradiction"],
        "visual_components": ["future_behavior_explorer.py (Future Behavior Matrix, witness finder)"],
        "sandbox_tools": ["toc_future_behavior_matrix_sandbox", "toc_witness_finder_sandbox"],
        "assessment": "Building a real Future Behavior Matrix for a learner-chosen pair, correctly identifying a separating suffix, and ordering the contradiction chain via four position-labeled selections (never a free-order multiselect).",
        "misconceptions_targeted": [
            "If no short suffix distinguishes two prefixes, they are equivalent.",
            "A machine has to remember the whole history.",
        ],
    },
    {
        "mission_id": "TOC-7.4",
        "title": "Find the Information That Cannot Be Compressed",
        "syllabus_requirement": "Prevent overgeneralization: some information compresses into finite states (modulo, threshold), other information resists it (exact counts, exact matching, mirroring, nesting depth).",
        "arc_objective": "Contrast counting, matching, mirroring, and nesting cases against modulo and threshold compression that genuinely work; design and test a real compression scheme end-to-end.",
        "stage_modes": [
            "counting_case_and_dependency", "matching_case", "palindrome_case", "nesting_case",
            "finite_counter_comparison", "modulo_compression", "threshold_compression",
            "compression_design_studio", "language_diagnosis", "case_file_update", "completion",
        ],
        "concepts": ["finite_compression", "unbounded_distinction_requirement"],
        "formal_terms": ["finite compression", "modulo compression", "threshold compression", "unbounded distinction requirement"],
        "visual_components": ["compression_attack_lab.py (compression design studio, modulo/threshold tables)"],
        "sandbox_tools": ["toc_compression_studio_sandbox", "toc_language_diagnosis_sandbox"],
        "assessment": "Structured classification across 4+ languages, a genuine compression-design-and-attack cycle, and a real Case File update recording required information / scheme / confidence / what remains unproved.",
        "misconceptions_targeted": [
            "Any unbounded quantity makes a language non-regular.",
            "Unbounded exact count and unbounded input length are automatically the same kind of problem.",
            "Modulo counting cannot be done with finite memory.",
        ],
    },
    {
        "mission_id": "TOC-7.5",
        "title": "The Finite-Memory Wall",
        "syllabus_requirement": "Turn the collision idea into a machine-independent candidate impossibility argument, without teaching the Pumping Lemma or Myhill-Nerode.",
        "arc_objective": "Construct a genuine contradiction, distinguish 'this machine fails' from 'every finite machine fails,' parameterize by an arbitrary N, and name the result honestly as a candidate impossibility argument.",
        "stage_modes": [
            "pigeonhole_and_why_not_enough", "select_collision_pair", "construct_contradiction",
            "particular_vs_every", "parameterize_by_n", "proof_skeleton", "remove_particular_machine",
            "classify_evidence_strength", "evidence_vs_proof", "candidate_impossibility_phrase",
            "formal_synthesis_bridge", "completion",
        ],
        "concepts": ["pigeonhole_principle", "contradiction", "arbitrary_finite_machine", "candidate_impossibility_argument", "evidence", "proof"],
        "formal_terms": ["pigeonhole reasoning", "contradiction", "arbitrary finite machine", "candidate impossibility argument", "evidence", "proof"],
        "visual_components": ["finite_memory_wall.py (contradiction chain assembly, proof skeleton assembly)"],
        "sandbox_tools": ["toc_contradiction_sandbox", "toc_proof_skeleton_sandbox"],
        "assessment": "Structured chain-assembly (position-labeled selects, never free text), an evidence-strength classification exercise, and an explicit evidence-vs-proof checkpoint.",
        "misconceptions_targeted": [
            "A collision alone proves impossibility.",
            "The argument only applies to the particular DFA shown.",
            "Testing enough strings is a proof.",
            "Every failed compression proves the language is impossible.",
        ],
    },
    {
        "mission_id": "TOC-7.6",
        "title": "Diagnose the Boundary",
        "syllabus_requirement": "Capstone: diagnose whether an unfamiliar language fits inside finite memory and defend exactly where the pressure occurs - transfer, not vocabulary recall.",
        "arc_objective": "Apply the entire Arc 7 reasoning chain (hypothesis -> required information -> compression -> collision -> separator -> machine-independent scaling -> evidence vs proof -> verdict) to a fresh, deliberately deceptive language (looks unbounded via 'multiple of 3,' is actually finite-memory-friendly).",
        "stage_modes": [
            "introduce_and_hypothesis", "identify_information", "design_compression",
            "generate_histories_search", "analyze_collision", "find_separator", "scale_argument",
            "evidence_vs_proof_checkpoint", "case_file_defense", "completion",
        ],
        "concepts": ["arbitrary_finite_machine", "evidence", "proof", "candidate_impossibility_argument"],
        "formal_terms": ["machine-independent reasoning", "evidence vs proof", "finite-memory diagnosis"],
        "visual_components": ["boundary_diagnosis_capstone.py (all prior Arc 7 machinery reused end-to-end on a fresh language)"],
        "sandbox_tools": [],
        "assessment": (
            "A fully structured Case File Defense (6 non-free-text reasoning questions plus a final verdict "
            "selectbox) - the single most important gate in the arc, deliberately NOT a free-text field."
        ),
        "misconceptions_targeted": [
            "Any unbounded quantity makes a language non-regular (the capstone's 'multiple of 3' trap).",
            "The argument only applies to the particular DFA shown.",
        ],
    },
)


def summarize() -> str:
    """A short human-readable audit view - not used at runtime, only for
    manual review."""
    lines = []
    for mmap in ARC7_TRACEABILITY:
        lines.append(f"{mmap['mission_id']} - {mmap['title']}")
        lines.append(f"  objective: {mmap['arc_objective']}")
        lines.append(f"  concepts:  {', '.join(mmap['concepts'])}")
        lines.append(f"  misconceptions: {len(mmap['misconceptions_targeted'])}")
    return "\n".join(lines)
