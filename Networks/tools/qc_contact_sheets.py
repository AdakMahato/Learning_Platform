"""Contact sheets (one per mission, desktop screenshots of every stage + completion) for the visual review queue."""
import pathlib
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, ".")
from components.quantum_computing import qc_content

D = pathlib.Path(__file__).resolve().parents[1] / "docs/course_design/quantum_computing/implementation/batch1"
SRC = D / "browser_evidence" / "desktop"
OUT = D / "browser_evidence" / "contact_sheets_desktop"
OUT.mkdir(exist_ok=True)
W, H = 560, 350
n_total = 0
for a in range(4):
    for m in range(1, 9):
        mid = f"QC{a}-M{m}"
        ids = [s["id"] for s in qc_content.load_mission(mid)["stages"]] + ["completion"]
        files = [(sid, SRC / (f"{mid}_{sid}.png" if sid != "completion" else f"{mid}_completion.png")) for sid in ids]
        cols = 3
        rows = (len(files) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * W, rows * (H + 22)), "white")
        d = ImageDraw.Draw(sheet)
        for i, (sid, f) in enumerate(files):
            x, y = (i % cols) * W, (i // cols) * (H + 22)
            d.text((x + 4, y + 4), sid, fill="black")
            if f.exists():
                im = Image.open(f).convert("RGB").resize((W - 6, H - 4))
                sheet.paste(im, (x + 3, y + 20))
                n_total += 1
            else:
                d.text((x + 20, y + 60), "MISSING", fill="red")
        sheet.save(OUT / f"{mid}.png")
print("thumbnails placed:", n_total)
