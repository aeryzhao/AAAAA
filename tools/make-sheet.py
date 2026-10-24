#!/usr/bin/env python3
"""生成接触表，用于批量目检图片质量"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = "/System/Library/Fonts/PingFang.ttc"
OUT = os.path.join(ROOT, "tools", "sheets")
os.makedirs(OUT, exist_ok=True)


def font(sz):
    try:
        return ImageFont.truetype(FONT, sz)
    except Exception:
        return ImageFont.load_default()


def sheet(items, out_path, cols=6, cell=(300, 200), label_h=30):
    rows = (len(items) + cols - 1) // cols
    W = cols * cell[0]
    H = rows * (cell[1] + label_h)
    canvas = Image.new("RGB", (W, H), (24, 24, 24))
    d = ImageDraw.Draw(canvas)
    f = font(13)
    for i, (path, label) in enumerate(items):
        r, c = divmod(i, cols)
        x, y = c * cell[0], r * (cell[1] + label_h)
        try:
            im = Image.open(path).convert("RGB")
            im.thumbnail(cell, Image.LANCZOS)
            ox = x + (cell[0] - im.width) // 2
            oy = y + (cell[1] - im.height) // 2
            canvas.paste(im, (ox, oy))
        except Exception as e:
            d.text((x + 5, y + 5), f"ERR {e}", fill=(255, 80, 80), font=f)
        d.rectangle([x, y, x + cell[0] - 1, y + cell[1] - 1], outline=(70, 70, 70))
        d.text((x + 4, y + cell[1] + 4), f"{i+1}. {label}"[:46], fill=(235, 235, 235), font=f)
    canvas.save(out_path, quality=88)
    print(out_path, canvas.size)


if __name__ == "__main__":
    mode = sys.argv[1]
    recs = json.load(open(os.path.join(ROOT, "tools", "audit.json"), encoding="utf-8"))
    if mode == "bad":
        sel = [r for r in recs if r.get("issues")]
        sel.sort(key=lambda r: (len(r["issues"]), r.get("sharp", 0)), reverse=True)
    elif mode == "worst":
        sel = [r for r in recs if r.get("issues") and len(r["issues"]) >= 2]
    else:
        sel = recs
    per = int(sys.argv[2]) if len(sys.argv) > 2 else 48
    start = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    chunk = sel[start:start + per]
    items = [(os.path.join(ROOT, r["path"]), os.path.basename(r["path"]) + " " + str(r.get("w")) + "x" + str(r.get("h"))) for r in chunk]
    sheet(items, os.path.join(OUT, f"{mode}_{start:03d}.jpg"))
    print(f"共 {len(sel)} 张，本次 {start}~{start+len(chunk)}")
