"""Compiler Construction Arc 4's FOLLOW engine.

FOLLOW is computed by real fixed-point iteration (never hard-coded), and
every contribution keeps its PROVENANCE - which production, which
occurrence of the nonterminal, and which rule (following-region FIRST, or
nullable-suffix propagation from the LHS) put a token in the set (Part 9:
"the learner should see where each token comes from"; Part 25's FOLLOW
Breadcrumb Map depends entirely on this).
"""

from __future__ import annotations

from dataclasses import dataclass

from components.compiler_construction.cc_arc3_grammar_model import EPSILON, Grammar, Production
from components.compiler_construction.cc_arc4_grammar_model import EOF
from components.compiler_construction.cc_arc4_first_nullable_model import (
    NullableResult, FirstResult, first_of_sequence, SequenceFirstResult,
)


@dataclass(frozen=True)
class FollowContribution:
    """One reason a token entered FOLLOW(nonterminal) - Part 25's
    breadcrumb: production -> occurrence -> following region -> FIRST of
    that region -> (nullable? -> FOLLOW(lhs) too) -> final contribution."""
    production: Production
    position: int                       # index of the occurrence inside production.rhs
    following_region: tuple[str, ...]   # rhs[position+1:]
    first_of_following: frozenset[str]  # FIRST of that region (may include EPSILON)
    following_is_nullable: bool         # True if the region is empty or nullable
    contributed_tokens: frozenset[str]  # tokens this occurrence adds directly (FIRST - {EPSILON})
    propagates_lhs_follow: bool         # True if FOLLOW(production.lhs) also flows in
    kind: str                           # "start_symbol_eof" | "following_first" | "lhs_propagation"


@dataclass(frozen=True)
class FollowResult:
    follow_sets: dict[str, frozenset[str]]
    # Every occurrence of every nonterminal, with its full evidence - the
    # structural facts, independent of which fixed-point pass discovered
    # them (used by the FOLLOW Breadcrumb Map / occurrence inspector).
    occurrences: dict[str, tuple[FollowContribution, ...]]

    def provenance_for(self, nonterminal: str, token: str) -> tuple[FollowContribution, ...]:
        """Every recorded occurrence of `nonterminal` whose evidence
        actually contains `token` - "click RPAREN in FOLLOW(expression),
        see the production it came from" (Part 9/4.4.9)."""
        return tuple(
            c for c in self.occurrences.get(nonterminal, ())
            if token in c.contributed_tokens
            or (c.kind == "start_symbol_eof" and token == self._eof_token())
            or (c.propagates_lhs_follow and token in self.follow_sets.get(c.production.lhs, frozenset()))
        )

    @staticmethod
    def _eof_token() -> str:
        from components.compiler_construction.cc_arc4_grammar_model import EOF
        return EOF


def _occurrences_for_production(
    p: Production, grammar: Grammar, first: FirstResult, nullable: NullableResult,
) -> list[FollowContribution]:
    contributions: list[FollowContribution] = []
    for i, sym in enumerate(p.rhs):
        if not grammar.is_nonterminal(sym):
            continue
        following = p.rhs[i + 1:]
        seq_result: SequenceFirstResult = first_of_sequence(following, grammar, first.first_sets, nullable)
        contributed = seq_result.first - {EPSILON}
        region_nullable = EPSILON in seq_result.first
        contributions.append(FollowContribution(
            production=p, position=i, following_region=following,
            first_of_following=seq_result.first, following_is_nullable=region_nullable,
            contributed_tokens=frozenset(contributed),
            propagates_lhs_follow=region_nullable,
            kind="lhs_propagation" if region_nullable and not contributed else "following_first",
        ))
    return contributions


def compute_follow_sets(
    grammar: Grammar, first: FirstResult, nullable: NullableResult, start_symbol: str | None = None,
) -> FollowResult:
    start = start_symbol or grammar.start_symbol
    occurrences: dict[str, list[FollowContribution]] = {nt: [] for nt in grammar.nonterminals}
    for p in grammar.productions:
        for c in _occurrences_for_production(p, grammar, first, nullable):
            occurrences[c.production.rhs[c.position]].append(c)
    # FOLLOW(start) always contains EOF (Part 9/4.4.6) - record it as its
    # own zero-production contribution so it still has explicit provenance.
    eof_contribution = FollowContribution(
        production=Production(start, (start,)),  # sentinel self-reference, display-only
        position=0, following_region=(), first_of_following=frozenset({EPSILON}),
        following_is_nullable=True, contributed_tokens=frozenset(),
        propagates_lhs_follow=False, kind="start_symbol_eof",
    )
    occurrences.setdefault(start, []).append(eof_contribution)

    follow: dict[str, set[str]] = {nt: set() for nt in grammar.nonterminals}
    follow[start].add(EOF)
    changed = True
    passes = 0
    while changed:
        changed = False
        passes += 1
        for nt, contribs in occurrences.items():
            for c in contribs:
                before = follow[nt]
                new_tokens = set(c.contributed_tokens)
                if c.propagates_lhs_follow:
                    new_tokens |= follow.get(c.production.lhs, set())
                after = before | new_tokens
                if after != before:
                    follow[nt] = after
                    changed = True
        if passes > len(grammar.nonterminals) + len(grammar.productions) + 2:
            break
    final_follow = {nt: frozenset(s) for nt, s in follow.items()}
    return FollowResult(
        follow_sets=final_follow,
        occurrences={nt: tuple(cs) for nt, cs in occurrences.items()},
    )
