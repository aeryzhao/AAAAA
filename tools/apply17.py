#!/usr/bin/env python3
"""落地低清换图：按目检结果 PICKS 覆盖槽位"""
import json, os, shutil
from PIL import Image

ROOT = "/Users/codance/code/vibecoding/AAAAA"
MAXW, Q = 1600, 88
BAK = f"{ROOT}/tools/originals/低清"

# ID -> 候选字母序列（与低清槽位按顺序对应）；"-" = 保留原图不动
PICKS = {
    1: "D", 2: "-", 3: "A", 4: "C", 5: "A", 6: "C", 7: "C", 8: "A", 9: "C", 10: "C",
    11: "C", 12: "C", 13: "B", 14: "B", 15: "D", 16: "B", 17: "A", 18: "B", 19: "BC",
    20: "AD", 21: "B", 22: "B", 23: "AB", 24: "AC", 25: "AC", 26: "AC", 27: "AB",
    28: "BC", 29: "AC", 30: "D", 31: "A", 32: "B", 33: "A", 34: "A", 35: "C", 36: "A",
    37: "C", 38: "ABC", 39: "BC", 40: "A", 41: "C", 42: "AC", 43: "AC", 44: "BD",
    45: "A", 46: "A", 47: "ABC", 48: "A", 49: "A", 50: "A", 51: "AB", 52: "A",
    53: "AC", 54: "D", 55: "D", 56: "A", 57: "A", 58: "C", 59: "A", 60: "B",
    61: "ABC", 62: "B", 63: "AD", 64: "A", 65: "A", 66: "A", 67: "AC", 68: "ABC",
    69: "AB", 70: "A", 71: "ABC", 72: "AC", 73: "CD", 74: "D", 75: "AB", 76: "A",
    77: "B", 78: "A", 79: "AB", 80: "C", 81: "A", 82: "AC", 83: "AD", 84: "ABC",
    85: "ABC", 86: "AB", 87: "ABC", 88: "B", 89: "D", 90: "A", 91: "A", 92: "B",
    93: "A", 94: "B", 95: "B", 96: "B", 97: "CA", 98: "A", 99: "D", 100: "AC",
    101: "A", 102: "C", 103: "AC", 104: "D", 105: "A", 106: "AB", 107: "AC",
    108: "C", 109: "B", 110: "C", 111: "B", 112: "ABC", 113: "A", 114: "A",
    115: "AD", 116: "A", 117: "C", 118: "A", 119: "AB", 120: "C", 121: "A",
    122: "AB", 123: "A", 124: "A", 125: "ACD", 126: "ABD", 127: "B", 128: "A",
    129: "A", 130: "D", 131: "C", 132: "B", 133: "AB", 134: "B", 135: "A",
    136: "A", 137: "B",
}


def save(src, dst):
    im = Image.open(src).convert("RGB")
    if im.width > MAXW:
        im = im.resize((MAXW, round(im.height * MAXW / im.width)), Image.LANCZOS)
    im.save(dst, "JPEG", quality=Q, optimize=True, progressive=True)
    return im.size


def main():
    res = json.load(open(f"{ROOT}/tools/crawl18-result.json", encoding="utf-8"))
    idx_map = {int(k): v for k, v in json.load(open(f"{ROOT}/tools/review18-idx.json", encoding="utf-8")).items()}
    audit = {x["path"]: x for x in json.load(open(f"{ROOT}/tools/audit15.json", encoding="utf-8"))}
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))
    os.makedirs(BAK, exist_ok=True)

    log, short = [], []
    for gid, letters in PICKS.items():
        spot = idx_map.get(gid)
        if not spot:
            print("ID 未映射", gid)
            continue
        if letters == "-":
            continue
        bad = [p for p in mapping[spot] if audit.get(p, {}).get("w", 9999) < 1000]
        cands = res.get(spot, [])
        for i, ch in enumerate(letters):
            if i >= len(bad):
                break
            ci = "ABCD".index(ch)
            if ci >= len(cands):
                short.append((spot, f"候选不足{ch}"))
                continue
            cd = cands[ci]
            tgt = bad[i]
            dst = os.path.join(ROOT, tgt)
            bak = os.path.join(BAK, os.path.basename(tgt))
            if os.path.exists(dst) and not os.path.exists(bak):
                shutil.copy2(dst, bak)
            w, h = save(os.path.join(ROOT, cd["file"]), dst)
            log.append({"spot": spot, "path": tgt, "cand": ch, "src": cd["file"],
                        "site": cd["site"], "title": cd["title"],
                        "from": f"{audit[tgt]['w']}x{audit[tgt]['h']}", "to": f"{w}x{h}"})

    json.dump(log, open(f"{ROOT}/tools/applied17.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("覆盖", len(log), "张")
    if short:
        print("缺", short)

    # 复查
    still = []
    for s, ps in mapping.items():
        for p in ps:
            f = os.path.join(ROOT, p)
            im = Image.open(f)
            if im.width < 1000:
                still.append((s, p, im.size))
    print("仍 <1000 宽:", len(still))
    for x in still[:20]:
        print("  ", x)


if __name__ == "__main__":
    main()
