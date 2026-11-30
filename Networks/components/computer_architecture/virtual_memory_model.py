"""The authoritative Arc 10 virtual-memory model.

Every Arc 10 visualization, every worked numerical example, every Sandbox
tool, and every capstone fault derives its address split, page-table
lookup, TLB hit/miss, page-fault decision, and performance number from
THIS module - never re-derived independently in a mission or a
component file. A parameter change anywhere (Sandbox, capstone repair,
Learn prediction) is applied by calling these functions again, never by
hand-editing a precomputed answer.

============================================================
TEACHING VIRTUAL-MEMORY MODEL (documented once, referenced everywhere)
============================================================

VIRTUAL VS. PHYSICAL ADDRESSES: a virtual address is the address a
program/CPU produces, drawn from that program's own virtual address
space (size `2**virtual_address_bits`). A physical address identifies a
real location in physical memory (size `2**physical_address_bits`,
independent of the virtual address width - the two need not match).
Address translation is the process of turning one into the other.

ADDRESS SPLIT: a `page_size_bytes` (always a power of 2) divides both
the virtual address space into PAGES and physical memory into PAGE
FRAMES of the same size. `offset_bits = log2(page_size_bytes)`. A
virtual address splits into `virtual page number (VPN) | offset`; a
physical address splits into `physical frame number (PFN) | offset` -
the SAME offset value, always. This is the model's central invariant:
translation maps VPN -> PFN and NEVER touches the offset, because the
offset names a fixed byte position within whichever page/frame holds
it, and that position does not change when the page is placed in a
different frame.

PAGE TABLE: a mapping from VPN to a page-table entry (PTE). Each PTE in
this teaching model is `{"pfn": int, "present": bool, "permission":
"R"|"RW"}`. `present=False` means the page is not currently resident
through a present physical mapping (its `pfn` field, if any, is not
meaningful) - it does NOT mean the virtual address itself is invalid.
`permission` is checked against the requested operation
("READ"/"WRITE"): READ is allowed by "R" or "RW"; WRITE is allowed only
by "RW". A FLAT page table has exactly one PTE per virtual page
(`virtual_pages = 2**vpn_bits` entries); a MULTI-LEVEL page table
splits the VPN itself into `level_bits` index groups, each level
selecting a smaller sub-table, ending at a PTE - never changing the
offset or the overall VPN->PFN mapping semantics, only how the mapping
storage is organized and walked.

TLB: a small, fully-associative cache of RECENT VPN->(PFN, permission)
translations, distinct from the page table (see the persistent
cache/TLB/page-table/page-fault comparison every relevant experience
reuses). A TLB HIT supplies the PFN and permission directly, with no
page-table access. A TLB MISS requires a page-table walk; if the walked
PTE is present, its PFN and permission are used AND the TLB is
REFILLED with that translation (evicting the least-recently-used entry
if the TLB is full) - this refill is what makes the SAME translation
hit next time (translation locality). A TLB miss on a NOT-present PTE
is a PAGE FAULT, not a refill (there is nothing valid to cache).

PAGE FAULT vs. TLB MISS vs. PROTECTION VIOLATION (never collapsed into
one "miss"): a TLB miss only means the fast translation cache didn't
have the answer - the page table might still say the page is present,
in which case the walk simply supplies the answer and refills the TLB.
A PAGE FAULT is specifically a walked PTE with `present=False`. A
PROTECTION VIOLATION is a successfully-translated (VPN->PFN resolved,
`present=True`) access whose OPERATION the PTE's/TLB's own permission
field does not allow - translation succeeded; the operation itself is
denied. These three, plus an ordinary CACHE MISS (Arc 7's own concept,
about whether DATA is already resident near the CPU, not about
translation at all), are four genuinely different events with four
different causes.

PAGE-FAULT RECOVERY: when a page fault occurs, the teaching model's
recovery path is: obtain a physical frame, bring the page in from
backing storage (modeled here as a single black-box step - the actual
transfer mechanism is Arc 11's subject), mark the PTE `present=True`
with the new `pfn`, and retry the SAME virtual address - which now
succeeds. `resolve_page_fault()` performs exactly the PTE update; the
caller re-invokes `translate_virtual_address()` on the same address to
model the retry.

PERFORMANCE: every timing function here states its own units and
composition explicitly (see each function's docstring). The integrated
effective access time explicitly reuses Arc 7's own `cache_model.amat`
for the cache/memory portion and Arc 9's own additive-contribution
style for combining translation cost with data-access cost - never a
duplicated, independently-invented formula.
"""

from __future__ import annotations

import math
from typing import Any

from components.computer_architecture.cache_model import amat as _cache_amat

_VALID_PERMISSIONS = ("R", "RW")
_VALID_OPERATIONS = ("READ", "WRITE")


def _require_positive_int(name: str, value: int) -> None:
    if not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer; got {value!r}.")


def _require_power_of_two(name: str, value: int) -> None:
    _require_positive_int(name, value)
    if value & (value - 1) != 0:
        raise ValueError(f"{name} must be a power of 2; got {value}.")


def _require_unit_interval(name: str, value: float) -> None:
    if not (0.0 <= value <= 1.0):
        raise ValueError(f"{name} must be between 0 and 1 (a plain fraction, not a percentage); got {value}.")


def _require_nonnegative(name: str, value: float) -> None:
    if value < 0:
        raise ValueError(f"{name} must be non-negative; got {value}.")


# --- Address decomposition ---------------------------------------------


def offset_bits_for_page_size(page_size_bytes: int) -> int:
    """offset_bits = log2(page_size_bytes). page_size_bytes must be a
    power of 2 (a real page can't have a fractional-bit offset field)."""
    _require_power_of_two("page_size_bytes", page_size_bytes)
    return int(math.log2(page_size_bytes))


def split_virtual_address(virtual_address: int, virtual_address_bits: int, page_size_bytes: int) -> dict[str, Any]:
    """The single authoritative VA -> (VPN, offset) split. Returns
    {vpn, offset, offset_bits, vpn_bits, vpn_bin, offset_bin}."""
    _require_positive_int("virtual_address_bits", virtual_address_bits)
    if not (0 <= virtual_address < 2 ** virtual_address_bits):
        raise ValueError(f"virtual_address {virtual_address} does not fit in {virtual_address_bits} bits.")
    offset_bits = offset_bits_for_page_size(page_size_bytes)
    if offset_bits > virtual_address_bits:
        raise ValueError(f"page size needs {offset_bits} offset bits, more than the {virtual_address_bits}-bit virtual address itself.")
    vpn_bits = virtual_address_bits - offset_bits
    offset = virtual_address & (page_size_bytes - 1)
    vpn = virtual_address >> offset_bits
    return {
        "vpn": vpn, "offset": offset, "offset_bits": offset_bits, "vpn_bits": vpn_bits,
        "vpn_bin": format(vpn, f"0{vpn_bits}b") if vpn_bits else "",
        "offset_bin": format(offset, f"0{offset_bits}b"),
    }


def compose_physical_address(pfn: int, offset: int, offset_bits: int) -> int:
    """The single authoritative PFN + offset -> physical address
    composition. The offset is placed in the low `offset_bits` bits,
    UNCHANGED from whatever `split_virtual_address` extracted."""
    _require_nonnegative("pfn", pfn)
    _require_nonnegative("offset", offset)
    if offset >= 2 ** offset_bits:
        raise ValueError(f"offset {offset} does not fit in {offset_bits} offset bits.")
    return (pfn << offset_bits) | offset


# --- Flat page table ------------------------------------------------------


def flat_page_table_stats(virtual_address_bits: int, page_size_bytes: int, pte_size_bytes: int = 8) -> dict[str, Any]:
    """A flat page table needs exactly one PTE per virtual page:
    virtual_pages = 2**vpn_bits; page_table_bytes = virtual_pages *
    pte_size_bytes. Never hides this multiplication behind a single
    magic constant."""
    offset_bits = offset_bits_for_page_size(page_size_bytes)
    if offset_bits > virtual_address_bits:
        raise ValueError(f"page size needs {offset_bits} offset bits, more than the {virtual_address_bits}-bit virtual address itself.")
    vpn_bits = virtual_address_bits - offset_bits
    virtual_pages = 2 ** vpn_bits
    page_table_bytes = virtual_pages * pte_size_bytes
    return {
        "offset_bits": offset_bits, "vpn_bits": vpn_bits, "virtual_pages": virtual_pages,
        "num_ptes": virtual_pages, "pte_size_bytes": pte_size_bytes, "page_table_bytes": page_table_bytes,
    }


def format_bytes(num_bytes: float) -> str:
    """Human-readable byte size (B/KiB/MiB/GiB/TiB), purely for display -
    never used in any actual calculation."""
    units = ["B", "KiB", "MiB", "GiB", "TiB", "PiB"]
    value = float(num_bytes)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} PiB"


# --- Multi-level page table ------------------------------------------------


def multilevel_layout(virtual_address_bits: int, page_size_bytes: int, level_bits: list[int]) -> dict[str, Any]:
    """Validate and describe a multi-level page-table layout: the given
    per-level index widths plus the offset must EXACTLY account for
    every bit of the virtual address - multi-level structure changes
    how the mapping is stored/walked, never the VPN's own total width
    or the offset."""
    offset_bits = offset_bits_for_page_size(page_size_bytes)
    vpn_bits = virtual_address_bits - offset_bits
    total_level_bits = sum(level_bits)
    if total_level_bits != vpn_bits:
        raise ValueError(f"level_bits sum to {total_level_bits}, but the VPN itself is {vpn_bits} bits ({virtual_address_bits} - {offset_bits} offset).")
    return {
        "offset_bits": offset_bits, "vpn_bits": vpn_bits, "num_levels": len(level_bits),
        "level_bits": list(level_bits), "level_entries": [2 ** b for b in level_bits],
    }


def split_multilevel_address(virtual_address: int, virtual_address_bits: int, page_size_bytes: int, level_bits: list[int]) -> dict[str, Any]:
    """Decompose a virtual address into its per-level indices plus
    offset, using the SAME vpn/offset split as `split_virtual_address` -
    multi-level structure only further divides the VPN field itself."""
    base = split_virtual_address(virtual_address, virtual_address_bits, page_size_bytes)
    layout = multilevel_layout(virtual_address_bits, page_size_bytes, level_bits)
    vpn = base["vpn"]
    indices = []
    remaining = vpn
    # Levels are numbered L1 (most significant) .. Ln (least significant,
    # nearest the offset) - walk from the LOW bits up, then reverse, so
    # each level's own bit width is honored regardless of order.
    for bits in reversed(level_bits):
        mask = (1 << bits) - 1
        indices.append(remaining & mask)
        remaining >>= bits
    indices.reverse()
    return {"vpn": vpn, "offset": base["offset"], "offset_bits": base["offset_bits"], "indices": indices, "walk_steps": len(level_bits)}


# --- Page table state & TLB state ------------------------------------------


def permission_allows(permission: str, operation: str) -> bool:
    if permission not in _VALID_PERMISSIONS:
        raise ValueError(f"permission must be one of {_VALID_PERMISSIONS}; got {permission!r}.")
    if operation not in _VALID_OPERATIONS:
        raise ValueError(f"operation must be one of {_VALID_OPERATIONS}; got {operation!r}.")
    if operation == "READ":
        return True
    return permission == "RW"


def new_tlb(capacity: int = 4) -> dict[str, Any]:
    _require_positive_int("capacity", capacity)
    return {"capacity": capacity, "entries": {}, "clock": 0}


def tlb_lookup(tlb_state: dict[str, Any], vpn: int) -> dict[str, Any] | None:
    """Read-only lookup - does NOT update recency (use `tlb_touch` or
    let `translate_virtual_address` do it on an actual access)."""
    return tlb_state["entries"].get(vpn)


def tlb_refill(tlb_state: dict[str, Any], vpn: int, pfn: int, permission: str) -> dict[str, Any]:
    """Insert/replace a translation, mutating `tlb_state` in place.
    Evicts the least-recently-used entry (by `last_used` clock) if the
    TLB is full and `vpn` isn't already resident. Returns
    {evicted_vpn: int | None}."""
    tlb_state["clock"] += 1
    entries = tlb_state["entries"]
    evicted_vpn = None
    if vpn not in entries and len(entries) >= tlb_state["capacity"]:
        evicted_vpn = min(entries, key=lambda v: entries[v]["last_used"])
        del entries[evicted_vpn]
    entries[vpn] = {"pfn": pfn, "permission": permission, "last_used": tlb_state["clock"]}
    return {"evicted_vpn": evicted_vpn}


def tlb_touch(tlb_state: dict[str, Any], vpn: int) -> None:
    """Update recency for a genuine hit, mutating in place."""
    tlb_state["clock"] += 1
    if vpn in tlb_state["entries"]:
        tlb_state["entries"][vpn]["last_used"] = tlb_state["clock"]


def tlb_invalidate_entry(tlb_state: dict[str, Any], vpn: int) -> bool:
    """The generic 'repair a stale/incorrect TLB entry' primitive: drop
    exactly one cached translation, forcing the next access to that page
    to miss and refill from the (corrected) page table. Returns whether
    an entry was actually present to remove."""
    return tlb_state["entries"].pop(vpn, None) is not None


def new_page_table() -> dict[int, dict[str, Any]]:
    return {}


def set_pte(page_table: dict[int, dict[str, Any]], vpn: int, pfn: int | None, present: bool, permission: str = "RW") -> None:
    if present and permission not in _VALID_PERMISSIONS:
        raise ValueError(f"permission must be one of {_VALID_PERMISSIONS}; got {permission!r}.")
    page_table[vpn] = {"pfn": pfn, "present": present, "permission": permission}


def resolve_page_fault(page_table: dict[int, dict[str, Any]], vpn: int, pfn: int, permission: str = "RW") -> None:
    """The page-fault recovery step: the requested page has now been
    brought in and is resident at `pfn`. Mutates the PTE to
    present=True. The caller retries by calling
    `translate_virtual_address` again on the same virtual address."""
    set_pte(page_table, vpn, pfn, present=True, permission=permission)


# --- The one authoritative translation function ----------------------------


def translate_virtual_address(
    virtual_address: int, virtual_address_bits: int, page_size_bytes: int,
    page_table: dict[int, dict[str, Any]], tlb_state: dict[str, Any] | None = None,
    operation: str = "READ",
) -> dict[str, Any]:
    """The one authoritative translation path. Mutates `tlb_state` (a
    genuine hit updates recency; a successful page-table walk refills
    the TLB) exactly as a real lookup would - nothing here is
    reconstructed independently by any caller.

    Returns a full structured trace:
      virtual_address, vpn, offset, vpn_bits, offset_bits,
      tlb_used (bool), tlb_hit (bool | None), pte (dict | None),
      present (bool | None), permission (str | None),
      permission_ok (bool | None), pfn (int | None),
      physical_address (int | None), fault_type (None | "page_fault" |
      "protection_violation"), path_taken (list[str])
    """
    if operation not in _VALID_OPERATIONS:
        raise ValueError(f"operation must be one of {_VALID_OPERATIONS}; got {operation!r}.")
    split = split_virtual_address(virtual_address, virtual_address_bits, page_size_bytes)
    vpn, offset, offset_bits = split["vpn"], split["offset"], split["offset_bits"]

    path: list[str] = []
    tlb_used = tlb_state is not None
    tlb_hit = None
    pte = None
    pfn = None
    permission = None

    if tlb_used:
        cached = tlb_lookup(tlb_state, vpn)
        if cached is not None:
            tlb_hit = True
            tlb_touch(tlb_state, vpn)
            pfn = cached["pfn"]
            permission = cached["permission"]
            path.append("tlb_hit")
        else:
            tlb_hit = False
            path.append("tlb_miss")

    if pfn is None:
        pte = page_table.get(vpn)
        present = bool(pte and pte.get("present"))
        path.append("page_table_walk")
        if not present:
            return {
                "virtual_address": virtual_address, "vpn": vpn, "offset": offset,
                "vpn_bits": split["vpn_bits"], "offset_bits": offset_bits,
                "tlb_used": tlb_used, "tlb_hit": tlb_hit, "pte": pte, "present": False,
                "permission": None, "permission_ok": None, "pfn": None, "physical_address": None,
                "fault_type": "page_fault", "path_taken": path + ["page_fault"],
            }
        pfn = pte["pfn"]
        permission = pte["permission"]
        if tlb_used:
            tlb_refill(tlb_state, vpn, pfn, permission)
            path.append("tlb_refill")

    permission_ok = permission_allows(permission, operation)
    physical_address = compose_physical_address(pfn, offset, offset_bits)
    fault_type = None if permission_ok else "protection_violation"
    path.append("translation_complete" if permission_ok else "protection_violation")

    return {
        "virtual_address": virtual_address, "vpn": vpn, "offset": offset,
        "vpn_bits": split["vpn_bits"], "offset_bits": offset_bits,
        "tlb_used": tlb_used, "tlb_hit": tlb_hit, "pte": pte, "present": True,
        "permission": permission, "permission_ok": permission_ok, "pfn": pfn,
        "physical_address": physical_address, "fault_type": fault_type, "path_taken": path,
    }


# --- Performance ------------------------------------------------------


def tlb_hit_path_time(tlb_lookup_time: float, memory_time: float) -> float:
    """TLB hit path: TLB lookup, then the (already-resolved) memory
    access. tlb_lookup_time + memory_time."""
    _require_nonnegative("tlb_lookup_time", tlb_lookup_time)
    _require_nonnegative("memory_time", memory_time)
    return tlb_lookup_time + memory_time


def tlb_miss_path_time(tlb_lookup_time: float, page_table_time: float, memory_time: float) -> float:
    """TLB miss path: TLB lookup (which misses), one page-table memory
    access to resolve the translation, then the final memory access.
    Teaching model: these three accesses are modeled as happening
    SEQUENTIALLY, never overlapped."""
    _require_nonnegative("page_table_time", page_table_time)
    return tlb_lookup_time + page_table_time + memory_time


def effective_translation_access_time(tlb_hit_rate: float, hit_path_time: float, miss_path_time: float) -> float:
    """EAT = hit_rate * hit_path_time + (1 - hit_rate) * miss_path_time."""
    _require_unit_interval("tlb_hit_rate", tlb_hit_rate)
    return tlb_hit_rate * hit_path_time + (1 - tlb_hit_rate) * miss_path_time


def page_fault_expected_cost(page_fault_rate: float, page_fault_penalty: float) -> float:
    """Expected per-access cost contribution from page faults:
    rate * penalty - the same frequency x cost shape used throughout
    Arc 9."""
    _require_unit_interval("page_fault_rate", page_fault_rate)
    _require_nonnegative("page_fault_penalty", page_fault_penalty)
    return page_fault_rate * page_fault_penalty


def effective_memory_access_time(
    tlb_hit_rate: float, tlb_lookup_time: float, page_table_time: float,
    cache_hit_rate: float, cache_time: float, memory_time: float,
    page_fault_rate: float = 0.0, page_fault_penalty: float = 0.0,
) -> dict[str, Any]:
    """The Arc 10 integrated effective access time - built from THREE
    already-established, separately-computed pieces, never one
    monolithic hand-derived formula:
      1. translation_time: the TLB-hit/TLB-miss composition above.
      2. data_access_time: Arc 7's own AMAT (`cache_model.amat`) for the
         actual data access, reusing that function directly.
      3. fault_contribution: Arc 9's own frequency x penalty shape,
         applied to the rare page-fault event.
    total = translation_time + data_access_time + fault_contribution.
    Teaching model: translation and data access are modeled as
    sequential (translation fully completes before the data access
    begins) - never overlapped/pipelined here.
    """
    hit_path = tlb_lookup_time  # translation-only hit cost (data access counted separately below)
    miss_path = tlb_lookup_time + page_table_time
    translation_time = effective_translation_access_time(tlb_hit_rate, hit_path, miss_path)
    data_access_time = _cache_amat(cache_time, 1 - cache_hit_rate, memory_time)
    fault_contribution = page_fault_expected_cost(page_fault_rate, page_fault_penalty)
    total = translation_time + data_access_time + fault_contribution
    return {
        "translation_time": translation_time, "data_access_time": data_access_time,
        "fault_contribution": fault_contribution, "total": total,
    }
