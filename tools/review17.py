#!/usr/bin/env python3
"""低清换图目检表：每景区一行 = 旧图 + 候选 A/B/C"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Users/codance/code/vibecoding/AAAAA"
F = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
TW, TH, LH, PER = 250, 168, 26, 8


def main():
    res = json.load(open(f"{ROOT}/tools/crawl17-result.json", encoding="utf-8"))
    audit = {x["path"]: x for x in json.load(open(f"{ROOT}/tools/audit15.json", encoding="utf-8"))}
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))
    order = sys.argv[1] if len(sys.argv) > 1 else "score"

    items = []
    for spot, cands in res.items():
        if not cands:
            continue
        bad = [p for p in mapping.get(spot, []) if audit.get(p, {}).get("w", 9999) < 1000]
        if not bad:
            continue
        items.append((spot, bad, cands))
    items.sort(key=lambda x: x[0])

    f = ImageFont.truetype(F, 13)
    fb = ImageFont.truetype(F, 14)
    os.makedirs(f"{ROOT}/tools/review17", exist_ok=True)
    for si in range(0, len(items), PER):
        chunk = items[si:si + PER]
        c = Image.new("RGB", (TW * 4 + 8, len(chunk) * (TH + LH) + 8), (16, 16, 16))
        dr = ImageDraw.Draw(c)
        for ri, (spot, bad, cands) in enumerate(chunk):
            y0 = ri * (TH + LH) + 4
            nbad = len(bad)
            # 旧图（多张时只显示第一张，标注张数）
            im = Image.open(os.path.join(ROOT, bad[0])).convert("RGB")
            im.thumbnail((TW - 6, TH), Image.LANCZOS)
            c.paste(im, (2 + (TW - im.width) // 2, y0))
            dr.rectangle([2, y0, TW - 4, y0 + TH], outline=(170, 70, 70))
            dr.text((6, y0 + TH + 3), f"{si+ri+1}. {spot[:14]} 旧x{nbad}", fill=(240, 150, 150), font=fb)
            dr.text((6, y0 + TH + 3 + 15), f"原 {audit[bad[0]]['w']}x{audit[bad[0]]['h']}",
                    fill=(150, 150, 150), font=f)
            for j, cd in enumerate(cands[:3]):
                x0 = TW * (j + 1) + 4
                p = os.path.join(ROOT, cd["file"])
                try:
                    im = Image.open(p).convert("RGB")
                    im.thumbnail((TW - 6, TH), Image.LANCZOS)
                    c.paste(im, (x0 + (TW - im.width) // 2, y0))
                except Exception as e:
                    dr.text((x0 + 6, y0 + 6), str(e)[:24], fill=(255, 90, 90), font=f)
                dr.rectangle([x0, y0, x0 + TW - 6, y0 + TH], outline=(70, 110, 80))
                dr.rectangle([x0 + 2, y0 + 2, x0 + 24, y0 + 22], fill=(0, 0, 0))
                dr.text((x0 + 8, y0 + 3), "ABC"[j], fill=(120, 255, 150), font=fb)
                dr.text((x0 + 4, y0 + TH + 3), f"{cd['w']}x{cd['h']}", fill=(120, 190, 170), font=f)
                dr.text((x0 + 4, y0 + TH + 3 + 15), cd["site"][:24], fill=(130, 130, 130), font=f)
        out = f"{ROOT}/tools/review17/r{si//PER:02d}.jpg"
        c.save(out, quality=88)
        print(out, len(chunk))


if __name__ == "__main__":
    main()
