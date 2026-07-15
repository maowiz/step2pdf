"""Compose proposal images: hero before/after + batch terminal card.
Run with plain Python:  python make_assets.py
"""
import json
import os
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PA = os.path.join(ROOT, "proposal_assets")
LOGS = os.path.join(ROOT, "logs")


def hero(name, out_name):
    left = Image.open(os.path.join(PA, name + "_3d.png"))
    right = Image.open(os.path.join(PA, name + "_drawing.png"))
    H = 700
    lw = int(left.width * H / left.height)
    rw = int(right.width * H / right.height)
    left = left.resize((lw, H), Image.LANCZOS)
    right = right.resize((rw, H), Image.LANCZOS)
    pad, arrow_w, label_h = 24, 110, 64
    W = pad + lw + arrow_w + rw + pad
    img = Image.new("RGB", (W, H + label_h + pad * 2), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arialbd.ttf", 30)
        small = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = small = ImageFont.load_default()
    img.paste(left, (pad, label_h + pad))
    img.paste(right, (pad + lw + arrow_w, label_h + pad))
    d.text((pad + lw // 2, 26), "input: STEP (3D)", font=font, fill="#222", anchor="mm")
    d.text((pad + lw + arrow_w + rw // 2, 26), "output: PDF drawing (auto-generated)",
           font=font, fill="#222", anchor="mm")
    ay = label_h + pad + H // 2
    ax = pad + lw + arrow_w // 2
    d.line((ax - 34, ay, ax + 22, ay), fill="#0a7", width=9)
    d.polygon([(ax + 20, ay - 18), (ax + 46, ay), (ax + 20, ay + 18)], fill="#0a7")
    d.text((W // 2, H + label_h + pad + 10),
           "python run  →  views + scale + title block + dimensions, no manual steps",
           font=small, fill="#555", anchor="mm")
    img.save(os.path.join(PA, out_name))
    print("wrote", out_name, img.size)


def terminal_card():
    runs = sorted(f for f in os.listdir(LOGS) if f.startswith("run_") and f.endswith(".json"))
    with open(os.path.join(LOGS, runs[-1])) as fh:
        s = json.load(fh)
    lines = ["$ freecad main.py          # STEP2PDF batch run", ""]
    for r in s["results"]:
        lines.append("-> %-28s %-6s family=%-13s scale=%-5s" %
                     (r["file"], r["status"].upper(), r["family"], r["scale"]))
        lines.append("   dims: %s" % (", ".join(r["dimensions"]) or "-"))
    lines += ["", "done: %d/%d ok   %.1fs total   log: logs/%s" %
              (s["ok"], s["files"], s["elapsed_s"], runs[-1])]
    try:
        font = ImageFont.truetype("consola.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    lh, pad = 32, 28
    W, H = 980, pad * 2 + lh * len(lines) + 40
    img = Image.new("RGB", (W, H), "#1e1e2e")
    d = ImageDraw.Draw(img)
    d.ellipse((20, 16, 36, 32), fill="#ff5f56")
    d.ellipse((46, 16, 62, 32), fill="#ffbd2e")
    d.ellipse((72, 16, 88, 32), fill="#27c93f")
    y = pad + 30
    for ln in lines:
        color = "#a6e3a1" if ("OK" in ln or "done:" in ln) else (
            "#89b4fa" if ln.startswith("$") else "#cdd6f4")
        d.text((pad, y), ln, font=font, fill=color)
        y += lh
    img.save(os.path.join(PA, "batch_run_terminal.png"))
    print("wrote batch_run_terminal.png", img.size)


hero("pipe_elbow90_dn50", "hero_elbow_before_after.png")
hero("pipe_flange_dn50", "hero_flange_before_after.png")
terminal_card()
