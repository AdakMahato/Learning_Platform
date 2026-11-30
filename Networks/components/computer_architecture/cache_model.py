"""The authoritative Arc 7 cache model.

Every Arc 7 visualization, every worked numerical example, and every test
derives its address decomposition, hit/miss decision, replacement choice,
miss classification, and performance number from THIS module - never
re-derived independently in a mission or a component file.

============================================================
TEACHING MEMORY MODEL (documented once, referenced everywhere)
============================================================

ADDRESSING: byte-addressed. An address is a plain non-negative integer;
`address_width` bits are assumed to be enough to name every address this
arc's examples use (never assumed universal - each mission states its own
address width explicitly).

CACHE ORGANIZATION: `cache_capacity_bytes` total data capacity, divided
into `block_size_bytes`-sized blocks. `num_lines = capacity / block_size`.
`associativity` (an integer, or "full" for fully associative) groups those
lines into `num_sets = num_lines / associativity` sets - direct-mapped is
simply associativity=1 (num_sets == num_lines), fully associative is
associativity == num_lines (num_sets == 1).

ADDRESS DECOMPOSITION: offset_bits = log2(block_size_bytes); index_bits =
log2(num_sets); tag_bits = address_width - index_bits - offset_bits.
block_number = address // block_size_bytes; offset = address %
block_size_bytes; set_index = block_number % num_sets; tag = block_number
// num_sets.

LOOKUP: given an address, decompose it, then within the addressed SET,
compare the tag against every VALID way's stored tag. A matching valid
way is a HIT; otherwise a MISS.

REPLACEMENT (on a miss, when the set has no invalid/free way): LRU evicts
the way least recently touched (read or written) in that set; FIFO evicts
the way that has been resident longest, regardless of recent access;
random picks uniformly among the set's ways (seeded, for reproducible
teaching examples).

MISS CLASSIFICATION (the classic three Cs): a miss on block B is
COMPULSORY if B has never been referenced by this workload before, at
all. Otherwise it is a CAPACITY miss if an idealized, fully-associative
cache with the SAME total number of lines (and the same replacement
policy) would ALSO miss on this exact reference (i.e., not enough total
capacity, independent of mapping). Otherwise (not compulsory, and the
same-capacity fully-associative cache would have hit) it is a CONFLICT
miss - the real cache's limited associativity, not a genuine capacity or
first-reference problem, caused this specific miss.

WRITE POLICIES: WRITE-THROUGH writes every store to the cache line AND
immediately to memory, in the same step - the cache line is never dirty.
WRITE-BACK writes only to the cache line, sets that line's DIRTY bit, and
defers the actual memory update until that line is evicted (at which
point, if dirty, its data is written back to memory before being
overwritten). WRITE-ALLOCATE loads the missed block into the cache before
completing a write miss (so a subsequent access to it can hit);
NO-WRITE-ALLOCATE writes a missed store straight to memory without ever
placing that block in the cache.

PERFORMANCE: AMAT = hit_time + miss_rate * miss_penalty. Multilevel AMAT
(L1 backed by L2 backed by memory) = T_L1 + MR_L1 * (T_L2 + MR_L2_local *
T_memory), where MR_L2_local is L2's LOCAL miss rate (misses in L2,
counted only among the accesses that actually reached L2 - i.e., L1's
own misses - never the fraction of all CPU accesses). CPI's memory
contribution = (fraction of instructions that access memory) * miss_rate
* miss_penalty_in_cycles, added onto Arc 6's own CPI_effective model.
"""

from __future__ import annotations

import math
import random
from typing import Any

# --- Configuration -----------------------------------------------------


def make_config(
    *,
    address_width: int = 10,
    cache_capacity_bytes: int = 64,
    block_size_bytes: int = 4,
    associativity: int | str = 1,
    replacement_policy: str = "LRU",
    write_policy: str = "write-through",
    write_miss_policy: str = "write-allocate",
) -> dict[str, Any]:
    """Build a cache configuration and immediately compute every derived
    quantity (lines, sets, field widths) from the four real inputs -
    never asked for separately, never duplicated elsewhere."""
    num_lines = cache_capacity_bytes // block_size_bytes if block_size_bytes else 0
    assoc = num_lines if associativity == "full" else associativity
    num_sets = (num_lines // assoc) if assoc else 0
    offset_bits = int(math.log2(block_size_bytes)) if block_size_bytes > 0 else 0
    index_bits = int(math.log2(num_sets)) if num_sets > 0 else 0
    tag_bits = address_width - index_bits - offset_bits
    config = {
        "address_width": address_width,
        "cache_capacity_bytes": cache_capacity_bytes,
        "block_size_bytes": block_size_bytes,
        "associativity": assoc,
        "associativity_label": "fully associative" if associativity == "full" else (
            "direct-mapped" if assoc == 1 else f"{assoc}-way set associative"
        ),
        "replacement_policy": replacement_policy,
        "write_policy": write_policy,
        "write_miss_policy": write_miss_policy,
        "num_lines": num_lines,
        "num_sets": num_sets,
        "offset_bits": offset_bits,
        "index_bits": index_bits,
        "tag_bits": tag_bits,
    }
    config["validation"] = validate_config(config)
    return config


def validate_config(config: dict[str, Any]) -> dict[str, Any]:
    """Real, learner-readable validation - never a raw exception. Returns
    {"valid": bool, "errors": [str, ...]}."""
    errors = []
    cap, blk, assoc = config["cache_capacity_bytes"], config["block_size_bytes"], config["associativity"]
    aw = config["address_width"]

    def is_pow2(n: int) -> bool:
        return n > 0 and (n & (n - 1)) == 0

    if not is_pow2(blk):
        errors.append(f"Block size ({blk} B) must be a power of 2.")
    if not is_pow2(cap):
        errors.append(f"Cache capacity ({cap} B) must be a power of 2.")
    if blk > cap:
        errors.append(f"Block size ({blk} B) cannot be larger than the whole cache's capacity ({cap} B).")
    if blk > 0 and cap % blk != 0:
        errors.append(f"Cache capacity ({cap} B) must divide evenly by block size ({blk} B).")
    num_lines = cap // blk if blk else 0
    if assoc > num_lines:
        errors.append(f"Associativity ({assoc}-way) cannot exceed the total number of cache lines ({num_lines}).")
    if assoc > 0 and num_lines % assoc != 0:
        errors.append(f"The number of lines ({num_lines}) must divide evenly by the associativity ({assoc}-way) into whole sets.")
    if not is_pow2(assoc) and assoc != num_lines:
        errors.append(f"Associativity ({assoc}-way) must be a power of 2 (1, 2, 4, 8, ...) for this teaching model's index-bit derivation.")
    num_sets = (num_lines // assoc) if assoc else 0
    offset_bits = int(math.log2(blk)) if blk > 0 else 0
    index_bits = int(math.log2(num_sets)) if num_sets > 0 else 0
    if offset_bits + index_bits > aw:
        errors.append(f"Offset bits ({offset_bits}) + index bits ({index_bits}) exceed the address width ({aw} bits) - no room left for a tag.")
    return {"valid": len(errors) == 0, "errors": errors}


# --- Address decomposition ----------------------------------------------


def decompose_address(address: int, config: dict[str, Any]) -> dict[str, Any]:
    """The single, authoritative address-decomposition function. Every
    tag/index/offset shown anywhere in Arc 7 comes from here."""
    blk = config["block_size_bytes"]
    num_sets = config["num_sets"]
    aw = config["address_width"]
    block_number = address // blk
    offset = address % blk
    set_index = block_number % num_sets if num_sets else 0
    tag = block_number // num_sets if num_sets else block_number
    return {
        "address": address,
        "address_bin": format(address, f"0{aw}b"),
        "block_number": block_number,
        "offset": offset,
        "offset_bin": format(offset, f"0{config['offset_bits']}b") if config["offset_bits"] else "",
        "set_index": set_index,
        "index_bin": format(set_index, f"0{config['index_bits']}b") if config["index_bits"] else "",
        "tag": tag,
        "tag_bin": format(tag, f"0{config['tag_bits']}b") if config["tag_bits"] > 0 else "",
    }


# --- Cache state ----------------------------------------------------------


def new_state(config: dict[str, Any]) -> dict[str, Any]:
    ways_per_set = config["associativity"]
    sets = [
        [{"valid": False, "tag": None, "dirty": False, "last_used": -1, "insert_order": -1} for _ in range(ways_per_set)]
        for _ in range(config["num_sets"])
    ]
    return {"sets": sets, "clock": 0, "seen_blocks": set()}


def _choose_victim(ways: list[dict], policy: str, rng: random.Random | None) -> int:
    for i, w in enumerate(ways):
        if not w["valid"]:
            return i
    if policy == "LRU":
        return min(range(len(ways)), key=lambda i: ways[i]["last_used"])
    if policy == "FIFO":
        return min(range(len(ways)), key=lambda i: ways[i]["insert_order"])
    rng = rng or random
    return rng.randrange(len(ways))


def access(
    state: dict[str, Any], config: dict[str, Any], address: int, *,
    is_write: bool = False, rng: random.Random | None = None,
) -> dict[str, Any]:
    """One real memory access against `state`, mutating it in place, and
    returning a full evidence trace: decomposition, hit/miss, which way,
    any eviction (and whether a write-back was needed), and the miss
    classification (compulsory only - capacity/conflict require the
    workload-level shadow simulation in `run_workload`)."""
    state["clock"] += 1
    d = decompose_address(address, config)
    ways = state["sets"][d["set_index"]]
    hit_way = next((i for i, w in enumerate(ways) if w["valid"] and w["tag"] == d["tag"]), None)
    trace: dict[str, Any] = {"decomposition": d, "hit": hit_way is not None, "way": hit_way, "evicted": None, "compulsory": d["block_number"] not in state["seen_blocks"]}
    state["seen_blocks"].add(d["block_number"])

    if hit_way is not None:
        ways[hit_way]["last_used"] = state["clock"]
        if is_write:
            if config["write_policy"] == "write-back":
                ways[hit_way]["dirty"] = True
            # write-through: cache updated AND memory updated immediately (memory not modeled beyond this fact)
        trace["dirty_after"] = ways[hit_way]["dirty"]
        return trace

    # miss
    if is_write and config["write_miss_policy"] == "no-write-allocate":
        trace["allocated"] = False
        return trace

    victim = _choose_victim(ways, config["replacement_policy"], rng)
    victim_way = ways[victim]
    if victim_way["valid"] and victim_way["dirty"]:
        trace["evicted"] = {"way": victim, "tag": victim_way["tag"], "written_back": True}
    elif victim_way["valid"]:
        trace["evicted"] = {"way": victim, "tag": victim_way["tag"], "written_back": False}
    ways[victim] = {
        "valid": True, "tag": d["tag"],
        "dirty": bool(is_write and config["write_policy"] == "write-back"),
        "last_used": state["clock"],
        "insert_order": state["clock"],
    }
    trace["way"] = victim
    trace["allocated"] = True
    trace["dirty_after"] = ways[victim]["dirty"]
    return trace


def run_workload(addresses: list[int], config: dict[str, Any], writes: set[int] | None = None) -> dict[str, Any]:
    """Run a full address sequence through a fresh cache built from
    `config`, AND, in parallel, through a same-total-capacity
    fully-associative LRU shadow cache, to classify every miss as
    compulsory, capacity, or conflict using the standard method: a miss
    is compulsory if the block was never referenced before; otherwise
    capacity if the shadow (same total lines, fully associative) cache
    also misses; otherwise conflict."""
    writes = writes or set()
    real_state = new_state(config)
    shadow_config = dict(config)
    shadow_config["associativity"] = config["num_lines"]
    shadow_config["num_sets"] = 1
    shadow_config["index_bits"] = 0
    shadow_config["tag_bits"] = config["address_width"] - config["offset_bits"]
    shadow_config["replacement_policy"] = "LRU"
    shadow_state = new_state(shadow_config)

    records = []
    hits = 0
    for addr in addresses:
        is_write = addr in writes
        real_trace = access(real_state, config, addr, is_write=is_write)
        shadow_trace = access(shadow_state, shadow_config, addr, is_write=is_write)
        classification = None
        if not real_trace["hit"]:
            if real_trace["compulsory"]:
                classification = "compulsory"
            elif not shadow_trace["hit"]:
                classification = "capacity"
            else:
                classification = "conflict"
        else:
            hits += 1
        records.append({"address": addr, "is_write": is_write, "trace": real_trace, "classification": classification})

    n = len(addresses)
    return {
        "records": records, "final_state": real_state, "config": config,
        "hits": hits, "misses": n - hits, "hit_rate": hits / n if n else 0.0, "miss_rate": (n - hits) / n if n else 0.0,
        "compulsory": sum(1 for r in records if r["classification"] == "compulsory"),
        "capacity": sum(1 for r in records if r["classification"] == "capacity"),
        "conflict": sum(1 for r in records if r["classification"] == "conflict"),
    }


# --- Locality classification (Experience 7.1) ----------------------------


def classify_locality(addresses: list[int]) -> dict[str, Any]:
    """Real, computed classification of an access sequence's own
    locality - never asserted, always derived from the actual addresses."""
    if len(addresses) < 2:
        return {"spatial": False, "temporal": False}
    diffs = [abs(addresses[i + 1] - addresses[i]) for i in range(len(addresses) - 1)]
    spatial = sum(1 for d in diffs if 0 < d <= 4) >= max(1, len(diffs) // 2)
    seen_counts: dict[int, int] = {}
    for a in addresses:
        seen_counts[a] = seen_counts.get(a, 0) + 1
    temporal = any(c >= 2 for c in seen_counts.values()) and len(set(addresses)) < len(addresses)
    return {"spatial": spatial, "temporal": temporal, "diffs": diffs, "repeat_counts": seen_counts}


# --- Performance model (AMAT / multilevel AMAT / CPI contribution) -------


def amat(hit_time: float, miss_rate: float, miss_penalty: float) -> float:
    """AMAT = hit_time + miss_rate * miss_penalty."""
    return hit_time + miss_rate * miss_penalty


def amat_multilevel(t_l1: float, mr_l1: float, t_l2: float, mr_l2_local: float, t_memory: float) -> float:
    """AMAT = T_L1 + MR_L1 * (T_L2 + MR_L2_local * T_memory). MR_L2_local
    is L2's own LOCAL miss rate (of the accesses that reach L2, i.e. L1's
    misses) - never the fraction of ALL CPU accesses."""
    return t_l1 + mr_l1 * (t_l2 + mr_l2_local * t_memory)


def cpi_memory_contribution(mem_instr_fraction: float, miss_rate: float, miss_penalty_cycles: float) -> float:
    """Extra cycles per instruction from memory stalls:
    mem_instr_fraction * miss_rate * miss_penalty_cycles."""
    return mem_instr_fraction * miss_rate * miss_penalty_cycles


def storage_overhead_bits(num_lines: int, block_size_bytes: int, tag_bits: int, *, dirty: bool = False) -> dict[str, int]:
    """Real cache storage accounting: data bits + per-line metadata
    (valid + tag [+ dirty]) - never hidden."""
    data_bits = num_lines * block_size_bytes * 8
    per_line_metadata = 1 + tag_bits + (1 if dirty else 0)  # valid + tag [+ dirty]
    metadata_bits = num_lines * per_line_metadata
    return {"data_bits": data_bits, "metadata_bits": metadata_bits, "total_bits": data_bits + metadata_bits, "per_line_metadata_bits": per_line_metadata}
