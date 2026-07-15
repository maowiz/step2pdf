"""Build the numbered Upwork attachment pack in proposal_assets/upload/.
Run with plain Python:  python make_upload_pack.py
"""
import json
import os
import shutil
import zipfile
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PA = os.path.join(ROOT, "proposal_assets")
UP = os.path.join(PA, "upload")
IN = os.path.join(ROOT, "input_steps")
OUT = os.path.join(ROOT, "output_drawings")
LOGS = os.path.join(ROOT, "logs")
shutil.rmtree(UP, ignore_errors=True)
os.makedirs(UP)

PARTS = ["pipe_straight_dn50", "pipe_elbow90_dn50", "pipe_tee_dn50", "pipe_flange_dn50"]


def font(size, bold=False):
    try:
        return ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


# ---- 01: zip with raw inputs + finished outputs (no code) -------------------
zip_path = os.path.join(UP, "01_sample_input_STEP_and_output_PDF.zip")
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
    readme = (
        "STEP2PDF - working prototype sample pack\r\n"
        "=========================================\r\n\r\n"
        "input_steps/       4 unprocessed 3D STEP files (pipe family, DN50)\r\n"
        "output_drawings/   4 PDF drawings generated FULLY AUTOMATICALLY by the\r\n"
        "                   Python + FreeCAD pipeline: front/top/side views\r\n"
        "                   (ISO first angle), auto scale, title block,\r\n"
        "                   rule-based dimensions. No manual drawing steps.\r\n\r\n"
        "Happy to run the pipeline on YOUR test file and return the PDF -\r\n"
        "even before any contract.\r\n"
    )
    z.writestr("README.txt", readme)
    for p in PARTS:
        z.write(os.path.join(IN, p + ".step"), "input_steps/%s.step" % p)
        z.write(os.path.join(OUT, p + "_drawing.pdf"), "output_drawings/%s_drawing.pdf" % p)
print("wrote", os.path.basename(zip_path), "%.1f KB" % (os.path.getsize(zip_path) / 1024))

# ---- 02: unprocessed 3D models overview grid --------------------------------
tiles = [Image.open(os.path.join(PA, p + "_3d.png")) for p in PARTS]
TW, TH, label_h, pad = 560, 420, 46, 16
W = pad + (TW + pad) * 2
H = 70 + (TH + label_h + pad) * 2
img = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(img)
d.text((W // 2, 34), "INPUT: unprocessed 3D STEP files (confidential-data stand-ins, self-generated)",
       font=font(28, True), fill="#222", anchor="mm")
for i, (p, t) in enumerate(zip(PARTS, tiles)):
    r, c = divmod(i, 2)
    x = pad + c * (TW + pad)
    y = 70 + r * (TH + label_h + pad)
    t = t.resize((TW, TH), Image.LANCZOS)
    img.paste(t, (x, y))
    d.rectangle((x, y, x + TW, y + TH), outline="#bbb", width=2)
    d.text((x + TW // 2, y + TH + label_h // 2), p + ".step",
           font=font(24), fill="#444", anchor="mm")
img.save(os.path.join(UP, "02_input_3d_step_models.png"))
print("wrote 02_input_3d_step_models.png", img.size)

# ---- 03: live automation run (terminal card) --------------------------------
shutil.copy(os.path.join(PA, "batch_run_terminal.png"),
            os.path.join(UP, "03_automation_live_batch_run.png"))
print("copied 03_automation_live_batch_run.png")

# ---- 04/05: before/after heroes ---------------------------------------------
shutil.copy(os.path.join(PA, "hero_elbow_before_after.png"),
            os.path.join(UP, "04_before_after_elbow.png"))
shutil.copy(os.path.join(PA, "hero_flange_before_after.png"),
            os.path.join(UP, "05_before_after_flange.png"))
print("copied 04/05 before-after images")

# ---- 06-09: the four PDFs, exactly what the job asks for --------------------
order = ["pipe_straight_dn50", "pipe_elbow90_dn50", "pipe_tee_dn50", "pipe_flange_dn50"]
for i, p in enumerate(order):
    dst = "%02d_generated_drawing_%s.pdf" % (6 + i, p.replace("pipe_", ""))
    shutil.copy(os.path.join(OUT, p + "_drawing.pdf"), os.path.join(UP, dst))
    print("copied", dst)

# ---- 10: structured QA log card ---------------------------------------------
runs = sorted(f for f in os.listdir(LOGS) if f.startswith("run_") and f.endswith(".json"))
with open(os.path.join(LOGS, runs[-1])) as fh:
    s = json.load(fh)
slim = {"when": s["when"], "files": s["files"], "ok": s["ok"],
        "elapsed_s": s["elapsed_s"],
        "results": [{k: r[k] for k in ("file", "status", "family", "scale", "dimensions")}
                    for r in s["results"]]}
text = json.dumps(slim, indent=2)
lines = text.splitlines()
try:
    mono = ImageFont.truetype("consola.ttf", 20)
except OSError:
    mono = ImageFont.load_default()
lh, pad2 = 27, 26
W2 = 900
H2 = pad2 * 2 + 60 + lh * len(lines)
card = Image.new("RGB", (W2, H2), "#1e1e2e")
d2 = ImageDraw.Draw(card)
d2.text((pad2, 18), "structured QA log  (written automatically after every batch run)",
        font=font(22, True), fill="#89b4fa")
y = 60 + pad2 // 2
for ln in lines:
    color = "#a6e3a1" if ('"ok"' in ln or '"status"' in ln) else "#cdd6f4"
    d2.text((pad2, y), ln, font=mono, fill=color)
    y += lh
card.save(os.path.join(UP, "10_structured_qa_log.png"))
print("wrote 10_structured_qa_log.png", card.size)

print("\nUpload pack ready:", UP)
for f in sorted(os.listdir(UP)):
    print("  %s  (%.1f KB)" % (f, os.path.getsize(os.path.join(UP, f)) / 1024))
