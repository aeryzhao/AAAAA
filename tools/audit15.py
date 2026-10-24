#!/usr/bin/env python3
"""第二轮全量体检：重点找「分辨率偏低 / 偏糊 / 过度压缩」的旧图"""
import json, os, glob
import numpy as np
from PIL import Image
from numpy.lib.stride_tricks import sliding_window_view

ROOT = "/Users/codance/code/vibecoding/AAAAA"
MAP = f"{ROOT}/images-mapping.json"


def lap(gray):
    g = gray.astype(np.float32)
    k = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float32)
    if g.shape[0] < 3 or g.shape[1] < 3:
        return 0.0
    return float((sliding_window_view(g, (3, 3)) * k).sum(axis=(2, 3)).var())


def norm_sharp(im):
    """统一缩放到 640 宽后测清晰度，跨分辨率可比"""
    w, h = im.size
    s = 640 / w
    g = im.convert("L")
    if abs(s - 1) > 0.02:
        g = g.resize((640, max(1, round(h * s))), Image.LANCZOS)
    return lap(np.asarray(g))


def jpeg_blockiness(im):
    """8x8 块效应强度：过度压缩的强特征"""
    g = np.asarray(im.convert("L").resize((640, max(1, round(im.height * 640 / im.width))),
                                          Image.LANCZOS), dtype=np.float32)
    dh = np.abs(np.diff(g, axis=1))
    dv = np.abs(np.diff(g, axis=0))
    # 列/行边界落在 8 的倍数上的梯度均值 vs 其他
    cols = np.arange(dh.shape[1])
    rows = np.arange(dv.shape[0])
    on = dh[:, (cols + 1) % 8 == 0].mean() + dv[(rows + 1) % 8 == 0, :].mean()
    off = dh[:, (cols + 1) % 8 != 0].mean() + dv[(rows + 1) % 8 != 0, :].mean()
    return float(on / off) if off else 0.0


def main():
    m = json.load(open(MAP, encoding="utf-8"))
    recs = []
    for spot, paths in m.items():
        for i, p in enumerate(paths, 1):
            f = os.path.join(ROOT, p)
            if not os.path.exists(f):
                continue
            im = Image.open(f)
            im.load()
            w, h = im.size
            sz = os.path.getsize(f)
            recs.append({
                "spot": spot, "idx": i, "path": p, "w": w, "h": h,
                "kb": round(sz / 1024),
                "bpp": round(sz / (w * h), 4),
                "sharp": round(norm_sharp(im), 1),
                "blk": round(jpeg_blockiness(im), 3),
            })
    json.dump(recs, open(f"{ROOT}/tools/audit15.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    def q(a, ps):
        return [round(float(np.percentile(a, p)), 1) for p in ps]
    W = [r["w"] for r in recs]
    S = [r["sharp"] for r in recs]
    B = [r["bpp"] for r in recs]
    K = [r["blk"] for r in recs]
    print("宽  p1/p5/p10/p25/p50 :", q(W, [1, 5, 10, 25, 50]))
    print("清晰 p1/p5/p10/p25/p50:", q(S, [1, 5, 10, 25, 50]))
    print("bpp  p1/p5/p10/p25/p50:", q(B, [1, 5, 10, 25, 50]))
    print("块效 p5/p50/p90/p95/p99:", q(K, [5, 50, 90, 95, 99]))
    print("总数", len(recs))

    for thr in (1000, 1100, 1200, 1280):
        print(f"宽<{thr}: {sum(1 for r in recs if r['w'] < thr)}")
    for thr in (30, 40, 50):
        print(f"sharp<{thr}: {sum(1 for r in recs if r['sharp'] < thr)}")
    print("bpp<0.03:", sum(1 for r in recs if r["bpp"] < 0.03))
    print("blk>1.28:", sum(1 for r in recs if r["blk"] > 1.28))


if __name__ == "__main__":
    main()
