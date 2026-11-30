"""Layout equivalence for LEARNER-built storage maps (production keeps ONE canonical layout; this module only grades).

CANONICAL contract:        every owner is at exactly the canonical location (the allocator's deterministic policy).
VALID REPRESENTATION:      the learner's layout is accepted iff it is a structurally valid layout of the SAME storage objects, i.e. it differs from the
                           canonical layout only by renaming slots / temporary cells (an injective renaming).

`normalize_layout` erases only the NAMES of cells (slot numbers, temp-cell numbers). It never erases owner, kind, type, region, frame, scope or whether two
owners share a cell. Frame names are erased only on request (`rename_frames=True`) and only consistently.
"""

from __future__ import annotations

from components.compiler_construction import cc_arc10_handoff as H
from components.compiler_construction import cc_arc10_validator as V
from components.compiler_construction.cc_arc10_model import StorageMap


def normalize_layout(smap: StorageMap, rename_frames: bool = False) -> tuple:
    """The SHAPE of a layout: for each owner (sorted) its kind/type/region/scope, its frame (optionally renamed by first occurrence) and the rank of its cell
    among the distinct cells in order of first use. Two owners in one cell get the same rank."""
    frames: dict[str, str] = {}
    cells: dict[tuple, int] = {}
    rows = []
    for o in sorted(smap.objects, key=lambda o: o.owner_id):
        f = o.location.frame
        if rename_frames:
            f = frames.setdefault(f, f"G{len(frames)}")
        key = (o.location.region, f, o.location.kind, o.location.index)
        rank = cells.setdefault(key, len(cells))
        rows.append((o.owner_id, o.owner_kind, o.type, o.location.region, f, o.location.kind, o.scope_id, rank))
    return tuple(rows)


def identical_layout(a: StorageMap, b: StorageMap) -> bool:
    """CANONICAL contract: same owners at the same locations (provenance ignored)."""
    la = {o.owner_id: (o.location, o.type, o.owner_kind, o.scope_id) for o in a.objects}
    lb = {o.owner_id: (o.location, o.type, o.owner_kind, o.scope_id) for o in b.objects}
    return la == lb and len(a.objects) == len(b.objects)


def valid_equivalent_layout(inp: H.RuntimeInput, candidate: StorageMap, canonical: StorageMap) -> bool:
    """VALID REPRESENTATION contract: the candidate passes the storage validator AND is the canonical layout up to an injective renaming of cells.
    (Owners are compared in id order, so the ranks only match when the same owners occupy distinct cells of the same kind.)"""
    return V.validate(inp, candidate).valid and normalize_layout(candidate) == normalize_layout(canonical)
