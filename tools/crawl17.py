#!/usr/bin/env python3
"""第二轮：百度图片源为「低清旧图」槽位批量抓高清候选"""
import json, os, sys, time, hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl, crawl9, baidu_img

ROOT = crawl.ROOT
CAND = os.path.join(ROOT, "tools", "candidates17")
os.makedirs(CAND, exist_ok=True)
OUT = f"{ROOT}/tools/crawl17-result.json"
MINW, MINH = 1400, 800


def queries2(name):
    base = crawl.clean_name(name)
    # 主名去掉连接符后的第一个片段，避免过长检索词
    first = crawl.re.split(r"[·\-—]", base)[0]
    qs = [f"{base} 风景", f"{base} 风光 全景", f"{first} 风景", f"{base} 航拍"]
    out = []
    for q in qs:
        if q not in out:
            out.append(q)
    return out


def dl(url, site):
    ref = ("https://" + site + "/") if site else "https://image.baidu.com/"
    return crawl.fetch(url, referer=ref, binary=True, timeout=25)


def crawl_one(spot, need, existing):
    outdir = os.path.join(CAND, crawl.re.sub(r"[^\w\u4e00-\u9fa5]", "_", spot))
    os.makedirs(outdir, exist_ok=True)
    picked, seen, tried = [], set(), 0
    for q in queries2(spot):
        if len(picked) >= need:
            break
        try:
            items = baidu_img.search(q, pages=3)
        except Exception as e:
            print("search fail", q, e, flush=True)
            items = []
        items.sort(key=lambda it: it["width"] * it["height"], reverse=True)
        for it in items:
            if len(picked) >= need:
                break
            tried += 1
            if tried > 60:
                break
            fn = os.path.join(outdir, hashlib.md5(it["img"].encode()).hexdigest()[:12] + ".jpg")
            if not os.path.exists(fn):
                try:
                    data = dl(it["img"], it["site"])
                    if len(data) < 90000:
                        continue
                    open(fn, "wb").write(data)
                except Exception:
                    continue
            m = crawl.score_img(fn)
            if not m or m["w"] < MINW or m["h"] < MINH:
                continue
            if crawl9.framed(fn):
                continue
            try:
                dh = crawl.dhash(fn)
            except Exception:
                continue
            if any(bin(dh ^ x).count("1") <= 8 for x in seen) or \
               any(bin(dh ^ x).count("1") <= 8 for x in existing):
                continue
            seen.add(dh)
            m.update({"file": os.path.relpath(fn, ROOT), "title": it["title"],
                      "q": q, "site": it["site"], "link": it["link"]})
            picked.append(m)
    picked.sort(key=lambda x: x["score"], reverse=True)
    return spot, picked[:need]


def main():
    audit = {x["path"]: x for x in json.load(open(f"{ROOT}/tools/audit15.json", encoding="utf-8"))}
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))

    need = {}
    for spot, paths in mapping.items():
        bad = [p for p in paths if audit.get(p, {}).get("w", 9999) < 1000]
        if bad:
            need[spot] = min(3, len(bad))

    existing_all = set()
    for spot, paths in mapping.items():
        for p in paths:
            try:
                existing_all.add(crawl.dhash(os.path.join(ROOT, p)))
            except Exception:
                pass

    prev = {}
    if os.path.exists(OUT):
        prev = json.load(open(OUT, encoding="utf-8"))
    todo = [s for s in need if len(prev.get(s, [])) < need[s]]
    print(f"待抓 {len(todo)}/{len(need)}", flush=True)

    done = dict(prev)
    n = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(crawl_one, s, need[s], existing_all): s for s in todo}
        for f in as_completed(futs):
            s = futs[f]
            n += 1
            try:
                _, got = f.result()
                done[s] = got
                print(f"[{n}/{len(todo)}] {s} 需{need[s]} 得{len(got)}", flush=True)
            except Exception as e:
                print(f"FAIL {s}: {e}", flush=True)
                done.setdefault(s, [])
            if n % 10 == 0:
                json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    full = sum(1 for s in need if len(done.get(s, [])) >= need[s])
    part = sum(1 for s in need if 0 < len(done.get(s, [])) < need[s])
    none = sum(1 for s in need if not done.get(s, []))
    print(f"\n满足 {full} / 部分 {part} / 无 {none}")


if __name__ == "__main__":
    main()
