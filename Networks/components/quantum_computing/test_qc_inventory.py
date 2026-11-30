"""Verifies the approved UCS619 Batch 1 design inventory (read-only parse of the design docs)."""
import hashlib
import pathlib
import re
import pytest

D = pathlib.Path(__file__).resolve().parents[2] / "docs" / "course_design" / "quantum_computing"
ARCS = {0: "UCS619_ARC0_DESIGN_CONTRACTED.md", 1: "UCS619_ARC1_DESIGN_CONTRACTED.md",
        2: "UCS619_ARC2_DESIGN_REVISED_CONTRACTED.md", 3: "UCS619_ARC3_DESIGN_REVISED.md"}
CONTRACTS = "UCS619_BATCH1_ASSESSMENT_CONTRACTS_QC0_QC2.md"
GATES = {0: 35, 1: 39, 2: 42, 3: 46}
pytestmark = pytest.mark.skipif(not D.is_dir(), reason="design set not present")


def read(n):
    return (D / n).read_text(encoding="utf-8").split("\n")


def stage_ids(a):
    return {m.group(1) for l in read(ARCS[a]) if (m := re.match(r"\| `(QC%d-M[1-8]-S\d+)`" % a, l))}


def test_design_files_match_published_checksums():
    for line in (D / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 2:
            assert hashlib.sha256((D / parts[-1].lstrip("*")).read_bytes()).hexdigest() == parts[0], parts[-1]


@pytest.mark.parametrize("a", [0, 1, 2, 3])
def test_fifty_unique_stage_ids_per_arc_eight_missions(a):
    ids = stage_ids(a)
    assert len(ids) == 50 and {i.split("-")[1] for i in ids} == {f"M{m}" for m in range(1, 9)}


def test_two_hundred_unique_stage_ids():
    assert len(set().union(*(stage_ids(a) for a in ARCS))) == 200


def contract_types():
    out = {}
    for l in read(CONTRACTS):
        m = re.match(r"\| (QC([0-2])-M\d-S\d+) \| (\w) \|", l)
        if m:
            out[m.group(1)] = m.group(3)
    return out


def test_assessment_contracts_cover_116_gates_and_per_arc_counts():
    t = contract_types()
    g = [k for k, v in t.items() if v == "G"]
    assert len(g) == 116
    assert [sum(1 for k in g if k.startswith(f"QC{a}-")) for a in (0, 1, 2)] == [35, 39, 42]
    assert all(k in stage_ids(int(k[2])) for k in t)


def test_qc3_gate_registry_has_46_gates_all_real_stages():
    L = read(ARCS[3])
    start = next(i for i, l in enumerate(L) if l.startswith("## 10. Implementation-ready completion-gate registry"))
    ids = [m.group(1) for l in L[start:] if (m := re.match(r"\| `?(QC3-M\d-S\d+)`? \|", l))]
    assert len(ids) == len(set(ids)) == GATES[3] and set(ids) <= stage_ids(3)


def test_total_gates_162():
    assert sum(GATES.values()) == 162


def test_stage_checklist_totals_match_the_approved_aggregate():
    import collections, csv
    p = D / "implementation" / "batch1" / "BATCH1_STAGE_CHECKLIST.csv"
    if not p.is_file():
        pytest.skip("checklist not generated")
    rows = list(csv.DictReader(p.open(encoding="utf-8")))
    assert len(rows) == 200 and len({r["stage_id"] for r in rows}) == 200
    assert collections.Counter(r["assessment_class"] for r in rows) == {"G": 162, "F": 32, "O": 3, "H": 3}
    qc3 = collections.Counter(r["assessment_class"] for r in rows if r["arc"] == "QC3")
    assert qc3 == {"G": 46, "F": 3, "O": 1}
