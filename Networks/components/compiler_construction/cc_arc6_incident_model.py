"""Compiler Construction Arc 6's incident genealogy + dossier layer (Parts
45/63/78/171 of the spec) - a thin, real-state-only presentation layer
over `cc_arc6_recovery_model.RecoveryOutcome`. Never invents relationships
beyond what the outcome's own provenance already established.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from components.compiler_construction.cc_arc6_recovery_model import (
    RecoveryOutcome, IncidentEntry, PROVENANCE_RECOVERY_CONSEQUENCE, PROVENANCE_PRIMARY,
)

RELATION_RECOVERY_CONSEQUENCE = "recovery_consequence"
RELATION_INDEPENDENT_AFTER = "independent_after"


@dataclass(frozen=True)
class GenealogyEdge:
    from_index: int
    to_index: int
    relation: str


def build_genealogy(outcome: RecoveryOutcome) -> tuple[GenealogyEdge, ...]:
    """One edge per consecutive incident pair, labeled from the outcome's
    OWN real provenance classification - never a fabricated narrative
    (Part 45's explicit requirement)."""
    edges = []
    for i in range(1, len(outcome.incidents)):
        prev, cur = outcome.incidents[i - 1], outcome.incidents[i]
        relation = RELATION_RECOVERY_CONSEQUENCE if cur.provenance == PROVENANCE_RECOVERY_CONSEQUENCE else RELATION_INDEPENDENT_AFTER
        edges.append(GenealogyEdge(prev.index, cur.index, relation))
    return tuple(edges)


@dataclass(frozen=True)
class IncidentDossierEntry:
    """One incident's full dossier record (Part 78's exact field list)."""
    incident_index: int
    location: tuple[int, int] | None
    unexpected: str
    expected: frozenset[str]
    parser_top: str
    lookahead: str
    diagnosis: str
    hypothesis: str
    recovery_strategy: str | None
    provenance: str


def build_dossier(outcome: RecoveryOutcome) -> tuple[IncidentDossierEntry, ...]:
    entries = []
    for inc in outcome.incidents:
        ev = inc.diagnostic.evidence
        entries.append(IncidentDossierEntry(
            incident_index=inc.index, location=ev.location, unexpected=ev.unexpected,
            expected=ev.expected, parser_top=ev.context, lookahead=ev.unexpected,
            diagnosis=f"unexpected {ev.unexpected}; expected {' or '.join(sorted(ev.expected)) if ev.expected else '(nothing)'}",
            hypothesis=inc.diagnostic.hypothesis.text, recovery_strategy=inc.recovery_kind,
            provenance=inc.provenance,
        ))
    return tuple(entries)


@dataclass(frozen=True)
class RunSheet:
    """The capstone Incident Dossier / Run Sheet (Part 78) - every field
    generated from the actual `RecoveryOutcome`, never authored text."""
    source: str
    token_count: int
    primary_failure_kind: str | None
    dossier: tuple[IncidentDossierEntry, ...]
    genealogy: tuple[GenealogyEdge, ...]
    discarded_count: int
    virtual_count: int
    final_status: str
    native_accepted: bool


def build_run_sheet(outcome: RecoveryOutcome) -> RunSheet:
    return RunSheet(
        source=outcome.source, token_count=len(outcome.terminals),
        primary_failure_kind=outcome.incidents[0].failure.failure_kind if outcome.incidents else None,
        dossier=build_dossier(outcome), genealogy=build_genealogy(outcome),
        discarded_count=len(outcome.discarded_tokens), virtual_count=len(outcome.virtual_tokens),
        final_status=outcome.final_status, native_accepted=outcome.native_accepted,
    )
