"""Compiler Construction Arc 0's domain models: pure data and pure
functions, no Streamlit. Every rendering component in this package reads
from here rather than inventing its own copy of "what a compiler phase
is" or "what counts as a valid bootstrapping edge" - this is the single
source of truth the tests in cc_model_tests.py check independently.

Designed to be extended by later arcs (each model below documents where
a later arc is expected to deepen it) without needing today's shapes to
change - see CLAUDE.md-equivalent guidance in this course's own design
prompt, Part 48-49.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# ForgeLang v0 example programs (Part 5) - deliberately tiny, fixed, and
# reused across missions so the learner sees the SAME program transform
# through every lens (source inspection, compile/interpret trace, phase
# pipeline, architecture, forge map).
# ---------------------------------------------------------------------------

PRIMARY_EXAMPLE = "int x = 4;\nint y = 7;\nprint(x + y);"
SECONDARY_EXAMPLE = "int result = 3 + 4 * 2;"
THIRD_EXAMPLE = "int value = 10;\nprint(value);"

# Tokens of the primary example, in source order, each with the surface
# text and a plain-language role - used by the Source Inspection stage's
# "select a token" interaction (Stage 0.1.2). This is NOT lexical analysis
# (Arc 0 must not teach lexing mechanics) - it only establishes that the
# text contains distinguishable structured pieces.
PRIMARY_EXAMPLE_TOKENS: tuple[dict[str, str], ...] = (
    {"text": "int", "role": "type keyword"},
    {"text": "x", "role": "identifier (a name the program introduces)"},
    {"text": "=", "role": "assignment"},
    {"text": "4", "role": "integer literal"},
    {"text": ";", "role": "statement end"},
    {"text": "int", "role": "type keyword"},
    {"text": "y", "role": "identifier (a name the program introduces)"},
    {"text": "=", "role": "assignment"},
    {"text": "7", "role": "integer literal"},
    {"text": ";", "role": "statement end"},
    {"text": "print", "role": "built-in operation"},
    {"text": "(", "role": "grouping"},
    {"text": "x", "role": "identifier (refers back to x)"},
    {"text": "+", "role": "arithmetic operator"},
    {"text": "y", "role": "identifier (refers back to y)"},
    {"text": ")", "role": "grouping"},
    {"text": ";", "role": "statement end"},
)

# Three simplified, explicitly-labeled-as-educational representations of
# the primary example (Stage 0.1.3). None of these claims to be what a
# real compiler literally emits - the stage must present them as
# simplified teaching artifacts, not ground truth.
REPRESENTATION_A_TOKEN_STREAM = (
    "INT  x  ASSIGN  INT_LITERAL(4)  SEMI\n"
    "INT  y  ASSIGN  INT_LITERAL(7)  SEMI\n"
    "PRINT  LPAREN  x  PLUS  y  RPAREN  SEMI"
)
REPRESENTATION_B_THREE_ADDRESS = (
    "x = 4\n"
    "y = 7\n"
    "t1 = x + y\n"
    "print t1"
)
REPRESENTATION_C_TARGET_ORIENTED = (
    "LOAD  #4   -> x\n"
    "LOAD  #7   -> y\n"
    "ADD   x, y -> t1\n"
    "PRINT t1"
)


# ---------------------------------------------------------------------------
# Compiler phase pipeline model (Missions 0.3, 0.4, 0.6; Sandbox: Compiler
# Pipeline Explorer). A later arc extends each phase's "detail" field with
# a real implementation; this model must not be replaced, only deepened.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Phase:
    id: str
    name: str
    input: str
    output: str
    responsibility: str
    example: str
    provides: tuple[str, ...]   # information this phase makes available downstream
    requires: tuple[str, ...]   # information this phase needs from upstream
    end: str                    # "front" | "middle" | "back"
    activity: str               # "analysis" | "synthesis" | "both"


PIPELINE: tuple[Phase, ...] = (
    Phase(
        id="lexical", name="Lexical Analysis",
        input="raw source characters", output="a stream of tokens",
        responsibility="Group characters into meaningful units (numbers, names, symbols) and discard whitespace.",
        example="The characters `p r i n t` become one PRINT token; `4` becomes one INT_LITERAL token.",
        provides=("tokens",), requires=("characters",),
        end="front", activity="analysis",
    ),
    Phase(
        id="syntax", name="Syntax Analysis",
        input="a stream of tokens", output="a structural representation",
        responsibility="Determine how tokens are organized into statements and expressions.",
        example="Recognize that `x + y` is an addition expression, and that it is the argument to `print(...)`.",
        provides=("structure",), requires=("tokens",),
        end="front", activity="analysis",
    ),
    Phase(
        id="semantic", name="Semantic Analysis",
        input="a structural representation", output="semantically-checked structure",
        responsibility="Determine what the program means: is every name declared, do the operations make sense.",
        example="Confirm `x` and `y` were both declared as `int` before `x + y` is allowed.",
        provides=("semantic_info",), requires=("structure",),
        end="front", activity="analysis",
    ),
    Phase(
        id="ir", name="Intermediate Code Generation",
        input="semantically-checked structure", output="an intermediate representation (IR)",
        responsibility="Translate into a simpler, more uniform internal representation that is not tied to any one target.",
        example="`x + y` becomes `t1 = x + y`, a three-address-style instruction.",
        provides=("ir",), requires=("semantic_info",),
        end="middle", activity="synthesis",
    ),
    Phase(
        id="optimization", name="Code Optimization",
        input="an intermediate representation", output="an improved intermediate representation",
        responsibility="Improve the IR without changing what the program computes.",
        example="If `t1` is only ever used once, some compilers can avoid storing it at all.",
        provides=("optimized_ir",), requires=("ir",),
        end="middle", activity="synthesis",
    ),
    Phase(
        id="codegen", name="Code Generation",
        input="an (optionally optimized) intermediate representation", output="target-oriented instructions",
        responsibility="Produce instructions for a specific target, including real decisions about registers and instructions.",
        example="`t1 = x + y` becomes `LOAD x; ADD y; STORE t1` for a particular target machine.",
        provides=("target_code",), requires=("optimized_ir", "ir"),
        end="back", activity="synthesis",
    ),
)

PHASE_BY_ID: dict[str, Phase] = {p.id: p for p in PIPELINE}
PHASE_ORDER: tuple[str, ...] = tuple(p.id for p in PIPELINE)

# The Information Ladder (Stage 0.3.5): representation names, one level
# per rung, deliberately coarser-grained than PIPELINE's 6 phases (it
# groups semantic+ir together as "semantic information" vs "intermediate
# representation" already separated) - matches Part 9's literal ladder.
INFORMATION_LADDER: tuple[dict[str, str], ...] = (
    {"id": "characters", "label": "Raw Characters",
     "unlocked_by": "Nothing yet - just the source text.",
     "helps_with": "Nothing on its own - characters alone don't reveal structure."},
    {"id": "tokens", "label": "Tokens",
     "unlocked_by": "Lexical Analysis groups characters into meaningful units.",
     "helps_with": "Knowing where one meaningful unit ends and the next begins."},
    {"id": "structure", "label": "Structure",
     "unlocked_by": "Syntax Analysis organizes tokens into statements and expressions.",
     "helps_with": "Knowing which tokens belong together, e.g. that x + y is one expression."},
    {"id": "semantic_info", "label": "Semantic Information",
     "unlocked_by": "Semantic Analysis checks declarations and meaning.",
     "helps_with": "Knowing that x and y are declared int variables, not just names."},
    {"id": "ir", "label": "Intermediate Representation",
     "unlocked_by": "Intermediate Code Generation translates into a uniform internal form.",
     "helps_with": "Working with the program in a target-independent way."},
    {"id": "target_code", "label": "Target-Oriented Instructions",
     "unlocked_by": "Code Generation (after optional Optimization) produces target instructions.",
     "helps_with": "Actually running the program on a specific machine."},
)
LADDER_ORDER: tuple[str, ...] = tuple(r["id"] for r in INFORMATION_LADDER)


def phase_removal_consequences(removed_phase_id: str) -> dict[str, Any]:
    """Return what becomes unavailable if `removed_phase_id` is cut out of
    the pipeline (Stage 0.3.7). Purely derived from PIPELINE's own
    provides/requires edges - not a hardcoded per-phase answer table, so
    the experiment genuinely reflects the model."""
    if removed_phase_id not in PHASE_BY_ID:
        raise ValueError(f"Unknown phase id: {removed_phase_id}")
    removed = PHASE_BY_ID[removed_phase_id]
    lost_info = set(removed.provides)
    blocked_phases = []
    for p in PIPELINE:
        if p.id == removed_phase_id:
            continue
        if lost_info & set(p.requires) and not (set(p.requires) - lost_info):
            blocked_phases.append(p.id)
        elif lost_info & set(p.requires):
            blocked_phases.append(p.id)
    return {
        "removed": removed_phase_id,
        "lost_information": sorted(lost_info),
        "blocked_phases": blocked_phases,
    }


# ---------------------------------------------------------------------------
# Compile vs Interpret trace model (Mission 0.2). Deterministic, fully
# precomputed step lists - the UI only scrubs an index, never re-derives
# the trace, per the platform's String-Conveyor-style precedent.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ProgramLine:
    text: str
    kind: str          # "decl" | "print"
    var: str | None = None
    value: Any = None
    op: str | None = None
    left: str | None = None
    right: str | None = None


def _parse_tiny_program(op: str) -> tuple[ProgramLine, ...]:
    """Return the fixed 3-line demo program used by Mission 0.2, with the
    single arithmetic operator swappable ("+" or "*") for Stage 0.2.4's
    controlled modification."""
    return (
        ProgramLine(text="int x = 5;", kind="decl", var="x", value=5),
        ProgramLine(text="int y = 7;", kind="decl", var="y", value=7),
        ProgramLine(text=f"print(x {op} y);", kind="print", op=op, left="x", right="y"),
    )


def compiled_trace(op: str = "+") -> tuple[dict[str, Any], ...]:
    """Compilation-style trace: ALL translation happens first (for every
    line), THEN execution happens as a separate later phase."""
    program = _parse_tiny_program(op)
    steps: list[dict[str, Any]] = []
    env: dict[str, int] = {}
    translated: list[str] = []
    for line in program:
        if line.kind == "decl":
            translated.append(f"STORE {line.value} -> {line.var}")
        else:
            translated.append(f"LOAD {line.left}; {'ADD' if line.op == '+' else 'MUL'} {line.right}; PRINT")
        steps.append({
            "mode": "translate", "source_line": line.text,
            "detail": f"Translated to: {translated[-1]}",
            "output": None,
        })
    output: list[int] = []
    for line, t in zip(program, translated):
        if line.kind == "decl":
            env[line.var] = line.value
        else:
            result = env[line.left] + env[line.right] if line.op == "+" else env[line.left] * env[line.right]
            output.append(result)
        steps.append({
            "mode": "execute", "source_line": line.text,
            "detail": f"Executing translated form: {t}",
            "output": list(output),
        })
    return tuple(steps)


def interpreted_trace(op: str = "+") -> tuple[dict[str, Any], ...]:
    """Interpretation-style trace: each line is processed and immediately
    acted on before moving to the next line - no separate whole-program
    translation phase exists first."""
    program = _parse_tiny_program(op)
    steps: list[dict[str, Any]] = []
    env: dict[str, int] = {}
    output: list[int] = []
    for line in program:
        if line.kind == "decl":
            env[line.var] = line.value
            steps.append({
                "mode": "process_and_execute", "source_line": line.text,
                "detail": f"Read the declaration and immediately stored {line.value} in {line.var}.",
                "output": list(output),
            })
        else:
            result = env[line.left] + env[line.right] if line.op == "+" else env[line.left] * env[line.right]
            output.append(result)
            steps.append({
                "mode": "process_and_execute", "source_line": line.text,
                "detail": f"Read the print statement, evaluated {line.left} {line.op} {line.right}, and produced output immediately.",
                "output": list(output),
            })
    return tuple(steps)


def rework_needed_after_modification(old_op: str, new_op: str) -> dict[str, Any]:
    """Stage 0.2.4: what must be redone by each strategy after changing
    the operator. Compilation must retranslate before it can re-execute;
    interpretation just processes the changed line directly next time."""
    changed = old_op != new_op
    return {
        "changed": changed,
        "compiled_must_redo": "Retranslate the modified line, then re-execute the whole translated program." if changed else "Nothing - the program is unchanged.",
        "interpreted_must_redo": "Simply process the modified line the next time it runs - there is no separate translated form to update." if changed else "Nothing - the program is unchanged.",
    }


MYTH_CLAIMS: tuple[dict[str, Any], ...] = (
    {"id": "myth_no_analysis", "claim": "An interpreter performs no analysis.",
     "is_true": False,
     "explanation": "Interpreters still have to recognize tokens and structure to know what to execute - they just don't produce a separate persisted target form. Analysis and translation-to-a-target are different things."},
    {"id": "myth_compiler_executes", "claim": "A compiler executes the program while compiling it.",
     "is_true": False,
     "explanation": "A compiler's job ends when it produces a target form. Running that target form is a separate step (possibly much later, on a different machine)."},
    {"id": "myth_must_be_machine_code", "claim": "Every compiler must directly produce machine code.",
     "is_true": False,
     "explanation": "A compiler's target can be another representation entirely - bytecode for a virtual machine, another source language, or an intermediate form for a later stage."},
    {"id": "myth_unrelated", "claim": "Compilation and interpretation are completely unrelated.",
     "is_true": False,
     "explanation": "Both start from analyzing source structure and meaning. Many real systems use both together - see the hybrid model."},
)

SCENARIO_LAB: tuple[dict[str, Any], ...] = (
    {"id": "repeat_run", "situation": "The exact same program will be run thousands of times without changes.",
     "reasoning": "Paying a translation cost once up front, before the many repeated runs, can be worthwhile here - though the right choice always depends on the specific system."},
    {"id": "interactive_experiment", "situation": "A learner is typing one line at a time into a console and wants to see results immediately.",
     "reasoning": "Processing each line as it arrives (an interpretation-style approach) avoids needing a complete, finished program before anything can happen."},
    {"id": "deploy_elsewhere", "situation": "The program needs to run on a different machine than the one it was written on, without that machine having the original toolchain installed.",
     "reasoning": "Producing a target-oriented form ahead of time (translation) means the deployed machine doesn't need to redo that work itself."},
    {"id": "intermediate_runtime", "situation": "The system translates to a portable intermediate form once, then a runtime system processes that form when it actually runs.",
     "reasoning": "This is the hybrid shape - translation happens, but a runtime component still does further work at execution time."},
)

HYBRID_DESCRIPTION = (
    "source\n  -> intermediate/bytecode-like form (produced by a translation step)\n"
    "  -> runtime system (processes that form when the program actually runs)"
)

COMPARISON_DIAGRAMS: tuple[dict[str, Any], ...] = (
    {"id": "diagram_1", "steps": ["source", "translation", "target form", "execution (separate, later)"],
     "classification": "compilation-oriented",
     "why": "Translation is a distinct step that finishes before execution begins."},
    {"id": "diagram_2", "steps": ["source", "process one line", "act immediately", "next line"],
     "classification": "interpretation-oriented",
     "why": "There is no separate finished target form - each line is acted on as it's read."},
    {"id": "diagram_3", "steps": ["source", "translate to bytecode", "runtime system executes bytecode"],
     "classification": "hybrid",
     "why": "A translation step exists, but a runtime component still does further processing at execution time."},
)


# ---------------------------------------------------------------------------
# Architecture model: front/middle/back end, analysis vs synthesis, phase
# vs pass, IR meeting point (Mission 0.4; Sandbox: Architecture Builder).
# ---------------------------------------------------------------------------

END_LABELS: dict[str, str] = {
    "front": "Front End",
    "middle": "Middle End",
    "back": "Back End",
}
END_QUESTIONS: dict[str, str] = {
    "front": "What does this source program contain, and what does it mean?",
    "middle": "How can this be represented and improved independent of any one target?",
    "back": "What target-specific instructions should actually be produced?",
}


def phases_by_end(end: str) -> tuple[Phase, ...]:
    return tuple(p for p in PIPELINE if p.end == end)


def phases_by_activity(activity: str) -> tuple[Phase, ...]:
    return tuple(p for p in PIPELINE if p.activity == activity)


# Phase vs pass (Stage 0.4.6): two fixed illustrative examples, explicitly
# NOT claiming every compiler organizes work this way.
PHASE_VS_PASS_EXAMPLES: tuple[dict[str, Any], ...] = (
    {"id": "combined_pass", "title": "Several phases, one traversal",
     "description": "A simple implementation walks the structure ONCE, doing syntax checking, semantic checking, and IR generation together in that single traversal.",
     "phases_involved": ["syntax", "semantic", "ir"], "pass_count": 1},
    {"id": "multi_pass_optimization", "title": "One phase, several traversals",
     "description": "Optimization is a single conceptual phase, but a real compiler might run several separate optimization passes over the IR, one after another, each looking for a different improvement.",
     "phases_involved": ["optimization"], "pass_count": 3},
)

IR_MEETING_POINT_TARGETS: tuple[dict[str, str], ...] = (
    {"id": "target_a", "label": "Target A (e.g. one instruction set)",
     "code": "LOAD x\nADD y\nPRINT"},
    {"id": "target_b", "label": "Target B (e.g. a different instruction set)",
     "code": "MOVE x, R1\nADDR y, R1\nOUT R1"},
)

ARCHITECTURE_CHALLENGE_SCENARIO = (
    "You need the same source language to support multiple target machines."
)
ARCHITECTURE_CHALLENGE_KEY_ELEMENTS: tuple[str, ...] = (
    "front_end_reuse", "shared_ir", "target_specific_back_end",
)
ARCHITECTURE_CHALLENGE_OPTIONS: tuple[dict[str, Any], ...] = (
    {"id": "one_front_shared_ir", "label": "One front end, one shared IR, a separate back end per target.",
     "elements": ("front_end_reuse", "shared_ir", "target_specific_back_end"), "is_best": True},
    {"id": "separate_compilers", "label": "A completely separate compiler written from scratch for each target.",
     "elements": (), "is_best": False},
    {"id": "shared_backend_only", "label": "One shared back end, with a separate front end for each target.",
     "elements": ("target_specific_back_end",), "is_best": False},
)


# ---------------------------------------------------------------------------
# Bootstrapping genealogy + host/target model (Mission 0.5; Sandbox:
# Host/Target Playground).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CompilerGeneration:
    id: str
    label: str
    written_in: str
    built_by: str | None  # id of the compiler generation that built this one, or None for a bootstrap seed
    note: str


GENEALOGY: tuple[CompilerGeneration, ...] = (
    CompilerGeneration(
        id="c0", label="Compiler C0 (seed)", written_in="an existing, already-available language",
        built_by=None,
        note="C0 is written in a language a toolchain can ALREADY compile - this is the bootstrap seed, not magic.",
    ),
    CompilerGeneration(
        id="c1", label="Compiler C1", written_in="ForgeLang itself",
        built_by="c0",
        note="C1's source is written in ForgeLang, but it is built by running C0 (which can already run) on that source.",
    ),
    CompilerGeneration(
        id="c2", label="Compiler C2", written_in="ForgeLang itself (an improved version)",
        built_by="c1",
        note="C2 is built by running C1 (produced in the previous step) on C2's own improved ForgeLang source.",
    ),
)
GENEALOGY_BY_ID: dict[str, CompilerGeneration] = {g.id: g for g in GENEALOGY}


def genealogy_edge_is_valid(built_by_id: str, target_id: str) -> bool:
    """A genealogy edge (built_by_id -> target_id) is valid only if
    target_id's own recorded built_by is exactly built_by_id - i.e. the
    edge must match the actual recorded genealogy, not just reference
    two real nodes. Used by the puzzle/graph interaction and independently
    checked in tests."""
    target = GENEALOGY_BY_ID.get(target_id)
    return target is not None and target.built_by == built_by_id


BOOTSTRAP_STARTING_CONDITIONS: tuple[dict[str, Any], ...] = (
    {"id": "earlier_version", "condition": "A compiler for an earlier version of the same language already exists.",
     "viable": True, "why": "The earlier compiler can compile the new version's compiler source, exactly like C0 building C1."},
    {"id": "simplified_compiler", "condition": "A deliberately simplified compiler for the language already exists.",
     "viable": True, "why": "Even a minimal compiler can bootstrap a fuller one, as long as the fuller compiler's own source only uses what the simplified compiler supports."},
    {"id": "other_language_impl", "condition": "An implementation of the compiler exists, written in a completely different language.",
     "viable": True, "why": "That existing implementation can be used directly (via its own toolchain) - the new language's compiler doesn't have to be self-hosted from day one."},
    {"id": "nothing_exists", "condition": "No compiler, interpreter, or toolchain for the language exists anywhere yet, in any language.",
     "viable": False, "why": "Bootstrapping requires SOME existing way to process the language's compiler source - without a starting point, there is nothing to build the first version with."},
)

HOST_TARGET_SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "native_example", "host": "x86 machine", "target": "x86 machine", "classification": "native",
     "why": "The compiler runs on the same kind of machine the generated program will run on."},
    {"id": "cross_example", "host": "x86 machine", "target": "ARM device", "classification": "cross",
     "why": "The compiler runs on one kind of machine but produces code for a different kind of machine."},
    {"id": "cross_example_2", "host": "a powerful build server", "target": "a small embedded microcontroller",
     "classification": "cross",
     "why": "Compilation happens on hardware that differs from where the generated program will actually run - a very common real-world reason to cross-compile."},
    {"id": "native_example_2", "host": "a laptop", "target": "a laptop", "classification": "native",
     "why": "Host and target are the same machine/architecture, so this is native compilation."},
)


def classify_host_target(host: str, target: str) -> str:
    return "native" if host == target else "cross"


TERMINOLOGY_TRAPS: tuple[dict[str, Any], ...] = (
    {"id": "trap_language_confusion",
     "claim": "A cross compiler is simply a compiler written in another programming language.",
     "is_true": False,
     "explanation": "The language the COMPILER's own implementation is written in has nothing to do with host/target. Cross compilation is about where the compiler RUNS versus what environment the code it PRODUCES targets."},
    {"id": "trap_target_is_host",
     "claim": "If a compiler is written in ForgeLang, its target must also be ForgeLang.",
     "is_true": False,
     "explanation": "The compiler's implementation language and its target representation are independent choices - a ForgeLang-implemented compiler can target any representation its back end is built to produce."},
    {"id": "trap_native_is_simple",
     "claim": "Native compilation never needs a back end that thinks about the target machine.",
     "is_true": False,
     "explanation": "Even native compilation still needs to produce instructions for a specific machine - it's simply the case that host and target happen to be the same machine."},
)

ENGINEERING_SCENARIOS: tuple[dict[str, Any], ...] = (
    {"id": "scenario_1",
     "description": "A brand-new language's very first compiler is written in an already-established language, then used to compile that new language's SECOND compiler, which is written in the new language itself.",
     "classification": "bootstrapping"},
    {"id": "scenario_2",
     "description": "A compiler runs on a developer's desktop machine and produces code that will run on a smartphone with a different processor architecture.",
     "classification": "cross_compilation"},
    {"id": "scenario_3",
     "description": "A compiler runs on a server and produces code meant to run on that exact same kind of server.",
     "classification": "native_compilation"},
    {"id": "scenario_4",
     "description": "A team builds version 2 of their compiler by compiling its source (written in their own language) using version 1 of the same compiler.",
     "classification": "bootstrapping"},
)


# ---------------------------------------------------------------------------
# Understanding-check / integrated-assessment structured-reasoning data
# (Stages 0.1.8 and 0.6.7) - never plain free-text-only grading.
# ---------------------------------------------------------------------------

UNDERSTANDING_CHECK_CLAIM = "A compiler is not simply a text converter because..."
UNDERSTANDING_CHECK_KEY_CLAIMS: tuple[dict[str, Any], ...] = (
    {"id": "structure", "text": "it must recognize and use the program's structure and meaning, not just reshape text.", "is_key": True},
    {"id": "target_role", "text": "its output must be usable for a specific purpose (execution on some target), not just different-looking text.", "is_key": True},
    {"id": "surface_only", "text": "it only needs to change how the text looks on the page.", "is_key": False},
    {"id": "random", "text": "it randomly rearranges characters until something works.", "is_key": False},
)
UNDERSTANDING_CHECK_EVIDENCE: tuple[dict[str, Any], ...] = (
    {"id": "ev_declared", "text": "The semantic analysis phase checks that x and y were declared before use.", "is_evidence": True},
    {"id": "ev_three_forms", "text": "The same program appeared as source text, a token stream, three-address code, and target-oriented instructions - each carrying the same meaning forward.", "is_evidence": True},
    {"id": "ev_color", "text": "The source code was displayed in a monospace font.", "is_evidence": False},
)


@dataclass
class IntegratedChallengeItem:
    id: str
    kind: str  # "classify" | "reconstruct" | "evidence" | "diagram_repair"
    prompt: str
    options: tuple[str, ...]
    correct: str


INTEGRATED_CHALLENGE_ITEMS: tuple[IntegratedChallengeItem, ...] = (
    IntegratedChallengeItem(
        id="ic_frontend", kind="classify",
        prompt="Lexical, syntax, and semantic analysis together belong to which broad area?",
        options=("Front End", "Middle End", "Back End"), correct="Front End",
    ),
    IntegratedChallengeItem(
        id="ic_ir_reason", kind="evidence",
        prompt="Why can a shared intermediate representation reduce work when supporting multiple targets?",
        options=(
            "Because the front end's work does not need to be repeated for each target - only the back end changes.",
            "Because IR is always shorter than source code.",
        ),
        correct="Because the front end's work does not need to be repeated for each target - only the back end changes.",
    ),
    IntegratedChallengeItem(
        id="ic_phase_pass", kind="classify",
        prompt="\"A single traversal that performs syntax checking, semantic checking, and IR generation together\" is an example of:",
        options=("One phase implemented as one pass", "Several phases implemented in one pass", "One phase implemented as several passes"),
        correct="Several phases implemented in one pass",
    ),
    IntegratedChallengeItem(
        id="ic_hostcross", kind="classify",
        prompt="A compiler running on a build server produces code for a different embedded device. This is:",
        options=("Native compilation", "Cross compilation", "Bootstrapping"), correct="Cross compilation",
    ),
    IntegratedChallengeItem(
        id="ic_bootstrap", kind="reconstruct",
        prompt="Put the bootstrapping steps in the correct order: (A) C1 is built by running C0 on C1's ForgeLang source. (B) C0 exists, written in an already-available language. (C) C2 is built by running C1 on C2's improved ForgeLang source.",
        options=("B, A, C", "A, B, C", "C, B, A"), correct="B, A, C",
    ),
)
