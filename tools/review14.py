#!/usr/bin/env python3
"""博斯腾湖候选目检表：4列网格，带全局序号 + 尺寸 + 来源"""
import json, os
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Users/codance/code/vibecoding/AAAAA"
F = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
COLS, CW, CH, LH = 4, 420, 280, 22
PER = 16


def main():
    cands = json.load(open(f"{ROOT}/tools/crawl14-bosten.json", encoding="utf-8"))
    f = ImageFont.truetype(F, 22)
    fs = ImageFont.truetype(F, 13)
    os.makedirs(f"{ROOT}/tools/review14", exist_ok=True)
    for si in range(0, len(cands), PER):
        chunk = cands[si:si + PER]
        rows = (len(chunk) + COLS - 1) // COLS
        c = Image.new("RGB", (COLS * CW, rows * (CH + LH) + 40), (16, 16, 16))
        dr = ImageDraw.Draw(c)
        dr.text((10, 8), f"博斯腾湖候选 第{si//PER+1}批  {si+1}-{si+len(chunk)}", fill=(240, 240, 240), font=f)
        for i, cd in enumerate(chunk):
            r, col = divmod(i, COLS)
            x0, y0 = col * CW, 40 + r * (CH + LH)
            p = os.path.join(ROOT, cd["file"])
            try:
                im = Image.open(p).convert("RGB")
                im.thumbnail((CW - 8, CH - 4), Image.LANCZOS)
                c.paste(im, (x0 + (CW - im.width) // 2, y0 + (CH - im.height) // 2))
            except Exception as e:
                dr.text((x0 + 8, y0 + 8), str(e)[:30], fill=(255, 90, 90), font=fs)
            dr.rectangle([x0, y0, x0 + CW - 4, y0 + CH], outline=(60, 60, 60))
            # 序号徽标
            lab = str(cd["idx"])
            dr.rectangle([x0 + 2, y0 + 2, x0 + 14 + 11 * len(lab), y0 + 26], fill=(0, 0, 0))
            dr.text((x0 + 7, y0 + 4), lab, fill=(255, 220, 60), font=f)
            info = f"{cd['w']}x{cd['h']} | {cd['site'][:22]}"
            dr.text((x0 + 4, y0 + CH + 3), info, fill=(120, 190, 170), font=fs)
        out = f"{ROOT}/tools/review14/b{si//PER:02d}.jpg"
        c.save(out, quality=90)
        print(out, len(chunk))


if __name__ == "__main__":
    main()
