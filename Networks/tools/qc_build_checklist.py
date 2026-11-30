"""Builds the Batch 1 stage checklist (200 rows) from the approved design files. Read-only on the designs."""
import csv, pathlib, re, sys

D = pathlib.Path("docs/course_design/quantum_computing")
OUT = D / "implementation" / "batch1" / "BATCH1_STAGE_CHECKLIST.csv"
ARCS = {0: "UCS619_ARC0_DESIGN_CONTRACTED.md", 1: "UCS619_ARC1_DESIGN_CONTRACTED.md", 2: "UCS619_ARC2_DESIGN_REVISED_CONTRACTED.md", 3: "UCS619_ARC3_DESIGN_REVISED.md"}
cls = {}
for l in (D / "UCS619_BATCH1_ASSESSMENT_CONTRACTS_QC0_QC2.md").read_text(encoding="utf-8").splitlines():
    m = re.match(r"\| (QC[0-2]-M\d-S\d+) \| (\w) \|", l)
    if m:
        cls[m.group(1)] = m.group(2)
L3 = (D / ARCS[3]).read_text(encoding="utf-8").splitlines()
start = next(i for i, l in enumerate(L3) if l.startswith("## 10. Implementation-ready"))
gates3 = {m.group(1) for l in L3[start:] if (m := re.match(r"\| `?(QC3-M\d-S\d+)`? \|", l))}
rows = []
for a, fn in ARCS.items():
    for l in (D / fn).read_text(encoding="utf-8").splitlines():
        m = re.match(r"\| `(QC%d-M(\d)-S(\d+))` (.*?) \| (.*?) \| (.*?) \| (.*) \|$" % a, l)
        if not m:
            continue
        sid = m.group(1)
        c = cls.get(sid) or ("G" if sid in gates3 else ("O" if m.group(7).lstrip().startswith("Optional") else "F"))
        rows.append({"stage_id": sid, "arc": f"QC{a}", "mission": f"QC{a}-M{m.group(2)}", "stage_type": m.group(4).strip(),
                     "teaching_and_action": m.group(5).strip(), "interaction_contract": m.group(6).strip(), "evidence_gate_text": m.group(7).strip(),
                     "assessment_class": c, "implemented": "no", "content_file": ""})
assert len(rows) == 200 and len({r["stage_id"] for r in rows}) == 200, len(rows)
impl = {p.stem for p in pathlib.Path("courses/quantum_computing/content").glob("qc?_m?.yaml")}
import yaml
for r in rows:
    f = f"{r['mission'][:3].lower()}_{r['mission'][4:].lower()}"
    if f in impl:
        data = yaml.safe_load(pathlib.Path(f"courses/quantum_computing/content/{f}.yaml").read_text(encoding="utf-8"))
        if r["stage_id"] in {s["id"] for s in data["stages"]}:
            r["implemented"] = "content+renderer (browser QA NOT RUN)"
            r["content_file"] = f"courses/quantum_computing/content/{f}.yaml"
OUT.parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
import collections
print(len(rows), collections.Counter(r["assessment_class"] for r in rows), sum(r["implemented"] != "no" for r in rows))
