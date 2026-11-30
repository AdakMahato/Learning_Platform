"""Arc 10 layout-equivalence tests: the CANONICAL contract (identical locations) versus the VALID REPRESENTATION contract (validator-valid AND the canonical layout up to
an injective renaming of cells). Each case states by hand whether a candidate is canonical, a valid equivalent, or neither, and the independent reference agrees.

Run via:
    python -m components.compiler_construction.cc_arc10_equivalence_tests
"""

from __future__ import annotations

import itertools

from components.compiler_construction import cc_arc10_equivalence as EQ
from components.compiler_construction import cc_arc10_fixtures as F
from components.compiler_construction import cc_arc10_profile as RP
from components.compiler_construction import cc_arc10_ui as ui
from components.compiler_construction.cc_arc10_model import HEAP, parse_location
from components.compiler_construction.cc_arc10_reference_model_tests import RefStorage, ref_layout_equivalent
from components.compiler_construction.cc_arc7_test_kit import Checker

c = Checker("arc10 equivalence")
CASES = 0


def rt(pid: str):
    return RP.build_runtime(F.source_of(pid))


def mv(sm, owner: str, text: str, region: str = "STACK"):
    return sm.with_object(sm.by_owner(owner).moved(parse_location(text, region)))


def lay(sm) -> dict:
    return {o.owner_id: (o.location.kind, o.location.frame, o.location.index, o.location.region, o.type, o.scope_id) for o in sm.objects}


def verdict(pid: str, cand) -> str:
    r = rt(pid)
    if EQ.identical_layout(cand, r.canonical_map) and RP.build_runtime(r.input.source, None, cand).report.valid:
        return "canonical"
    if EQ.valid_equivalent_layout(r.input, cand, r.canonical_map):
        return "equivalent"
    return "neither"


def case(name: str, pid: str, cand, want: str) -> None:
    global CASES
    CASES += 1
    got = verdict(pid, cand)
    ref = RefStorage(F.source_of(pid))
    base = ref.canonical_layout()
    indep_valid = not ref.layout_codes(lay(cand))
    indep = "canonical" if lay(cand) == base and indep_valid else "equivalent" if indep_valid and ref_layout_equivalent(lay(cand), base) else "neither"
    c.check(f"{name}: {want}", got == want and indep == want, f"production {got}, independent {indep}")


alloc = rt("alloc").canonical_map
shadow = rt("shadow").canonical_map
deep = rt("deep_shadow").canonical_map
temps3 = rt("temps3").canonical_map
sib = rt("sibling_blocks").canonical_map

case("the canonical map", "alloc", alloc, "canonical")
case("slots renumbered 5,6,7 in the same order", "alloc", mv(mv(mv(alloc, "S_1", "F0.slot5"), "S_3", "F0.slot6"), "S_5", "F0.slot7"), "equivalent")
case("slots reversed", "alloc", mv(mv(mv(alloc, "S_1", "F0.slot2"), "S_3", "F0.slot1"), "S_5", "F0.slot0"), "equivalent")
case("first two slots swapped", "alloc", mv(mv(alloc, "S_1", "F0.slot1"), "S_3", "F0.slot0"), "equivalent")
case("slots rotated left", "alloc", mv(mv(mv(alloc, "S_1", "F0.slot1"), "S_3", "F0.slot2"), "S_5", "F0.slot0"), "equivalent")
case("slots with gaps (0, 4, 9)", "alloc", mv(mv(alloc, "S_3", "F0.slot4"), "S_5", "F0.slot9"), "equivalent")
case("temporaries shifted by ten", "alloc", alloc.replacing(tuple(o.moved(parse_location(f"F0.temp{o.location.index + 10}")) if o.owner_kind == "TEMPORARY" else o for o in alloc.objects)), "equivalent")
case("temporaries reversed in their cells", "alloc", alloc.replacing(tuple(o.moved(parse_location(f"F0.temp{7 - o.location.index}")) if o.owner_kind == "TEMPORARY" else o for o in alloc.objects)), "equivalent")
case("two temporaries swapped", "alloc", mv(mv(alloc, "t0", "F0.temp1"), "t1", "F0.temp0"), "equivalent")
case("symbols and temporaries both renamed", "alloc", mv(mv(mv(mv(mv(alloc, "S_1", "F0.slot3"), "S_3", "F0.slot5"), "S_5", "F0.slot1"), "t0", "F0.temp8"), "t1", "F0.temp9"), "equivalent")
case("a symbol sharing another's cell", "alloc", mv(alloc, "S_3", "F0.slot0"), "neither")
case("two temporaries sharing a cell", "alloc", mv(alloc, "t2", "F0.temp3"), "neither")
case("a symbol in the temporary area", "alloc", mv(alloc, "S_1", "F0.temp9"), "neither")
case("a temporary in the source area", "alloc", mv(alloc, "t0", "F0.slot9"), "neither")
case("a symbol in a frame that does not exist", "alloc", mv(alloc, "S_1", "F1.slot0"), "neither")
case("a symbol in the heap", "alloc", mv(alloc, "S_1", "F0.slot0", HEAP), "neither")
case("a wrong type", "alloc", alloc.with_object(alloc.by_owner("S_1").retyped("bool")), "neither")
case("a missing object", "alloc", alloc.without("S_5"), "neither")
case("shadowed pair swapped", "shadow", mv(mv(shadow, "S_1", "F0.slot1"), "S_4", "F0.slot0"), "equivalent")
case("shadowed pair at distant cells", "shadow", mv(mv(shadow, "S_1", "F0.slot7"), "S_4", "F0.slot3"), "equivalent")
case("shadowed pair sharing a cell", "shadow", mv(shadow, "S_4", "F0.slot0"), "neither")
case("deep shadows reversed", "deep_shadow", mv(mv(mv(deep, "S_1", "F0.slot2"), "S_4", "F0.slot1"), "S_7", "F0.slot0"), "equivalent")
case("deep shadows: two of three sharing", "deep_shadow", mv(deep, "S_7", "F0.slot1"), "neither")
case("sibling scopes in separate cells reversed", "sibling_blocks", mv(mv(mv(sib, "S_1", "F0.slot2"), "S_4", "F0.slot1"), "S_9", "F0.slot0"), "equivalent")
case("sibling scopes sharing a cell (no reuse in Arc 10)", "sibling_blocks", mv(sib, "S_9", "F0.slot1"), "neither")
case("temps3 canonical", "temps3", temps3, "canonical")
case("temps3 with two operand temporaries swapped", "temps3", mv(mv(temps3, "t0", "F0.temp1"), "t1", "F0.temp0"), "equivalent")

# the two contracts differ exactly on valid non-canonical layouts
ra = rt("alloc")
swapped = mv(mv(alloc, "S_1", "F0.slot1"), "S_3", "F0.slot0")
CASES += 3
c.check("contracts: a valid non-canonical layout fails the CANONICAL judge and passes the VALID REPRESENTATION judge",
        not ui.judge_mapping(ra, {"S_1": ("F0", "slot1"), "S_3": ("F0", "slot0"), "S_5": ("F0", "slot2")}, ("S_1", "S_3", "S_5"), ui.CANONICAL)["solved"]
        and ui.judge_mapping(ra, {"S_1": ("F0", "slot1"), "S_3": ("F0", "slot0"), "S_5": ("F0", "slot2")}, ("S_1", "S_3", "S_5"), ui.VALID)["solved"])
c.check("contracts: the canonical layout passes both judges", all(ui.judge_mapping(ra, {"S_1": ("F0", "slot0"), "S_3": ("F0", "slot1"), "S_5": ("F0", "slot2")}, ("S_1", "S_3", "S_5"), k)["solved"] for k in (ui.CANONICAL, ui.VALID)))
c.check("contracts: an invalid layout fails both judges", not any(ui.judge_mapping(ra, {"S_1": ("F0", "slot0"), "S_3": ("F0", "slot0"), "S_5": ("F0", "slot2")}, ("S_1", "S_3", "S_5"), k)["solved"] for k in (ui.CANONICAL, ui.VALID)))

# normalization properties
CASES += 6
n0 = EQ.normalize_layout(alloc)
c.check("normalize: cell names are erased (renumbering does not change the shape)", n0 == EQ.normalize_layout(mv(mv(mv(alloc, "S_1", "F0.slot5"), "S_3", "F0.slot6"), "S_5", "F0.slot7")))
c.check("normalize: sharing IS preserved (a collision changes the shape)", n0 != EQ.normalize_layout(mv(alloc, "S_3", "F0.slot0")))
c.check("normalize: owner type is preserved", n0 != EQ.normalize_layout(alloc.with_object(alloc.by_owner("S_1").retyped("bool"))))
c.check("normalize: region is preserved", n0 != EQ.normalize_layout(mv(alloc, "S_1", "F0.slot0", HEAP)))
c.check("normalize: owner kind / area is preserved (a symbol in the temp area differs)", n0 != EQ.normalize_layout(mv(alloc, "S_1", "F0.temp9")))
c.check("normalize: frame identity is preserved unless frames are explicitly renamed", EQ.normalize_layout(mv(alloc, "S_1", "F1.slot0")) != n0 and EQ.normalize_layout(mv(alloc, "S_1", "F1.slot0"), rename_frames=True) != n0)

# exhaustive: every permutation of the three source slots within cells 0..2 is a valid equivalent of alloc; every non-injective assignment is not
perms = list(itertools.permutations(range(3)))
okp = 0
for p in perms:
    cand = mv(mv(mv(alloc, "S_1", f"F0.slot{p[0]}"), "S_3", f"F0.slot{p[1]}"), "S_5", f"F0.slot{p[2]}")
    if verdict("alloc", cand) in ("canonical", "equivalent"):
        okp += 1
CASES += 2
c.check("exhaustive: all 6 permutations of three symbols over three cells are accepted (1 canonical, 5 equivalent)", okp == 6, str(okp))
bad = 0
for p in itertools.product(range(3), repeat=3):
    if len(set(p)) == 3:
        continue
    cand = mv(mv(mv(alloc, "S_1", f"F0.slot{p[0]}"), "S_3", f"F0.slot{p[1]}"), "S_5", f"F0.slot{p[2]}")
    bad += verdict("alloc", cand) == "neither"
c.check("exhaustive: all 21 non-injective assignments are rejected", bad == 21, str(bad))
print(f"\n{CASES} equivalence cases")
c.check("at least 30 equivalence cases ran", CASES >= 30, str(CASES))
c.finish()
