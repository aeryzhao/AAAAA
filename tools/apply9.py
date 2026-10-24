#!/usr/bin/env python3
"""把复核通过的候选落地：补足到 3 张，喀纳斯整组替换"""
import json, os, re, sys, shutil
from PIL import Image

ROOT = "/Users/codance/code/vibecoding/AAAAA"
MAXW, Q = 1600, 88
KANAS = "阿勒泰喀纳斯景区"


def name_pattern(files):
    b = os.path.basename(files[0])
    m = re.match(r"^(.*?_b?)(\d+)\.(jpe?g)$", b)
    if not m:
        return None, None
    idx = [int(re.match(r"^.*?_b?(\d+)\.", os.path.basename(p)).group(1)) for p in files]
    return m.group(1), max(idx)


def save(src, dst):
    im = Image.open(src).convert("RGB")
    if im.width > MAXW:
        im = im.resize((MAXW, int(im.height * MAXW / im.width)), Image.LANCZOS)
    dd = os.path.dirname(dst)
    os.makedirs(dd, exist_ok=True)
    # 避免 macOS 大小写不敏感导致的误删
    for f in os.listdir(dd):
        if f.lower() == os.path.basename(dst).lower() and f != os.path.basename(dst):
            os.rename(os.path.join(dd, f), os.path.join(dd, f + ".tmpy"))
    im.save(dst, "JPEG", quality=Q, optimize=True, progressive=True)
    for f in os.listdir(dd):
        if f.endswith(".tmpy"):
            os.remove(os.path.join(dd, f))


def main():
    res = json.load(open(f"{ROOT}/tools/crawl9-result.json", encoding="utf-8"))
    rejf = f"{ROOT}/tools/reject9.json"
    reject = set(json.load(open(rejf, encoding="utf-8"))) if os.path.exists(rejf) else set()
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))
    BAK = f"{ROOT}/tools/originals"
    log, short = [], []

    for spot, cands in res.items():
        good = [c for i, c in enumerate(cands, 1) if f"{spot}|{i}" not in reject]
        cur = mapping.get(spot, [])
        cur = [p for p in cur if os.path.exists(os.path.join(ROOT, p))]
        mapping[spot] = cur

        if spot == KANAS:
            need = 3
        else:
            need = max(0, 3 - len(cur))
        if need == 0 or not good:
            if need and not good:
                short.append((spot, need))
            continue

        if spot == KANAS:
            for i, p in enumerate(cur, 1):
                bak = os.path.join(BAK, "喀纳斯", os.path.basename(p))
                os.makedirs(os.path.dirname(bak), exist_ok=True)
                if not os.path.exists(bak):
                    shutil.copy2(os.path.join(ROOT, p), bak)
            slots = cur[:3]
            while len(slots) < 3:
                slots.append(f"images/{spot}_{len(slots)+1}.jpg")
            targets = slots[:3]
        else:
            prefix, maxidx = name_pattern(cur)
            if prefix is None:
                prefix, maxidx = f"{spot}_", len(cur)
            ext = os.path.splitext(cur[0])[1] or ".jpg"
            targets = [f"images/{prefix}{maxidx+1+i}{ext}" for i in range(need)]

        for tgt, c in zip(targets, good[:need]):
            save(os.path.join(ROOT, c["file"]), os.path.join(ROOT, tgt))
            if tgt not in mapping[spot]:
                mapping[spot].append(tgt)
            else:
                mapping[spot][mapping[spot].index(tgt)] = tgt
            log.append({"spot": spot, "new": tgt, "src": c["file"], "site": c.get("site", ""),
                        "w": c["w"], "h": c["h"]})

    # 保证每景区最多 3 张、顺序稳定
    for spot in mapping:
        seen = []
        for p in mapping[spot]:
            if p not in seen:
                seen.append(p)
        mapping[spot] = seen[:3] if len(seen) > 3 else seen

    json.dump(mapping, open(f"{ROOT}/images-mapping.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    json.dump(log, open(f"{ROOT}/tools/applied9.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    from collections import Counter
    cnt = Counter(len(v) for v in mapping.values())
    print("写入", len(log), "张")
    print("图片数分布", dict(sorted(cnt.items())))
    print("总数", sum(len(v) for v in mapping.values()))
    if short:
        print("仍缺图景区", len(short))
        for s in short[:15]:
            print("  ", s)


if __name__ == "__main__":
    main()
