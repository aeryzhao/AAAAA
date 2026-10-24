#!/usr/bin/env python3
"""第二轮加强版：每景区抓 4 个候选，供目检时挑选"""
import json, os, sys, hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl, crawl9, baidu_img

ROOT = crawl.ROOT
CAND = os.path.join(ROOT, "tools", "candidates17")
os.makedirs(CAND, exist_ok=True)
OUT = f"{ROOT}/tools/crawl18-result.json"
MINW, MINH, NEED = 1400, 800, 4


def queries2(name):
    base = crawl.clean_name(name)
    first = crawl.re.split(r"[·\-—]", base)[0]
    qs = [f"{base} 风景", f"{base} 风光 全景", f"{base} 航拍", f"{first} 风景",
          f"{base} 景点", f"{first} 旅游 风景"]
    out = []
    for q in qs:
        if q not in out:
            out.append(q)
    return out


def dl(url, site):
    ref = ("https://" + site + "/") if site else "https://image.baidu.com/"
    return crawl.fetch(url, referer=ref, binary=True, timeout=25)


def crawl_one(spot, existing):
    outdir = os.path.join(CAND, crawl.re.sub(r"[^\w\u4e00-\u9fa5]", "_", spot))
    os.makedirs(outdir, exist_ok=True)
    picked, seen, tried = [], set(), 0
    for q in queries2(spot):
        if len(picked) >= NEED:
            break
        try:
            items = baidu_img.search(q, pages=2)
        except Exception:
            continue
        items.sort(key=lambda it: it["width"] * it["height"], reverse=True)
        for it in items:
            if len(picked) >= NEED:
                break
            tried += 1
            if tried > 70:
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
    return spot, picked[:NEED]


def main():
    audit = {x["path"]: x for x in json.load(open(f"{ROOT}/tools/audit15.json", encoding="utf-8"))}
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))
    spots = [s for s, ps in mapping.items() if any(audit.get(p, {}).get("w", 9999) < 1000 for p in ps)]

    existing_all = set()
    for s, ps in mapping.items():
        for p in ps:
            try:
                existing_all.add(crawl.dhash(os.path.join(ROOT, p)))
            except Exception:
                pass

    done = {}
    n = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(crawl_one, s, existing_all): s for s in spots}
        for f in as_completed(futs):
            s = futs[f]
            n += 1
            try:
                _, got = f.result()
                done[s] = got
            except Exception as e:
                print("FAIL", s, e, flush=True)
                done[s] = []
            if n % 15 == 0:
                print(f"[{n}/{len(spots)}] 暂有候选 {sum(len(v) for v in done.values())}", flush=True)
                json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("景区", len(done), "候选", sum(len(v) for v in done.values()),
          "无候选", sum(1 for v in done.values() if not v))


if __name__ == "__main__":
    main()
