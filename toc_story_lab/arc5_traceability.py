"""Arc 5 traceability matrix ("One Rule, Many Views": Regular Expressions,
Regular Grammars, Moore and Mealy Machines).

Course-scoped documentation (per CLAUDE.md S91), not generic platform
code - read by nothing at runtime, imported by nothing else. Its only
job is to make the mapping

    syllabus requirement -> arc objective -> mission -> stage(s)
        -> concept -> formal term -> visual component -> assessment
        -> misconception targeted

auditable in one place, matching the Arc 6-12 traceability files'
structure exactly. `ARC5_TRACEABILITY` is a tuple of per-mission records;
every `mission_id`, `concepts` entry, and `sandbox_tools` entry named here
is a real, resolvable ID in this course's own mission/concept/sandbox
registries - `stage_modes` for every record below was extracted directly
from the real TOC-5.N.yaml files (never hand-typed from memory), the same
verification discipline used for Arc 6-12 (stabilization-pass Phase 6).

Written retroactively (Arc 5 was implemented before this course adopted
the traceability-file requirement in Arc 6), so this reflects the
ACTUALLY-implemented arc, not a blueprint.
"""

from __future__ import annotations

ARC5_TRACEABILITY = (
    {
        "mission_id": "TOC-5.1",
        "title": "A Language in Symbols",
        "syllabus_requirement": "Introduce regular expressions built up from literals, alternation, concatenation, and Kleene star.",
        "arc_objective": "Build a regex piece by piece so each operator's meaning is discovered, not asserted - including that star means zero or more repetitions and always includes epsilon.",
        "stage_modes": ["text", "literal", "alternation", "concatenation", "star", "epsilon_zero_reps", "language_description", "choice", "completion"],
        "concepts": ["regular_expression", "kleene_star"],
        "formal_terms": ["literal", "alternation (|)", "concatenation", "Kleene star (*)"],
        "visual_components": ["regex_workbench.py (literal/alternation/concatenation/star/epsilon_zero_reps/language_description modes)"],
        "sandbox_tools": [],
        "assessment": "Explained a literal-symbol regex, alternation, and concatenation; confirmed star means zero or more repetitions and includes ε; interpreted a regex as denoting a language.",
        "misconceptions_targeted": [
            "Kleene star requires at least one repetition.",
            "A regex is a description of individual strings rather than a whole language.",
        ],
    },
    {
        "mission_id": "TOC-5.2",
        "title": "Read the Pattern",
        "syllabus_requirement": "Establish regex precedence and grouping via a real graphical syntax tree, and generate bounded (never claimed complete) samples.",
        "arc_objective": "Settle what a regex actually means through precedence, grouping, and a real syntax tree - never through memorized rules alone - and test strings with structural explanations for failures.",
        "stage_modes": ["text", "precedence", "precedence", "syntax_tree", "tester", "sampling", "construction", "question", "completion"],
        "concepts": ["regular_expression", "regex_precedence"],
        "formal_terms": ["precedence", "syntax tree"],
        "visual_components": ["regex_workbench.py (precedence/syntax_tree/tester/sampling/construction modes)"],
        "sandbox_tools": ["toc_regex_construction_sandbox", "toc_regex_syntax_tree_sandbox", "toc_regex_tester_sandbox", "toc_regex_sampler_sandbox"],
        "assessment": "Interpreted regex precedence and grouping using parentheses; read a real syntax tree's structure; tested strings against a regex with structural failure explanations; generated a bounded, honestly-labeled sample of a regex's language.",
        "misconceptions_targeted": [
            "Regex meaning must be memorized rather than read off a structural parse.",
            "A bounded sample of a regex's language is a complete listing of it.",
        ],
    },
    {
        "mission_id": "TOC-5.3",
        "title": "Describe It As Rules",
        "syllabus_requirement": "Introduce regular grammars: terminals, nonterminals, productions, start symbol, and derivation.",
        "arc_objective": "Shift from describing valid strings as a pattern to describing how they are GENERATED, executing derivations step by step and checking the right-linear form this course requires.",
        "stage_modes": ["text", "intro", "terminology", "derivation_tree", "text", "regular_form_check", "choice", "completion"],
        "concepts": ["regular_grammar", "derivation"],
        "formal_terms": ["terminal", "nonterminal", "production", "start symbol", "derivation", "right-linear form"],
        "visual_components": ["grammar_workbench.py (intro/terminology/derivation_tree/regular_form_check modes)"],
        "sandbox_tools": ["toc_grammar_generation_sandbox", "toc_grammar_derivation_tree_sandbox"],
        "assessment": "Distinguished terminal, nonterminal, production, start symbol, and derivation; executed derivations step by step; identified whether a production fits this course's right-linear regular-grammar form.",
        "misconceptions_targeted": [
            "A grammar reads the input the way an automaton does.",
            "Any grammar that generates a regular language is automatically in right-linear form.",
        ],
    },
    {
        "mission_id": "TOC-5.4",
        "title": "Generate the Language",
        "syllabus_requirement": "Execute a complete generation conveyor, validate right-linear form, sample bounded output, and construct a grammar.",
        "arc_objective": "Confirm a grammar generates exactly the intended strings via a real generation conveyor from start symbol to final string, then have the learner build a grammar themselves.",
        "stage_modes": ["text", "generation_conveyor", "regular_form_check", "bounded_sample", "grammar_vs_regex", "construction", "question", "completion"],
        "concepts": ["regular_grammar", "derivation"],
        "formal_terms": ["generation conveyor", "bounded sample"],
        "visual_components": ["grammar_workbench.py (generation_conveyor/regular_form_check/bounded_sample/grammar_vs_regex/construction modes)"],
        "sandbox_tools": ["toc_grammar_validator_sandbox", "toc_grammar_free_build"],
        "assessment": "Executed a complete generation conveyor from start symbol to final string; validated whether productions fit the regular-grammar form; generated a bounded, honestly-marked sample; constructed a simple regular grammar from a language description.",
        "misconceptions_targeted": [
            "A regular grammar and an equivalent regex are the same syntactic object, not merely equivalent in the language they describe.",
        ],
    },
    {
        "mission_id": "TOC-5.5",
        "title": "When the Machine Produces an Answer",
        "syllabus_requirement": "Introduce the Moore machine: output alphabet, state-output function, and the initial output that exists before any input is read.",
        "arc_objective": "Show a finite-state machine that produces OUTPUT rather than only accepting or rejecting, and make the initial state's pre-input output an explicit, examined moment.",
        "stage_modes": ["text", "moore_explore", "moore_execute", "moore_timing", "moore_execute", "choice", "text", "completion"],
        "concepts": ["moore_machine", "state_output"],
        "formal_terms": ["output alphabet", "state-output function"],
        "visual_components": ["transducer_view.py (moore_explore/moore_execute/moore_timing modes)"],
        "sandbox_tools": ["toc_moore_explorer", "toc_moore_runner"],
        "assessment": "Explained the Moore machine's output alphabet and state-output function; executed a Moore machine and produced its output trace; explained why the initial state already has an output before any input is read.",
        "misconceptions_targeted": [
            "A Moore machine's output only begins once the first input symbol is read.",
        ],
    },
    {
        "mission_id": "TOC-5.6",
        "title": "Put the Output on the Move",
        "syllabus_requirement": "Introduce the Mealy machine's transition-output function, contrast its timing against Moore, and perform Moore <-> Mealy conversions.",
        "arc_objective": "Move output from the state to the transition, contrast Mealy's timing directly against Moore's, and perform small conversions including state splitting.",
        "stage_modes": ["text", "mealy_explore", "mealy_execute", "moore_vs_mealy", "choice", "moore_to_mealy", "mealy_to_moore", "question", "text", "completion"],
        "concepts": ["mealy_machine", "transition_output"],
        "formal_terms": ["transition-output function"],
        "visual_components": ["transducer_view.py, transducer_conversion_workbench.py (mealy_explore/mealy_execute/moore_vs_mealy/moore_to_mealy/mealy_to_moore modes)"],
        "sandbox_tools": ["toc_mealy_explorer", "toc_mealy_runner", "toc_moore_vs_mealy_sandbox", "toc_moore_to_mealy_sandbox", "toc_mealy_to_moore_sandbox"],
        "assessment": "Explained the Mealy machine's transition-output function; executed a Mealy machine and produced its output trace; explained why no Mealy output exists before the first input symbol; performed Moore -> Mealy and Mealy -> Moore conversions including state splitting.",
        "misconceptions_targeted": [
            "Moore and Mealy machines produce output at the same point in execution.",
            "Converting between Moore and Mealy never requires adding or splitting states.",
        ],
    },
    {
        "mission_id": "TOC-5.7",
        "title": "One Rule, Many Views",
        "syllabus_requirement": "Synthesize regex, regular grammar, DFA/NFA, Moore, and Mealy as multiple faces of the same regular language, closing Arc 5's capstone.",
        "arc_objective": "Show what each representation makes easy to see and what stays invariant across all of them, then have the learner independently construct every representation for an unfamiliar language.",
        "stage_modes": ["text", "representation_map", "integrated_example", "integrated_example", "choice_task", "limits", "synthesis", "text", None, None, None, None, None, None, None, None, "question", "choice", "text", "completion"],
        "concepts": ["representation", "regular_expression", "regular_grammar"],
        "formal_terms": ["representation", "equivalent representations"],
        "visual_components": ["arc5_capstone.py (representation_map/integrated_example/choice_task/limits/synthesis modes)", "representation_synthesis.py (reused)", "case_file.py"],
        "sandbox_tools": ["toc_representation_map_sandbox", "toc_representation_choice_sandbox"],
        "assessment": "Explained what each representation makes easy to see; distinguished language-representations from output-producing machines; reasoned about which representation best fits a stated modeling goal; independently constructed a regex, a regular grammar, and a related output machine for an unfamiliar language.",
        "misconceptions_targeted": [
            "One representation (e.g. the automaton) is the 'real' language and the others are merely derived from it.",
            "A Moore or Mealy machine is just another way to write a regular expression, rather than a distinct output-producing model built on the same regular-language core.",
        ],
    },
)
