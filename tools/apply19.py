#!/usr/bin/env python3
"""落地第二轮定点补图（12 个剩余低清槽位）"""
import json, os, shutil
from PIL import Image

ROOT = "/Users/codance/code/vibecoding/AAAAA"
MAXW, Q = 1600, 88
BAK = f"{ROOT}/tools/originals/低清"

PICKS = {
    "三亚蜈支洲岛旅游区": "A",
    "临汾云丘山景区": "C",
    "九江庐山风景名胜区": "AC",
    "伊春林海奇石景区": "A",
    "克拉玛依世界魔鬼城景区": "A",
    "六安天堂寨旅游景区": "AC",
    "崇左德天跨国瀑布景区": "AC",
    "淮安周恩来故里景区": "A",
    "温州雁荡山风景名胜区": "B",
}


def save(src, dst):
    im = Image.open(src).convert("RGB")
    if im.width > MAXW:
        im = im.resize((MAXW, round(im.height * MAXW / im.width)), Image.LANCZOS)
    im.save(dst, "JPEG", quality=Q, optimize=True, progressive=True)
    return im.size


def main():
    res = json.load(open(f"{ROOT}/tools/crawl19-result.json", encoding="utf-8"))
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))
    os.makedirs(BAK, exist_ok=True)
    log = []
    for spot, letters in PICKS.items():
        bad = [p for p in mapping[spot] if Image.open(os.path.join(ROOT, p)).width < 1000]
        cands = res.get(spot, [])
        for i, ch in enumerate(letters):
            if i >= len(bad):
                break
            cd = cands["ABCD".index(ch)]
            tgt = bad[i]
            dst = os.path.join(ROOT, tgt)
            bak = os.path.join(BAK, os.path.basename(tgt))
            if os.path.exists(dst) and not os.path.exists(bak):
                shutil.copy2(dst, bak)
            old = Image.open(dst).size
            w, h = save(os.path.join(ROOT, cd["file"]), dst)
            log.append({"spot": spot, "path": tgt, "cand": ch, "src": cd["file"],
                        "from": f"{old[0]}x{old[1]}", "to": f"{w}x{h}"})
            print(f"{tgt}  {old[0]}x{old[1]} -> {w}x{h}")
    json.dump(log, open(f"{ROOT}/tools/applied19.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    still = []
    for s, ps in mapping.items():
        for p in ps:
            im = Image.open(os.path.join(ROOT, p))
            if im.width < 1200:
                still.append((s, p, im.width))
    print("\n剩余 <1200 宽:", len(still))
    for x in still:
        print("  ", x)


if __name__ == "__main__":
    main()
