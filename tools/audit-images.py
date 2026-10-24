#!/usr/bin/env python3
"""景区图片质量审计：分辨率/清晰度/色彩/黑边/重复图检测"""
import json, os, sys
from collections import defaultdict
from PIL import Image, ImageFilter
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAP = os.path.join(ROOT, "images-mapping.json")


def laplacian_var(gray):
    """灰度图拉普拉斯方差 -> 清晰度"""
    g = gray.astype(np.float32)
    k = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float32)
    from numpy.lib.stride_tricks import sliding_window_view
    if g.shape[0] < 3 or g.shape[1] < 3:
        return 0.0
    win = sliding_window_view(g, (3, 3))
    return float((win * k).sum(axis=(2, 3)).var())


def colorfulness(arr):
    r, g, b = arr[:, :, 0].astype(np.float32), arr[:, :, 1].astype(np.float32), arr[:, :, 2].astype(np.float32)
    rg = r - g
    yb = 0.5 * (r + g) - b
    return float(np.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * np.sqrt(rg.mean() ** 2 + yb.mean() ** 2))


def dhash(img, size=8):
    g = img.convert("L").resize((size + 1, size), Image.LANCZOS)
    a = np.asarray(g, dtype=np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    h = 0
    for bit in bits:
        h = (h << 1) | int(bit)
    return h


def hamming(a, b):
    return bin(a ^ b).count("1")


def analyze(path):
    rec = {"path": path}
    try:
        sz = os.path.getsize(path)
    except OSError:
        return {"path": path, "error": "missing"}
    rec["bytes"] = sz
    try:
        im = Image.open(path)
        im.load()
    except Exception as e:
        return {"path": path, "bytes": sz, "error": f"decode:{e}"}

    w, h = im.size
    rec["w"], rec["h"] = w, h
    rec["aspect"] = round(w / h, 3) if h else 0
    rec["mode"] = im.mode
    rec["bpp"] = round(sz / (w * h), 4) if w * h else 0
    rec["format"] = im.format

    small = im.convert("RGB")
    small.thumbnail((640, 640), Image.LANCZOS)
    arr = np.asarray(small)
    gray = np.asarray(small.convert("L"))
    rec["sharp"] = round(laplacian_var(gray), 1)
    rec["bright"] = round(float(gray.mean()), 1)
    rec["contrast"] = round(float(gray.std()), 1)
    rec["color"] = round(colorfulness(arr), 1)

    # 黑边/白边（letterbox）检测：四周最外 5% 边缘的中位亮度极低或极高
    hh, ww = gray.shape
    bw = max(2, int(min(hh, ww) * 0.05))
    edges = [gray[:bw, :], gray[-bw:, :], gray[:, :bw], gray[:, -bw:]]
    rec["edge_dark"] = round(min(float(e.mean()) for e in edges), 1)
    rec["edge_bright"] = round(max(float(e.mean()) for e in edges), 1)

    # 纯色/近纯色图（大量像素同一颜色）
    q = (arr // 16).reshape(-1, 3)
    uniq, cnt = np.unique(q, axis=0, return_counts=True)
    rec["dominant"] = round(float(cnt.max() / cnt.sum()), 3)

    rec["dhash"] = dhash(im)
    return rec


def main():
    mapping = json.load(open(MAP, encoding="utf-8"))
    all_paths = []
    for k, v in mapping.items():
        for p in v:
            all_paths.append((k, p))

    recs = []
    for i, (spot, p) in enumerate(all_paths):
        full = os.path.join(ROOT, p)
        r = analyze(full)
        r["spot"] = spot
        recs.append(r)
        if (i + 1) % 100 == 0:
            print(f"  {i+1}/{len(all_paths)}", flush=True)

    # 重复图检测
    hashes = [(r, r.get("dhash")) for r in recs if r.get("dhash") is not None]
    seen = []
    for r, dh in hashes:
        dup = None
        for r2, dh2 in seen:
            if hamming(dh, dh2) <= 6:
                dup = r2
                break
        if dup:
            r["dup_of"] = dup["path"]
            dup.setdefault("dup_count", 0)
            dup["dup_count"] = dup.get("dup_count", 0) + 1
        else:
            seen.append((r, dh))

    # 评分与问题标签
    def issues(r):
        out = []
        if r.get("error"):
            return ["损坏/缺失"]
        w, h = r["w"], r["h"]
        if w < 700 or h < 420:
            out.append("分辨率过低")
        if r["sharp"] < 18:
            out.append("严重模糊")
        elif r["sharp"] < 45:
            out.append("偏糊")
        if r["color"] < 14:
            out.append("色彩苍白")
        if r["contrast"] < 28:
            out.append("对比度低")
        if r["bright"] < 42:
            out.append("过暗")
        if r["bright"] > 218:
            out.append("过曝")
        if r["edge_dark"] < 22:
            out.append("黑边")
        if r.get("dup_of"):
            out.append("重复图")
        if r["bpp"] < 0.05:
            out.append("过度压缩")
        return out

    for r in recs:
        r["issues"] = issues(r)

    json.dump(recs, open(os.path.join(ROOT, "tools", "audit.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    bad = [r for r in recs if r["issues"]]
    print(f"\n总数 {len(recs)}，有问题 {len(bad)}")
    from collections import Counter
    c = Counter(i for r in recs for i in r["issues"])
    for k, v in c.most_common():
        print(f"  {k}: {v}")

    spots_bad = defaultdict(list)
    for r in recs:
        if r["issues"]:
            spots_bad[r["spot"]].append((r["path"], r["issues"]))
    print(f"涉及景区 {len(spots_bad)}")

    with open(os.path.join(ROOT, "tools", "bad-report.txt"), "w", encoding="utf-8") as f:
        for spot, items in spots_bad.items():
            f.write(f"\n## {spot}\n")
            for p, iss in items:
                f.write(f"  {p}  <- {','.join(iss)}\n")
    print("报告: tools/bad-report.txt")


if __name__ == "__main__":
    main()
