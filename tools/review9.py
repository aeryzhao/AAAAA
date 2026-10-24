#!/usr/bin/env python3
"""补图候选复核表：每个景区一行，并排展示候选图"""
import json, os
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Users/codance/code/vibecoding/AAAAA"
F = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
PER_SHEET = 12
COLW, IMGH, LH = 700, 150, 26


def main():
    d = json.load(open(f"{ROOT}/tools/crawl9-result.json", encoding="utf-8"))
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))
    items = [(s, c) for s, l in d.items() if l for c in [l]]
    items.sort(key=lambda x: x[0])

    f = ImageFont.truetype(F, 14)
    fs = ImageFont.truetype(F, 12)
    os.makedirs(f"{ROOT}/tools/review9", exist_ok=True)
    sheets = 0
    for si in range(0, len(items), PER_SHEET):
        chunk = items[si:si + PER_SHEET]
        rows = (len(chunk) + 1) // 2
        c = Image.new("RGB", (2 * COLW, rows * (IMGH + LH)), (18, 18, 18))
        dr = ImageDraw.Draw(c)
        for i, (spot, cands) in enumerate(chunk):
            r, col = divmod(i, 2)
            x0, y0 = col * COLW, r * (IMGH + LH)
            have = len(mapping.get(spot, []))
            for j, cand in enumerate(cands[:3]):
                p = os.path.join(ROOT, cand["file"])
                try:
                    im = Image.open(p).convert("RGB")
                    im.thumbnail((COLW // 3 - 4, IMGH), Image.LANCZOS)
                    c.paste(im, (x0 + j * (COLW // 3) + 2, y0 + (IMGH - im.height) // 2))
                except Exception as e:
                    dr.text((x0 + j * 200 + 4, y0 + 6), str(e)[:26], fill=(255, 90, 90), font=fs)
                dr.rectangle([x0 + j * (COLW // 3), y0, x0 + (j + 1) * (COLW // 3) - 3, y0 + IMGH],
                             outline=(70, 70, 70))
                dr.text((x0 + j * (COLW // 3) + 4, y0 + IMGH - 15),
                        f"{j+1}:{cand['w']}x{cand['h']}", fill=(130, 175, 160), font=fs)
            dr.text((x0 + 4, y0 + IMGH + 4), f"{si+i+1}. {spot}  现有{have}张", fill=(245, 245, 245), font=f)
        out = f"{ROOT}/tools/review9/g{si//PER_SHEET:02d}.jpg"
        c.save(out, quality=90)
        sheets += 1
        print(out, len(chunk))

    print("表数", sheets, "景区", len(items))


if __name__ == "__main__":
    main()
