"""Depth stage CC10-M6-D1: structure mapping, as against word similarity.

A source domain (the cooling-water loop) and three possible target domains are written as typed relations between objects, plus two *higher-order* relations that say how one relation bears on
another. A mapping sends each source object to a distinct target object. Its score counts the source relations whose mapped arguments form a relation of the same name in the target (first-order
matches) and the higher-order relations whose two component relations were both matched (systematicity). The exhaustive search tries every one-to-one mapping. A word-similarity mapping pairs
objects whose names share a word. Everything is a small hand-built fixture; this is a teaching model of structure mapping, not a claim about how people or any system find analogies."""

from __future__ import annotations

from itertools import permutations

SOURCE = {"name": "Cooling-water loop", "objects": ("pump", "pipe", "valve", "tank"),
          "rels": (("drives", "pump", "pipe"), ("feeds", "pipe", "tank"), ("limits", "valve", "pipe"), ("returns", "tank", "pump")),
          "higher": (("causes", 0, 1), ("reduces", 2, 1))}              # indices into rels: the push causes the delivery; the restriction reduces the delivery
TARGETS = {
    "circuit": {"name": "Control-cabinet circuit", "objects": ("capacitor", "battery", "wire", "resistor"),
                "rels": (("drives", "battery", "wire"), ("feeds", "wire", "capacitor"), ("limits", "resistor", "wire"), ("returns", "capacitor", "battery")),
                "higher": (("causes", 0, 1), ("reduces", 2, 1))},
    "roster": {"name": "Pump-house roster", "objects": ("pump-crew", "pipe-crew", "valve-crew", "tank-crew"),
               "rels": (("drives", "valve-crew", "tank-crew"), ("feeds", "pipe-crew", "pump-crew"), ("limits", "tank-crew", "valve-crew"), ("returns", "pipe-crew", "tank-crew")),
               "higher": ()},
    "reversed": {"name": "Reversed circuit", "objects": ("capacitor", "battery", "wire", "resistor"),
                 "rels": (("drives", "battery", "wire"), ("feeds", "capacitor", "wire"), ("limits", "resistor", "wire"), ("returns", "battery", "capacitor")),
                 "higher": (("causes", 0, 1), ("reduces", 2, 1))},
}
ORDER = tuple(TARGETS)


def rel_text(r: tuple) -> str:
    return f"{r[0]}({r[1]}, {r[2]})"


def score(mapping: dict, target_key: str) -> dict:
    """Score one mapping (source object -> target object, one-to-one) against a target."""
    tgt = TARGETS[target_key]
    if sorted(mapping) != sorted(SOURCE["objects"]) or len(set(mapping.values())) != len(mapping) or any(v not in tgt["objects"] for v in mapping.values()):
        raise ValueError("a mapping must send every source object to a different object of the target")
    tr = set(tgt["rels"])
    th = set(tgt["higher"])
    kept = [i for i, r in enumerate(SOURCE["rels"]) if (r[0], mapping[r[1]], mapping[r[2]]) in tr]
    higher = [j for j, h in enumerate(SOURCE["higher"]) if h[1] in kept and h[2] in kept and h in th]
    return {"kept": kept, "higher": higher, "first_order": len(kept), "systematic": len(higher), "total": len(kept) + len(higher),
            "max_total": len(SOURCE["rels"]) + len(SOURCE["higher"]), "rows": [{"relation": rel_text(r), "mapped": rel_text((r[0], mapping[r[1]], mapping[r[2]])), "preserved": i in kept} for i, r in enumerate(SOURCE["rels"])]}


def best_mappings(target_key: str) -> dict:
    """Exhaustive search over every one-to-one mapping; the best total score, how many mappings reach it and the first such mappings in a fixed order."""
    tgt = TARGETS[target_key]
    best, found, count = -1, [], 0
    for perm in permutations(tgt["objects"], len(SOURCE["objects"])):
        m = dict(zip(SOURCE["objects"], perm))
        s = score(m, target_key)["total"]
        count += 1
        if s > best:
            best, found = s, [m]
        elif s == best:
            found.append(m)
    return {"count": count, "best_total": best, "best": found}


def word_mapping(target_key: str) -> dict:
    """Pair a source object with the target object whose name contains it as a word (split at '-'); the rest are paired in listed order. Ignores every relation."""
    tgt = TARGETS[target_key]
    m, used = {}, set()
    for s in SOURCE["objects"]:
        hit = next((t for t in tgt["objects"] if s in t.split("-") and t not in used), None)
        if hit:
            m[s] = hit
            used.add(hit)
    left = [t for t in tgt["objects"] if t not in used]
    for s in SOURCE["objects"]:
        if s not in m:
            m[s] = left.pop(0)
    return m


def strength(total: int, max_total: int) -> str:
    x = total / max_total
    return "strong" if x >= 1 else "usable with caution" if x >= 0.8 else "weak" if x >= 0.5 else "reject"


def inferences(mapping: dict, target_key: str) -> list[str]:
    """Source relations that found no counterpart, restated for the target: claims the analogy suggests but does not prove."""
    s = score(mapping, target_key)
    return [rel_text((r[0], mapping[r[1]], mapping[r[2]])) for i, r in enumerate(SOURCE["rels"]) if i not in s["kept"]]
