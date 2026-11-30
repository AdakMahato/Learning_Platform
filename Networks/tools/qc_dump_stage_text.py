"""Dump every stage of a mission range as reviewable Markdown (learner text, controls, options, answer contract, hints, reveal, feedback)."""
import json
import sys

sys.path.insert(0, ".")
from components.quantum_computing import qc_content


def main(arc, out):
    L = []
    for m in range(1, 9):
        d = qc_content.load_mission(f"QC{arc}-M{m}")
        L.append(f"\n# MISSION QC{arc}-M{m}: {d['mission'] if isinstance(d['mission'], str) else json.dumps(d['mission'], ensure_ascii=False)[:300]}")
        L.append(f"worked_example: {json.dumps(d.get('worked_example'), ensure_ascii=False)[:1500]}")
        L.append(f"misconceptions: {json.dumps(d.get('misconceptions'), ensure_ascii=False)[:800]}")
        for s in d["stages"]:
            L.append(f"\n## {s['id']} [{s['cls']}] {s['title']}")
            L.append("TEACHING:\n" + s.get("teaching", ""))
            L.append("INTERACTION: " + json.dumps(s["interaction"], ensure_ascii=False))
            if "gate" in s:
                L.append("GATE (answer contract, hints, reveal): " + json.dumps(s["gate"], ensure_ascii=False))
            extra = {k: v for k, v in s.items() if k not in ("id", "cls", "title", "teaching", "interaction", "gate")}
            if extra:
                L.append("OTHER: " + json.dumps(extra, ensure_ascii=False))
    open(out, "w", encoding="utf-8").write("\n".join(L))


main(int(sys.argv[1]), sys.argv[2])
