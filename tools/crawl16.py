#!/usr/bin/env python3
"""第二轮：为「低清旧图」槽位批量抓取更高分辨率候选"""
import json, os, sys, time, hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl, crawl9

ROOT = crawl.ROOT
crawl.CAND = os.path.join(ROOT, "tools", "candidates16")
os.makedirs(crawl.CAND, exist_ok=True)
OUT = f"{ROOT}/tools/crawl16-result.json"
MINW, MINH = 1400, 820


def queries2(name):
    base = crawl.clean_name(name)
    qs = [f"{base} 风景", f"{base} 全景", f"{base} 航拍", f"{base} 景区", base]
    out = []
    for q in qs:
        if q not in out:
            out.append(q)
    return out


def ok_hd(it):
    if not crawl.ok_item(it):
        return False
    try:
        return int(it.get("width", 0)) >= MINW and int(it.get("height", 0)) >= MINH
    except Exception:
        return False


def crawl_one(spot, need, existing):
    outdir = os.path.join(crawl.CAND, crawl.re.sub(r"[^\w\u4e00-\u9fa5]", "_", spot))
    os.makedirs(outdir, exist_ok=True)
    picked, seen, tried = [], set(), 0
    for q in queries2(spot):
        if len(picked) >= need:
            break
        try:
            items = crawl.search(q, pages=2)
        except Exception:
            continue
        items = [it for it in items if ok_hd(it)]
        items.sort(key=lambda it: int(it.get("width", 0)) * int(it.get("height", 0)), reverse=True)
        for it in items:
            if len(picked) >= need:
                break
            tried += 1
            if tried > 55:
                break
            url = it.get("img") or it.get("thumb")
            if not url:
                continue
            fn = os.path.join(outdir, hashlib.md5(url.encode()).hexdigest()[:12] + ".jpg")
            if not os.path.exists(fn):
                try:
                    data = crawl.fetch(url, referer="https://image.so.com/", binary=True, timeout=25)
                    if len(data) < 80000:
                        continue
                    open(fn, "wb").write(data)
                except Exception:
                    continue
            m = crawl.score_img(fn)
            if not m or m["w"] < MINW:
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
            site = (it.get("site") or "").lower()
            if any(g in site for g in crawl.GOOD_DOMAIN):
                m["score"] = round(m["score"] + 0.05, 4)
            m.update({"file": os.path.relpath(fn, ROOT), "title": it.get("title", ""),
                      "q": q, "site": site, "link": it.get("link", "")})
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

    prev = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    todo = [s for s in need if s not in prev or not prev[s]]
    print(f"待抓景区 {len(todo)}/{len(need)}，沿用已有 {len(prev)}", flush=True)

    done = dict(prev)
    n = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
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
                done[s] = []
            if n % 10 == 0:
                json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    full = sum(1 for s in need if len(done.get(s, [])) >= need[s])
    part = sum(1 for s in need if 0 < len(done.get(s, [])) < need[s])
    none = sum(1 for s in need if not done.get(s, []))
    print(f"\n满足 {full} / 部分 {part} / 无 {none}")


if __name__ == "__main__":
    main()
