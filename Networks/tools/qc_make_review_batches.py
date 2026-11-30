"""Splits the final-run screenshots into review batches (one markdown list per batch) for individual full-resolution inspection."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.quantum_computing import qc_content  # noqa: E402

run = pathlib.Path(sys.argv[1])
per_batch = int(sys.argv[2]) if len(sys.argv) > 2 else 30
out = run / "review_batches"
out.mkdir(exist_ok=True)
index = []
for vp in ("desktop", "tablet", "phone"):
    d = json.loads((run / vp / "render.json").read_text(encoding="utf-8"))
    items = []
    for a in range(4):
        for m in range(1, 9):
            mid = f"QC{a}-M{m}"
            data = qc_content.load_mission(mid)
            titles = {s["id"]: (s["title"], s["cls"], s["interaction"].get("kind"), s["interaction"].get("lab")) for s in data["stages"]}
            for sid in [s["id"] for s in data["stages"]] + ["completion"]:
                r = d["missions"][mid][sid]
                t = titles.get(sid, ("completion screen", "-", "-", "-"))
                flags = r["check"]
                note = f"plots={flags['plots']} offscreen_nodes={flags['offscreen_nodes']} controls={flags['inputs']} css_height={r['capture']['css_height']}"
                for f in r["capture"]["tiles"]:
                    items.append((f"{vp}/screens/{f}", mid, sid, t[0], t[1], t[2], t[3], note, len(r["capture"]["tiles"])))
    batches = []
    cur = []
    for it in items:
        cur.append(it)
        if len(cur) >= per_batch and it[8] == 1 or len(cur) >= per_batch + 3:
            batches.append(cur); cur = []
    if cur:
        batches.append(cur)
    for i, b in enumerate(batches, 1):
        name = f"{vp}_batch{i:02d}"
        lines = [f"# Review batch {name}: {len(b)} images (viewport {vp})", "", "| # | image (relative to the run directory) | mission | stage | stage title | class | interaction kind / lab | automated DOM facts |", "|---|---|---|---|---|---|---|---|"]
        for n, it in enumerate(b, 1):
            lines.append(f"| {n} | {it[0]} | {it[1]} | {it[2]} | {it[3]} | {it[4]} | {it[5]} / {it[6]} | {it[7]} |")
        (out / f"{name}.md").write_text("\n".join(lines), encoding="utf-8")
        index.append({"batch": name, "images": len(b)})
(out / "index.json").write_text(json.dumps(index, indent=1), encoding="utf-8")
print(len(index), "batches;", sum(x["images"] for x in index), "images")
