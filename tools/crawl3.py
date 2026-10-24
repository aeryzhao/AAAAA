#!/usr/bin/env python3
"""第三轮：用维基共享资源补齐（实拍、无水印）"""
import json, os, re, sys, hashlib, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "tools", "candidates3")
UA = "China5ASceneryImageAudit/1.0 (educational project; contact: codance@local) urllib/3.13"

QUERIES = {
    "安阳殷墟景区": ["殷墟", "Yinxu", "Yin Xu Anyang"],
    "喀什帕米尔旅游区": ["帕米尔高原", "Pamir", "Karakul Lake", "Muztagh Ata"],
    "通化高句丽文物古迹旅游景区": ["高句丽", "Goguryeo", "Guonei City", "Tomb of the General"],
    "徐州云龙湖景区": ["云龙湖", "Yunlong Lake"],
    "鸡西虎头旅游景区": ["虎头要塞", "Hutou", "Ussuri river", "珍宝岛"],
    "绍兴鲁迅故里·沈园景区": ["沈园", "Shen Garden Shaoxing", "Shenyuan"],
    "淮安周恩来故里景区": ["周恩来故居", "Zhou Enlai residence", "Huai'an"],
    "泉州清源山风景名胜区": ["清源山", "Qingyuan Mountain Quanzhou", "老君岩"],
    "西安城墙·碑林历史文化景区": ["西安城墙", "Xi'an city wall", "碑林"],
    "西安秦始皇帝陵博物院景区": ["秦始皇陵", "Mausoleum of the First Qin Emperor", "Terracotta Army"],
    "海东互助土族故土园景区": ["互助土族", "Tu ethnic", "Qinghai Tu"],
    "广安邓小平故里旅游区": ["邓小平故居", "Deng Xiaoping former residence", "Guang'an"],
    "银川水洞沟旅游区": ["水洞沟", "Shuidonggou"],
    "南充朱德故里景区": ["朱德故居", "Zhu De former residence", "Langzhong"],
    "太原晋祠天龙山景区": ["晋祠", "Jinci", "Tianlongshan"],
    "马鞍山采石矶景区": ["采石矶", "Caishi", "Taibai Tower Maanshan"],
}

BADT = ("map", "sign", "plaque", "logo", "stamp", "coin", "diagram", "plan",
        "seal", "stele", "tablet", "poster", "graph", "chart", "document",
        "石碑", "地图", "匾", "牌", "示意", "平面")


def commons(q, limit=12):
    u = ("https://commons.wikimedia.org/w/api.php?action=query&generator=search"
         f"&gsrsearch={urllib.parse.quote(q)}&gsrnamespace=6&gsrlimit={limit}"
         "&prop=imageinfo&iiprop=url|size|extmetadata&iiurlwidth=1900&format=json")
    for attempt in range(3):
        try:
            raw = crawl.fetch(u, timeout=30)
            d = json.loads(raw)
            return list(((d.get("query") or {}).get("pages") or {}).values())
        except Exception as e:
            if "429" in str(e) or "403" in str(e):
                time.sleep(4 * (attempt + 1))
                continue
            return []
    return []
    return []


def score(path):
    try:
        im = Image.open(path); im.load()
    except Exception:
        return None
    w, h = im.size
    if w < 1000 or h < 600:
        return None
    ar = w / h
    if ar > 2.6 or ar < 0.68:
        return None
    rgb = im.convert("RGB"); rgb.thumbnail((600, 600), Image.LANCZOS)
    a = np.asarray(rgb); g = np.asarray(rgb.convert("L"))
    from numpy.lib.stride_tricks import sliding_window_view
    k = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float32)
    gf = g.astype(np.float32)
    sharp = float((sliding_window_view(gf, (3, 3)) * k).sum(axis=(2, 3)).var())
    r, gg, b = a[:, :, 0].astype(np.float32), a[:, :, 1].astype(np.float32), a[:, :, 2].astype(np.float32)
    rg, yb = r - gg, 0.5*(r+gg) - b
    colorf = float(np.sqrt(rg.std()**2 + yb.std()**2) + 0.3*np.sqrt(rg.mean()**2 + yb.mean()**2))
    contrast = float(g.std())
    if sharp < 18 or colorf < 9 or contrast < 20:
        return None
    s = min(w, 3000)/3000*0.45 + min(sharp, 400)/400*0.35 + min(colorf, 60)/60*0.2
    return {"w": w, "h": h, "sharp": round(sharp, 1), "score": round(s, 4)}


def run(spot, need, existing):
    od = os.path.join(OUT, re.sub(r"[^\w\u4e00-\u9fa5]", "_", spot))
    os.makedirs(od, exist_ok=True)
    picked, seen = [], set()
    for q in QUERIES.get(spot, [crawl.clean_name(spot)]):
        if len(picked) >= need:
            break
        pages = commons(q)
        pages.sort(key=lambda p: -(p["imageinfo"][0]["width"]*p["imageinfo"][0]["height"]))
        for p in pages:
            if len(picked) >= need:
                break
            title = p["title"].lower()
            if any(b in title for b in BADT):
                continue
            ii = p["imageinfo"][0]
            if ii["width"] < 1000 or ii["height"] < 600:
                continue
            url = ii.get("thumburl") or ii["url"]
            fn = os.path.join(od, hashlib.md5(url.encode()).hexdigest()[:12] + ".jpg")
            if not os.path.exists(fn):
                try:
                    data = crawl.fetch(url, binary=True, timeout=40)
                    if len(data) < 30000:
                        continue
                    open(fn, "wb").write(data)
                except Exception:
                    continue
            m = score(fn)
            if not m:
                continue
            dh = crawl.dhash(fn)
            if any(bin(dh ^ x).count("1") <= 6 for x in seen) or \
               any(bin(dh ^ x).count("1") <= 6 for x in existing):
                continue
            seen.add(dh)
            m.update({"file": os.path.relpath(fn, ROOT), "title": p["title"][5:],
                      "site": "commons.wikimedia.org", "q": q,
                      "link": f"https://commons.wikimedia.org/wiki/{urllib.parse.quote(p['title'])}"})
            picked.append(m)
    picked.sort(key=lambda x: x["score"], reverse=True)
    return spot, picked[:need]


def main():
    d2 = json.load(open(os.path.join(ROOT, "tools", "crawl2-result.json"), encoding="utf-8"))
    audit = json.load(open(os.path.join(ROOT, "tools", "audit.json"), encoding="utf-8"))
    existing = {r["dhash"] for r in audit if r.get("dhash") is not None}
    # 每个景区还缺几张（人工复核后的结论）
    still = json.load(open(os.path.join(ROOT, "tools", "still-need.json"), encoding="utf-8"))
    out = {}
    for i, (s, n) in enumerate(still.items(), 1):
        for attempt in range(4):
            try:
                spot, picked = run(s, n, existing)
                out[spot] = picked
                print(f"[{i}/{len(still)}] {spot}: {len(picked)}/{n}", flush=True)
                break
            except Exception as e:
                time.sleep(3 * (attempt + 1))
                if attempt == 3:
                    print(f"FAIL {s} {e}", flush=True)
                    out[s] = []
        time.sleep(1.2)
    json.dump(out, open(os.path.join(ROOT, "tools", "crawl3-result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
