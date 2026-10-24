#!/usr/bin/env python3
"""按景区抓取候选高清风景图（360图片源），自动质量筛选"""
import json, os, re, sys, time, hashlib, threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote
import urllib.request
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAND = os.path.join(ROOT, "tools", "candidates")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# 带水印的商业图库 / 素材站
BAD_DOMAIN = ("tuchong", "vcg.com", "veer", "699pic", "58pic", "588ku", "gettyimages",
              "shutterstock", "dreamstime", "123rf", "huitu", "nitu", "tooopen",
              "zcool", "51miz", "pngtree", "lovepik", "bigstock", "photophoto",
              "qiantucdn", "photodelivery", "istockphoto", "hellorf", "gaopinimages")
# 明显不是风景实拍
BAD_TITLE = ("头像", "壁纸", "简笔", "手绘", "矢量", "素材", "模板", "ppt", "word", "excel",
             "地图", "导览", "平面图", "示意图", "线路图", "门票", "logo", "标识", "邮票",
             "纪念币", "宣传册", "封面", "海报", "字体", "表情包", "漫画", "插画", "3d",
             "水印", "黑白", "老照片", "证件", "q版", "png")
GOOD_DOMAIN = ("wikimedia", "wikipedia", "unsplash", "flickr", "ctrip", "mafengwo",
               "qunar", "tuniu", "ly.com", "sohu", "sina", "163.com", "qq.com",
               "xinhuanet", "people.com", "gov.cn", "baidu", "dp.pconline")
lock = threading.Lock()


def fetch(url, referer=None, timeout=20, binary=False):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "zh-CN,zh;q=0.9",
        **({"Referer": referer} if referer else {}),
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read()
    return data if binary else data.decode("utf-8", "ignore")


def clean_name(name):
    n = re.sub(r"_b\d+$", "", name)
    n = re.sub(r"[（(][^）)]*[）)]", "", n)
    return n.strip()


def queries(name):
    base = clean_name(name)
    first = re.split(r"[·\-—]", base)[0]
    qs = [f"{base} 风景", f"{base} 景区", base]
    if first and first != base:
        qs.append(f"{first} 风景")
    out = []
    for q in qs:
        if q not in out:
            out.append(q)
    return out


def search(q, pages=1):
    items = []
    for p in range(pages):
        url = (f"https://image.so.com/j?q={quote(q)}&src=srp&sn={p*30}&pn=30")
        try:
            d = json.loads(fetch(url, referer="https://image.so.com/"))
        except Exception:
            break
        items += d.get("list") or []
        if len(items) >= 40:
            break
    return items


def score_img(path):
    """返回质量指标，不适合返回 None"""
    try:
        im = Image.open(path)
        im.load()
    except Exception:
        return None
    w, h = im.size
    if w < 1100 or h < 650:
        return None
    ar = w / h
    if ar > 2.4 or ar < 0.75:
        return None
    rgb = im.convert("RGB")
    rgb.thumbnail((600, 600), Image.LANCZOS)
    a = np.asarray(rgb)
    g = np.asarray(rgb.convert("L"))
    from numpy.lib.stride_tricks import sliding_window_view
    gf = g.astype(np.float32)
    if gf.shape[0] < 5 or gf.shape[1] < 5:
        return None
    k = np.array([[0, 1, 0], [1, -4, 1], [0, 1, 0]], dtype=np.float32)
    sharp = float((sliding_window_view(gf, (3, 3)) * k).sum(axis=(2, 3)).var())
    r, gg, b = a[:, :, 0].astype(np.float32), a[:, :, 1].astype(np.float32), a[:, :, 2].astype(np.float32)
    rg, yb = r - gg, 0.5 * (r + gg) - b
    colorf = float(np.sqrt(rg.std()**2 + yb.std()**2) + 0.3*np.sqrt(rg.mean()**2 + yb.mean()**2))
    bright = float(g.mean())
    contrast = float(g.std())
    # 白/黑边（LOGO、截图特征）
    hh, ww = g.shape
    bw = max(2, int(min(hh, ww)*0.06))
    edges = [g[:bw, :].mean(), g[-bw:, :].mean(), g[:, :bw].mean(), g[:, -bw:].mean()]
    if max(edges) > 238 or min(edges) < 12:
        return None
    q = (a // 16).reshape(-1, 3)
    u, c = np.unique(q, axis=0, return_counts=True)
    dom = float(c.max()/c.sum())
    if dom > 0.42:
        return None
    if sharp < 22 or colorf < 11 or contrast < 25 or bright < 40 or bright > 232:
        return None
    s = (min(w, 2600)/2600*0.35 + min(sharp, 400)/400*0.35 + min(colorf, 60)/60*0.2 + min(contrast, 70)/70*0.1)
    return {"w": w, "h": h, "sharp": round(sharp, 1), "color": round(colorf, 1),
            "bright": round(bright, 1), "contrast": round(contrast, 1), "score": round(s, 4)}


def dhash(path, size=8):
    im = Image.open(path).convert("L").resize((size+1, size), Image.LANCZOS)
    a = np.asarray(im, dtype=np.int16)
    bits = (a[:, 1:] > a[:, :-1]).flatten()
    v = 0
    for bit in bits:
        v = (v << 1) | int(bit)
    return v


def ok_item(it):
    site = (it.get("site") or it.get("dspurl") or "").lower()
    title = (it.get("title") or "").lower()
    if any(b in site for b in BAD_DOMAIN):
        return False
    if any(b in title for b in BAD_TITLE):
        return False
    try:
        w, h = int(it.get("width", 0)), int(it.get("height", 0))
    except Exception:
        return False
    if w < 1100 or h < 650:
        return False
    ar = w / h if h else 0
    if ar > 2.4 or ar < 0.75:
        return False
    return True


def crawl_spot(spot, need, existing_hashes):
    """为一个景区抓取候选，返回挑选结果"""
    outdir = os.path.join(CAND, re.sub(r"[^\w\u4e00-\u9fa5]", "_", spot))
    os.makedirs(outdir, exist_ok=True)
    picked = []
    seen_hash = set()
    tried = 0
    for q in queries(spot):
        if len(picked) >= need:
            break
        items = search(q, pages=1)
        items = [it for it in items if it.get("img") or it.get("thumb")]
        items = [it for it in items if ok_item(it)]
        def area(it):
            try:
                return int(it.get("width", 0)) * int(it.get("height", 0))
            except Exception:
                return 0
        items.sort(key=area, reverse=True)
        for it in items:
            if len(picked) >= need:
                break
            tried += 1
            if tried > 40:
                break
            url = it.get("img") or it["thumb"]
            fn = os.path.join(outdir, hashlib.md5(url.encode()).hexdigest()[:12] + ".jpg")
            if not os.path.exists(fn):
                try:
                    data = fetch(url, referer="https://image.so.com/", binary=True, timeout=25)
                    if len(data) < 40000:
                        continue
                    open(fn, "wb").write(data)
                except Exception:
                    continue
            m = score_img(fn)
            if not m:
                continue
            try:
                dh = dhash(fn)
            except Exception:
                continue
            if any(bin(dh ^ x).count("1") <= 6 for x in seen_hash) or \
               any(bin(dh ^ x).count("1") <= 6 for x in existing_hashes):
                continue
            seen_hash.add(dh)
            site = (it.get("site") or "").lower()
            bonus = 0.06 if any(g in site for g in GOOD_DOMAIN) else 0.0
            m["score"] = round(m["score"] + bonus, 4)
            m.update({"file": os.path.relpath(fn, ROOT), "title": it.get("title", ""),
                      "q": q, "site": site, "link": it.get("link", "")})
            picked.append(m)
    picked.sort(key=lambda x: x["score"], reverse=True)
    return spot, picked[:need], tried


def main():
    todo = json.load(open(os.path.join(ROOT, "tools", "replace-list.json"), encoding="utf-8"))
    # 每个景区需要几张
    need = {}
    for t in todo:
        need.setdefault(t["spot"], []).append(t)

    audit = json.load(open(os.path.join(ROOT, "tools", "audit.json"), encoding="utf-8"))
    existing = set()
    for r in audit:
        if r.get("dhash") is not None and not r.get("issues"):
            existing.add(r["dhash"])

    prev = {}
    prevfile = os.path.join(ROOT, "tools", "crawl-result.json")
    if os.path.exists(prevfile):
        prev = json.load(open(prevfile, encoding="utf-8"))

    spots = sorted(need.keys(), key=lambda s: -len(need[s]))
    spots = [s for s in spots if s not in prev or not prev[s]]
    print(f"待抓取景区 {len(spots)} 个", flush=True)

    done = dict(prev)
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(crawl_spot, s, len(need[s]), existing): s for s in spots}
        n = 0
        for f in as_completed(futs):
            s = futs[f]
            try:
                spot, picked, tried = f.result()
                done[spot] = picked
                n += 1
                print(f"[{n}/{len(spots)}] {spot} 得{len(picked)}/{len(need[s])} 试{tried}", flush=True)
            except Exception as e:
                print(f"FAIL {s}: {e}", flush=True)
                done[s] = []
            if n % 5 == 0:
                with lock:
                    json.dump(done, open(prevfile, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(done, open(prevfile, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    ok = sum(1 for s in need if len(done.get(s, [])) >= len(need[s]))
    print(f"\n完整满足 {ok}/{len(need)} 个景区")


if __name__ == "__main__":
    main()
