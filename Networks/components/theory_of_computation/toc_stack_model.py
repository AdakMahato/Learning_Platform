"""Theory of Computation - Arc 9 model layer, part 1 ("Give It a Stack":
the stack memory structure itself, independent of any PDA).

A Stack is represented as an IMMUTABLE tuple of symbols, ordered from
BOTTOM (index 0) to TOP (index -1). Every operation (push/pop/replace_top)
returns a brand-new Stack rather than mutating the receiver - this is
exactly the branch-isolation guarantee Arc 9's nondeterministic PDA
execution requires (spec S51/S21): two computation branches that diverge
from the same stack must never be able to see each other's later
mutations. Because there is no mutation at all (frozen dataclass, tuple
storage), this is true by construction, not by convention - there is no
in-place stack object anywhere in this module that a caller could
accidentally alias across two branches.

REPLACEMENT ORIENTATION (spec S22, documented once and used consistently
everywhere else in Arc 9): `replace_top(replacement)` removes the current
top symbol, then appends `replacement` in order such that
`replacement[-1]` becomes the NEW top. Reading `replacement` left to
right is "push these symbols one at a time, in this order" - the last
one written lands closest to the top. An empty replacement tuple is a
pure pop (the standard "replace X with epsilon" PDA operation).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Stack:
    """`symbols[0]` is the bottom marker; `symbols[-1]` is the current
    top. Never constructed with zero symbols in normal use - the bottom
    marker is always present, even for a working-symbol-empty stack."""
    symbols: tuple[str, ...]

    def top(self) -> str | None:
        return self.symbols[-1] if self.symbols else None

    def push(self, symbol: str) -> "Stack":
        return Stack(self.symbols + (symbol,))

    def pop(self) -> "Stack":
        if not self.symbols:
            raise ValueError("cannot pop an empty stack")
        return Stack(self.symbols[:-1])

    def replace_top(self, replacement: tuple[str, ...]) -> "Stack":
        """Removes the current top, then appends `replacement` (see
        module docstring for orientation). `replacement == ()` is a pure
        pop; `replacement == (old_top_equivalent, new_symbol)` is a push
        that keeps something underneath; `replacement == (X,)` for a
        single symbol X is a like-for-like replace of just the top."""
        if not self.symbols:
            raise ValueError("cannot replace the top of an empty stack")
        return Stack(self.symbols[:-1] + tuple(replacement))

    def is_empty_of_working_symbols(self, bottom_marker: str) -> bool:
        """True iff nothing but the bottom marker remains - distinct from
        "remaining input is empty" (spec S8/S27): a machine can have
        consumed all its input while several working symbols still sit
        on the stack, or vice versa."""
        return self.symbols == (bottom_marker,)

    def display_top_to_bottom(self) -> list[str]:
        """For UI rendering: top-first order, matching how a learner
        reads a drawn stack diagram from the top down."""
        return list(reversed(self.symbols))

    def depth(self) -> int:
        return len(self.symbols)

    def __len__(self) -> int:
        return len(self.symbols)


def new_stack(bottom_marker: str) -> Stack:
    return Stack((bottom_marker,))


@dataclass(frozen=True)
class StackOperationResult:
    """The outcome of attempting ONE stack operation with an explicitly
    required top - never a bare bool, so a UI can show exactly why an
    operation was rejected (spec S9: "an invalid stack action must be
    rejected meaningfully")."""
    valid: bool
    reason: str
    before: Stack
    after: Stack | None


def apply_operation(stack: Stack, *, required_top: str, replacement: tuple[str, ...]) -> StackOperationResult:
    """Validates that `stack`'s actual top matches `required_top` before
    applying `replacement` - exactly the check a real PDA transition's
    stack-top condition performs. Never silently applies a replacement
    against a mismatched or absent top."""
    actual_top = stack.top()
    if actual_top is None:
        return StackOperationResult(False, "the stack is completely empty - there is no top to act on", stack, None)
    if actual_top != required_top:
        return StackOperationResult(
            False, f"required top {required_top!r} but the actual top is {actual_top!r}", stack, None,
        )
    return StackOperationResult(True, "applied", stack, stack.replace_top(replacement))
