#!/usr/bin/env python3
"""生成替换结果复核接触表（景区名 + 来源站点）"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"


def sheet(items, out, cols=6, cell=(300, 195), lh=34):
    f = ImageFont.truetype(F, 14)
    rows = (len(items) + cols - 1) // cols
    c = Image.new("RGB", (cols * cell[0], rows * (cell[1] + lh)), (20, 20, 20))
    d = ImageDraw.Draw(c)
    for i, (path, l1, l2) in enumerate(items):
        r, cc = divmod(i, cols)
        x, y = cc * cell[0], r * (cell[1] + lh)
        try:
            im = Image.open(path).convert("RGB")
            im.thumbnail(cell, Image.LANCZOS)
            c.paste(im, (x + (cell[0] - im.width) // 2, y + (cell[1] - im.height) // 2))
        except Exception as e:
            d.text((x + 5, y + 5), str(e), fill=(255, 90, 90), font=f)
        d.rectangle([x, y, x + cell[0] - 1, y + cell[1] - 1], outline=(75, 75, 75))
        d.text((x + 4, y + cell[1] + 3), l1[:34], fill=(245, 245, 245), font=f)
        d.text((x + 4, y + cell[1] + 18), l2[:40], fill=(150, 190, 175), font=f)
    c.save(out, quality=88)
    print(out, len(items))


def main():
    crawl = json.load(open(os.path.join(ROOT, "tools", "crawl-result.json"), encoding="utf-8"))
    todo = json.load(open(os.path.join(ROOT, "tools", "replace-list.json"), encoding="utf-8"))
    by_spot = {}
    for t in todo:
        by_spot.setdefault(t["spot"], []).append(t)

    items = []
    for spot, ts in by_spot.items():
        for i, t in enumerate(ts):
            cands = crawl.get(spot, [])
            if i >= len(cands):
                continue
            c = cands[i]
            items.append((os.path.join(ROOT, c["file"]),
                          f"{spot} #{t['idx']}",
                          f"{c.get('site','')} {c.get('w')}x{c.get('h')}"))
    outdir = os.path.join(ROOT, "tools", "review")
    os.makedirs(outdir, exist_ok=True)
    per = 36
    for s in range(0, len(items), per):
        sheet(items[s:s + per], os.path.join(outdir, f"r{s//per:02d}.jpg"))
    print("总计", len(items))


if __name__ == "__main__":
    main()
