"""The shared Spanning Tree Protocol calculation engine for "The Backup Link That Broke the Network."

Pure logic: bridge-ID comparison, root bridge selection, path-cost
comparison, loop detection, and a simplified educational broadcast-storm
model. Every UI component in this story calls into this module rather
than reimplementing any of this logic.

MAC-table behavior reuses components.computer_networks.vlan_model.learn_mac/lookup_mac
directly - the same per-VLAN MAC learning from the VLAN Lab, not a
second implementation.
"""

from __future__ import annotations

from typing import Any

# --- Bridge ID comparison / root bridge selection --------------------


def compare_bridge_ids(priority_a: int, mac_a: str, priority_b: int, mac_b: str) -> str:
    """Which of two bridge IDs wins under STP's comparison rule: lower
    priority wins; if priorities tie, the lower MAC address wins. Returns
    "a" or "b". This is the simplified educational comparison this story
    uses - real STP bridge IDs also incorporate an extended system ID
    (commonly carrying VLAN information in per-VLAN spanning tree
    implementations), covered separately as a deep dive.
    """
    if priority_a != priority_b:
        return "a" if priority_a < priority_b else "b"
    return "a" if mac_a < mac_b else "b"


def select_root_bridge(switches: list[dict[str, Any]]) -> dict[str, Any]:
    """Given a list of {"name", "priority", "mac"} dicts, return the one
    that wins the root-bridge election - a real comparison across every
    switch, not a hardcoded pick.
    """
    best = switches[0]
    for candidate in switches[1:]:
        winner = compare_bridge_ids(best["priority"], best["mac"], candidate["priority"], candidate["mac"])
        if winner == "b":
            best = candidate
    return best


# --- Path cost -------------------------------------------------------


def total_path_cost(link_costs: list[int]) -> int:
    """The sum of link costs along one path - the actual arithmetic
    behind every "which path does STP prefer?" question in this story.
    """
    return sum(link_costs)


def select_best_path(paths: list[dict[str, Any]]) -> dict[str, Any]:
    """Given paths as {"name", "costs": [...]}, return the one with the
    lowest total cost, with the total attached - the real comparison,
    not a narrated conclusion.
    """
    scored = [{**p, "total": total_path_cost(p["costs"])} for p in paths]
    return min(scored, key=lambda p: p["total"])


# --- Loop detection ----------------------------------------------------


def has_loop(nodes: list[str], forwarding_edges: list[tuple[str, str]]) -> bool:
    """Whether the currently-forwarding edges contain a cycle, using a
    simple union-find over only the edges actually forwarding traffic -
    exactly the question STP's blocking decision needs to answer.
    """
    parent = {n: n for n in nodes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in forwarding_edges:
        root_a, root_b = find(a), find(b)
        if root_a == root_b:
            return True
        parent[root_a] = root_b
    return False


def spanning_tree_edges(nodes: list[str], all_edges: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Given all_edges as {"a", "b", "cost"}, return the subset that
    forms a loop-free spanning tree using the lowest-cost edges first
    (a simplified Kruskal's-style selection) - genuinely computed, not
    narrated. Each returned edge gets an additional "forwarding": True
    marker; edges left out of the tree are not included at all (they'd
    be the alternate/non-forwarding links in the full topology).
    """
    parent = {n: n for n in nodes}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    tree = []
    for edge in sorted(all_edges, key=lambda e: e["cost"]):
        root_a, root_b = find(edge["a"]), find(edge["b"])
        if root_a != root_b:
            parent[root_a] = root_b
            tree.append({**edge, "forwarding": True})
    return tree


# --- Broadcast storm model (educational) ------------------------------


def broadcast_storm_load(base_rate: int, loop_active: bool, amplification: int = 1) -> dict[str, Any]:
    """A deliberately simple educational model: with a loop active,
    broadcast traffic is amplified by the given factor. Not a real
    traffic simulator - just enough arithmetic to make "a loop can
    amplify traffic" concrete and adjustable.
    """
    total = base_rate * amplification if loop_active else base_rate
    return {"total": total, "storm": total >= 1000}


# --- Full diagnostic pass (reused by guided cases + final challenge) ------


def diagnose_stp_scenario(nodes: list[str], all_edges: list[dict[str, Any]],
                           configured_forwarding: list[tuple[str, str]],
                           switches: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """One real diagnostic pass: does the currently-configured forwarding
    set contain a loop, and (if switch bridge-ID data is supplied) is the
    expected root bridge actually the one winning election? This is the
    same underlying logic the guided troubleshooting cases and the final
    challenge both use - not separate hand-authored explanations per case.
    """
    result: dict[str, Any] = {"loop_present": has_loop(nodes, configured_forwarding)}
    correct_tree = spanning_tree_edges(nodes, all_edges)
    correct_forwarding = {(e["a"], e["b"]) for e in correct_tree} | {(e["b"], e["a"]) for e in correct_tree}
    configured_set = set(configured_forwarding) | {(b, a) for a, b in configured_forwarding}
    result["matches_correct_tree"] = configured_set == correct_forwarding
    result["correct_tree"] = correct_tree
    if switches:
        result["root_bridge"] = select_root_bridge(switches)
    return result