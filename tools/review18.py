#!/usr/bin/env python3
"""低清换图目检表（旧图 + A/B/C/D 四候选）"""
import json, os
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Users/codance/code/vibecoding/AAAAA"
F = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
TW, TH, LH, PER = 236, 152, 30, 8


def main():
    res = json.load(open(f"{ROOT}/tools/crawl18-result.json", encoding="utf-8"))
    audit = {x["path"]: x for x in json.load(open(f"{ROOT}/tools/audit15.json", encoding="utf-8"))}
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))

    items = []
    for spot, cands in sorted(res.items()):
        if not cands:
            continue
        bad = [p for p in mapping.get(spot, []) if audit.get(p, {}).get("w", 9999) < 1000]
        if not bad:
            continue
        items.append((spot, bad, cands))

    f = ImageFont.truetype(F, 12)
    fb = ImageFont.truetype(F, 13)
    os.makedirs(f"{ROOT}/tools/review18", exist_ok=True)
    idx_map = {}
    for si in range(0, len(items), PER):
        chunk = items[si:si + PER]
        c = Image.new("RGB", (TW * 5 + 6, len(chunk) * (TH + LH) + 6), (16, 16, 16))
        dr = ImageDraw.Draw(c)
        for ri, (spot, bad, cands) in enumerate(chunk):
            y0 = ri * (TH + LH) + 3
            gid = si + ri + 1
            idx_map[gid] = spot
            im = Image.open(os.path.join(ROOT, bad[0])).convert("RGB")
            im.thumbnail((TW - 6, TH), Image.LANCZOS)
            c.paste(im, (2 + (TW - im.width) // 2, y0))
            dr.rectangle([2, y0, TW - 4, y0 + TH], outline=(170, 70, 70))
            dr.text((5, y0 + TH + 2), f"{gid}.{spot[:12]} 旧{len(bad)}", fill=(240, 150, 150), font=fb)
            dr.text((5, y0 + TH + 16), f"{audit[bad[0]]['w']}x{audit[bad[0]]['h']}", fill=(130, 130, 130), font=f)
            for j, cd in enumerate(cands[:4]):
                x0 = TW * (j + 1) + 3
                p = os.path.join(ROOT, cd["file"])
                try:
                    im = Image.open(p).convert("RGB")
                    im.thumbnail((TW - 6, TH), Image.LANCZOS)
                    c.paste(im, (x0 + (TW - im.width) // 2, y0))
                except Exception as e:
                    dr.text((x0 + 5, y0 + 5), str(e)[:20], fill=(255, 90, 90), font=f)
                dr.rectangle([x0, y0, x0 + TW - 6, y0 + TH], outline=(60, 100, 70))
                dr.rectangle([x0 + 2, y0 + 2, x0 + 22, y0 + 20], fill=(0, 0, 0))
                dr.text((x0 + 7, y0 + 3), "ABCD"[j], fill=(120, 255, 150), font=fb)
                dr.text((x0 + 4, y0 + TH + 2), f"{cd['w']}x{cd['h']}", fill=(115, 185, 165), font=f)
                dr.text((x0 + 4, y0 + TH + 16), cd["site"][:26], fill=(125, 125, 125), font=f)
        out = f"{ROOT}/tools/review18/s{si//PER:02d}.jpg"
        c.save(out, quality=88)
        print(out, len(chunk), f"{si+1}-{si+len(chunk)}")
    json.dump(idx_map, open(f"{ROOT}/tools/review18-idx.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
