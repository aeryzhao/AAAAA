#!/usr/bin/env python3
"""博斯腾湖整组替换：备份原图 -> 覆盖 _1/_2/_3 -> 输出对比预览"""
import json, os, shutil
from PIL import Image, ImageDraw, ImageFont

ROOT = "/Users/codance/code/vibecoding/AAAAA"
SPOT = "巴音郭楞博斯腾湖景区"
BAK = f"{ROOT}/tools/originals/博斯腾湖"
MAXW, Q = 1600, 88
F = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"

# 目标槽位 -> 候选序号（1=最想放首图）
PICK = {
    f"images/{SPOT}_1.jpg": 14,   # 浩瀚湖面 + 天山远景 + 湿地
    f"images/{SPOT}_2.jpg": 4,    # 金秋芦苇荡航拍
    f"images/{SPOT}_3.jpg": 5,    # 莲海世界 万亩睡莲 + 木亭
}


def save(src, dst):
    im = Image.open(src).convert("RGB")
    if im.width > MAXW:
        im = im.resize((MAXW, round(im.height * MAXW / im.width)), Image.LANCZOS)
    im.save(dst, "JPEG", quality=Q, optimize=True, progressive=True)
    return im.size


def main():
    cands = {c["idx"]: c for c in json.load(open(f"{ROOT}/tools/crawl14-bosten.json", encoding="utf-8"))}
    os.makedirs(BAK, exist_ok=True)
    log = []
    for tgt, idx in PICK.items():
        src = os.path.join(ROOT, cands[idx]["file"])
        dst = os.path.join(ROOT, tgt)
        bak = os.path.join(BAK, os.path.basename(tgt))
        if os.path.exists(dst) and not os.path.exists(bak):
            shutil.copy2(dst, bak)
        w, h = save(src, dst)
        log.append({"target": tgt, "cand": idx, "src": cands[idx]["file"],
                    "site": cands[idx]["site"], "title": cands[idx]["title"],
                    "orig": f"{cands[idx]['w']}x{cands[idx]['h']}", "out": f"{w}x{h}"})
        print(f"{tgt}  <- #{idx} {cands[idx]['w']}x{cands[idx]['h']} -> {w}x{h}", flush=True)
    json.dump(log, open(f"{ROOT}/tools/applied14.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # 对比预览：上排旧图 下排新图
    f = ImageFont.truetype(F, 20)
    fs = ImageFont.truetype(F, 15)
    CW, CH, LH = 520, 340, 26
    c = Image.new("RGB", (CW * 3, (CH + LH) * 2 + 44), (16, 16, 16))
    dr = ImageDraw.Draw(c)
    dr.text((12, 10), f"{SPOT}  上排=原图 / 下排=新图", fill=(240, 240, 240), font=f)
    for row, tag in ((0, "旧"), (1, "新")):
        for col in range(3):
            name = f"{SPOT}_{col+1}.jpg"
            p = os.path.join(BAK if row == 0 else f"{ROOT}/images", name)
            x0, y0 = col * CW, 44 + row * (CH + LH)
            try:
                im = Image.open(p).convert("RGB")
                im.thumbnail((CW - 8, CH - 4), Image.LANCZOS)
                c.paste(im, (x0 + (CW - im.width) // 2, y0 + (CH - im.height) // 2))
            except Exception as e:
                dr.text((x0 + 8, y0 + 8), str(e)[:30], fill=(255, 90, 90), font=fs)
            dr.rectangle([x0, y0, x0 + CW - 4, y0 + CH], outline=(70, 70, 70))
            dr.text((x0 + 6, y0 + CH + 3), f"{tag} {name}", fill=(255, 210, 80) if row else (170, 170, 170), font=fs)
    c.save(f"{ROOT}/tools/预览-博斯腾湖对比.jpg", quality=90)
    print("对比预览 tools/预览-博斯腾湖对比.jpg")


if __name__ == "__main__":
    main()
