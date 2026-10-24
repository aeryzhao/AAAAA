#!/usr/bin/env python3
"""第二轮补抓：针对复核不通过 + 缺口景区，换检索词、放宽尺寸下限"""
import json, os, re, sys, hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAND = os.path.join(ROOT, "tools", "candidates2")


def score_relaxed(path):
    try:
        im = Image.open(path)
        im.load()
    except Exception:
        return None
    w, h = im.size
    if w < 900 or h < 560:
        return None
    ar = w / h
    if ar > 2.6 or ar < 0.7:
        return None
    rgb = im.convert("RGB")
    rgb.thumbnail((600, 600), Image.LANCZOS)
    a = np.asarray(rgb)
    g = np.asarray(rgb.convert("L"))
    from numpy.lib.stride_tricks import sliding_window_view
    gf = g.astype(np.float32)
    if gf.shape[0] < 5:
        return None
    k = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float32)
    sharp = float((sliding_window_view(gf, (3, 3)) * k).sum(axis=(2, 3)).var())
    r, gg, b = a[:, :, 0].astype(np.float32), a[:, :, 1].astype(np.float32), a[:, :, 2].astype(np.float32)
    rg, yb = r - gg, 0.5 * (r + gg) - b
    colorf = float(np.sqrt(rg.std()**2 + yb.std()**2) + 0.3*np.sqrt(rg.mean()**2 + yb.mean()**2))
    bright = float(g.mean())
    contrast = float(g.std())
    hh, ww = g.shape
    bw = max(2, int(min(hh, ww)*0.06))
    edges = [g[:bw, :].mean(), g[-bw:, :].mean(), g[:, :bw].mean(), g[:, -bw:].mean()]
    if max(edges) > 240 or min(edges) < 10:
        return None
    q = (a // 16).reshape(-1, 3)
    u, c = np.unique(q, axis=0, return_counts=True)
    if float(c.max()/c.sum()) > 0.45:
        return None
    if sharp < 18 or colorf < 10 or contrast < 22 or bright < 38 or bright > 234:
        return None
    s = (min(w, 2600)/2600*0.35 + min(sharp, 400)/400*0.35 + min(colorf, 60)/60*0.2 + min(contrast, 70)/70*0.1)
    return {"w": w, "h": h, "sharp": round(sharp, 1), "score": round(s, 4)}


def variants(name):
    base = crawl.clean_name(name)
    base = re.sub(r"(景区|旅游区|旅游景区|风景名胜区|旅游度假区|文化旅游区|生态旅游区)$", "", base)
    parts = [p for p in re.split(r"[·\-—]", base) if p]
    first = parts[0]
    v = [f"{base} 全景", f"{base} 风景 航拍", f"{base} 美景", base, f"{first} 风光",
         f"{base} 风光 高清", f"{base} 旅游 景色"]
    out = []
    for x in v:
        if x.strip() and x not in out:
            out.append(x)
    return out


def crawl2(spot, need, existing):
    outdir = os.path.join(CAND, re.sub(r"[^\w\u4e00-\u9fa5]", "_", spot))
    os.makedirs(outdir, exist_ok=True)
    picked, seen = [], set()
    tried = 0
    for q in variants(spot):
        if len(picked) >= need or tried > 55:
            break
        items = [it for it in crawl.search(q, pages=1) if (it.get("img") or it.get("thumb")) and crawl.ok_item(it)]
        def area(it):
            try: return int(it.get("width", 0))*int(it.get("height", 0))
            except Exception: return 0
        items.sort(key=area, reverse=True)
        for it in items:
            if len(picked) >= need or tried > 55:
                break
            tried += 1
            url = it.get("img") or it["thumb"]
            fn = os.path.join(outdir, hashlib.md5(url.encode()).hexdigest()[:12] + ".jpg")
            if not os.path.exists(fn):
                try:
                    data = crawl.fetch(url, referer="https://image.so.com/", binary=True, timeout=25)
                    if len(data) < 30000:
                        continue
                    open(fn, "wb").write(data)
                except Exception:
                    continue
            m = score_relaxed(fn)
            if not m:
                continue
            try:
                dh = crawl.dhash(fn)
            except Exception:
                continue
            if any(bin(dh ^ x).count("1") <= 6 for x in seen) or \
               any(bin(dh ^ x).count("1") <= 6 for x in existing):
                continue
            seen.add(dh)
            m.update({"file": os.path.relpath(fn, ROOT), "title": it.get("title", ""),
                      "q": q, "site": (it.get("site") or "").lower(), "link": it.get("link", "")})
            picked.append(m)
    picked.sort(key=lambda x: x["score"], reverse=True)
    return spot, picked[:need]


def main():
    rejects = json.load(open(os.path.join(ROOT, "tools", "reject.json"), encoding="utf-8"))
    todo = json.load(open(os.path.join(ROOT, "tools", "replace-list.json"), encoding="utf-8"))
    crawlres = json.load(open(os.path.join(ROOT, "tools", "crawl-result.json"), encoding="utf-8"))

    rej_idx = set(rejects)
    need = {}
    for t in todo:
        spot = t["spot"]
        cands = crawlres.get(spot, [])
        pos = [x for x in todo if x["spot"] == spot].index(t)
        missing = pos >= len(cands)
        if t["idx"] in rej_idx or missing:
            need[spot] = need.get(spot, 0) + 1

    existing = set()
    audit = json.load(open(os.path.join(ROOT, "tools", "audit.json"), encoding="utf-8"))
    for r in audit:
        if r.get("dhash") is not None:
            existing.add(r["dhash"])

    print(f"补抓景区 {len(need)} 个 / 需图 {sum(need.values())}", flush=True)
    out = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(crawl2, s, n, existing): s for s, n in need.items()}
        i = 0
        for f in as_completed(futs):
            s = futs[f]
            try:
                spot, picked = f.result()
                out[spot] = picked
                i += 1
                print(f"[{i}/{len(need)}] {spot} {len(picked)}/{need[spot]}", flush=True)
            except Exception as e:
                print("FAIL", s, e, flush=True)
                out[s] = []
    json.dump(out, open(os.path.join(ROOT, "tools", "crawl2-result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    ok = sum(1 for s in need if len(out.get(s, [])) >= need[s])
    print(f"满足 {ok}/{len(need)}")


if __name__ == "__main__":
    main()
