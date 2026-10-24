#!/usr/bin/env python3
"""博斯腾湖定点重抓：多检索词广撒网，产出候选池供人工目检"""
import json, os, sys, hashlib, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl, crawl9
from urllib.parse import quote

ROOT = crawl.ROOT
SPOT = "巴音郭楞博斯腾湖景区"
CAND = os.path.join(ROOT, "tools", "candidates14")
os.makedirs(CAND, exist_ok=True)

QUERIES = [
    "博斯腾湖 芦苇荡", "博斯腾湖 风景", "博斯腾湖 航拍", "博斯腾湖 金沙滩",
    "博斯腾湖 大河口景区", "博斯腾湖 白鹭洲", "博斯腾湖 莲花 荷塘",
    "博斯腾湖 秋色 芦苇", "新疆 博斯腾湖 湖面 日落", "博斯腾湖 全景",
    "博斯腾湖 睡莲", "博斯腾湖 渔舟",
]
MAX_PER_Q = 6
KEEP = 30


def wikimedia(q, limit=12):
    """维基共享资源检索图片"""
    api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json"
           "&generator=search&gsrnamespace=6&gsrlimit=%d&gsrsearch=%s"
           "&prop=imageinfo&iiprop=url|size|extmetadata&iiurlwidth=1600" % (limit, quote(q)))
    try:
        d = json.loads(crawl.fetch(api))
    except Exception as e:
        print("wiki fail", q, e, flush=True)
        return []
    out = []
    for pid, pg in (d.get("query", {}).get("pages") or {}).items():
        ii = (pg.get("imageinfo") or [{}])[0]
        url = ii.get("thumburl") or ii.get("url")
        if not url:
            continue
        out.append({"img": url, "thumb": url, "title": pg.get("title", ""),
                    "site": "commons.wikimedia.org", "width": ii.get("width", 0),
                    "height": ii.get("height", 0), "link": ii.get("descriptionurl", "")})
    return out


def main():
    existing = set()
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))
    for p in mapping.get(SPOT, []):
        try:
            existing.add(crawl.dhash(os.path.join(ROOT, p)))
        except Exception:
            pass

    seen, picked = set(), []
    for q in QUERIES:
        try:
            items = crawl.search(q, pages=2)
        except Exception as e:
            print("search fail", q, e, flush=True)
            items = []
        items = [it for it in items if crawl.ok_item(it)]
        items.sort(key=lambda it: int(it.get("width", 0)) * int(it.get("height", 0)), reverse=True)
        nq = 0
        for it in items:
            if nq >= MAX_PER_Q:
                break
            url = it.get("img") or it.get("thumb")
            if not url:
                continue
            fn = os.path.join(CAND, hashlib.md5(url.encode()).hexdigest()[:12] + ".jpg")
            if not os.path.exists(fn):
                try:
                    data = crawl.fetch(url, referer="https://image.so.com/", binary=True, timeout=25)
                    if len(data) < 50000:
                        continue
                    open(fn, "wb").write(data)
                except Exception:
                    continue
            m = crawl.score_img(fn)
            if not m:
                continue
            try:
                dh = crawl.dhash(fn)
            except Exception:
                continue
            if any(bin(dh ^ x).count("1") <= 8 for x in seen) or \
               any(bin(dh ^ x).count("1") <= 8 for x in existing):
                continue
            seen.add(dh)
            nq += 1
            m.update({"file": os.path.relpath(fn, ROOT), "title": it.get("title", ""),
                      "q": q, "site": (it.get("site") or "").lower(), "link": it.get("link", "")})
            picked.append(m)
        print(f"{q} 新增{nq} 累计{len(picked)}", flush=True)

    # 维基共享资源
    for wq in ["Bosten Lake", "Bosten Lake Xinjiang", "Bagrash Kol"]:
        for it in wikimedia(wq):
            url = it["img"]
            fn = os.path.join(CAND, "w" + hashlib.md5(url.encode()).hexdigest()[:11] + ".jpg")
            if not os.path.exists(fn):
                try:
                    data = crawl.fetch(url, referer="https://commons.wikimedia.org/", binary=True)
                    if len(data) < 50000:
                        continue
                    open(fn, "wb").write(data)
                except Exception:
                    continue
            m = crawl.score_img(fn)
            if not m:
                continue
            try:
                dh = crawl.dhash(fn)
            except Exception:
                continue
            if any(bin(dh ^ x).count("1") <= 8 for x in seen):
                continue
            seen.add(dh)
            m.update({"file": os.path.relpath(fn, ROOT), "title": it["title"], "q": wq,
                      "site": "commons.wikimedia.org", "link": it["link"]})
            picked.append(m)
        time.sleep(0.6)

    picked.sort(key=lambda x: x["score"], reverse=True)
    picked = picked[:KEEP]
    for i, c in enumerate(picked, 1):
        c["idx"] = i
    json.dump(picked, open(f"{ROOT}/tools/crawl14-bosten.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"\n候选池 {len(picked)} 张")
    for c in picked:
        print(f"{c['idx']:2d} {c['w']}x{c['h']} s={c['score']} {c['site'][:24]:24s} {c['title'][:26]}",
              flush=True)


if __name__ == "__main__":
    main()
