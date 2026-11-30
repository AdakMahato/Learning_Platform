"""Compiler Construction Arc 5's replay/checkpoint layer over a real
`cc_arc5_parser_model.ParserTrace` (Parts 10/15/22 of the spec).

Pure Python - no Streamlit state. A `ParserTrace` is already immutable
(built once by `run_parser`); this module only adds convenience views for
UI replay (checkpoint summaries, "state at step N") without ever
recomputing or mutating the trace itself.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction.cc_arc5_parser_model import ParserStep, ParserTrace


@dataclass(frozen=True)
class Checkpoint:
    """A compact, UI-facing summary of one parser configuration (Part 15's
    "Step 08 / EXPAND / statement -> declaration / Input: 3/7 consumed")."""
    step_index: int
    action: str
    stack: tuple[str, ...]
    input_index: int
    total_tokens: int
    lookahead: str
    top_symbol: str
    selected_production_display: str | None
    message: str


def checkpoint_at(trace: ParserTrace, step_position: int) -> Checkpoint:
    """The configuration AFTER `trace.steps[step_position]` has executed
    (0-indexed into `trace.steps`). `step_position == -1` conceptually
    means "before any step" - the initial configuration."""
    if step_position < 0:
        start_stack = trace.steps[0].stack_before if trace.steps else trace.final_stack
        return Checkpoint(
            step_index=0, action="READY", stack=start_stack, input_index=0,
            total_tokens=len(trace.terminals),
            lookahead=trace.steps[0].lookahead_before if trace.steps else "EOF",
            top_symbol=start_stack[-1] if start_stack else "EOF",
            selected_production_display=None, message="Initial parser configuration - no step executed yet.",
        )
    step = trace.steps[step_position]
    return Checkpoint(
        step_index=step.step_index, action=step.action, stack=step.stack_after,
        input_index=step.input_index_after, total_tokens=len(trace.terminals),
        lookahead=step.lookahead_after,
        top_symbol=step.stack_after[-1] if step.stack_after else "EOF",
        selected_production_display=(step.selected_production.rhs_display() if step.selected_production else None),
        message=step.message,
    )


def all_checkpoints(trace: ParserTrace) -> tuple[Checkpoint, ...]:
    return tuple(checkpoint_at(trace, i) for i in range(len(trace.steps)))


def step_at(trace: ParserTrace, step_position: int) -> ParserStep | None:
    if 0 <= step_position < len(trace.steps):
        return trace.steps[step_position]
    return None


def first_step_with_action(trace: ParserTrace, action: str) -> int | None:
    """Index (into `trace.steps`) of the first step with the given action -
    e.g. the first EPSILON step, used by Mission 5.5.7 "Find the First
    Epsilon"."""
    for i, s in enumerate(trace.steps):
        if s.action == action:
            return i
    return None


# ---------------------------------------------------------------------------
# Trace integrity checks (Part 43) - pure re-verification of an existing
# trace's own recorded fields; never a second parse.
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TraceIntegrityReport:
    valid: bool
    issues: tuple[str, ...]


def verify_trace_integrity(trace: ParserTrace) -> TraceIntegrityReport:
    issues: list[str] = []
    for i, step in enumerate(trace.steps):
        if step.step_index != i + 1:
            issues.append(f"Step at position {i} has step_index {step.step_index}, expected {i + 1} (steps must be contiguous).")
        if step.input_index_after < step.input_index_before:
            issues.append(f"Step {step.step_index}: input index moved backward ({step.input_index_before} -> {step.input_index_after}).")
        if step.action == "MATCH" and step.input_index_after != step.input_index_before + 1:
            issues.append(f"Step {step.step_index}: MATCH must advance input by exactly one token.")
        if step.action != "MATCH" and step.action != "ACCEPT" and step.input_index_after != step.input_index_before:
            issues.append(f"Step {step.step_index}: only MATCH may advance the input cursor, but action was {step.action}.")
        if step.action == "EPSILON" and step.input_index_after != step.input_index_before:
            issues.append(f"Step {step.step_index}: EPSILON must never advance input.")
        if step.action == "EXPAND" and step.selected_production is None:
            issues.append(f"Step {step.step_index}: EXPAND with no recorded production.")
        if i > 0:
            prev = trace.steps[i - 1]
            if prev.action == "ACCEPT":
                issues.append(f"Step {step.step_index} occurs after ACCEPT at step {prev.step_index} - no action may follow acceptance.")
    if trace.accepted:
        last = trace.steps[-1] if trace.steps else None
        if last is None or last.action != "ACCEPT":
            issues.append("Trace is marked ACCEPTED but its final step is not an ACCEPT action.")
    return TraceIntegrityReport(valid=not issues, issues=tuple(issues))
