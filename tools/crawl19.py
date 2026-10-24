#!/usr/bin/env python3
"""定点补抓：剩余 12 个低清槽位"""
import json, os, sys, hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl, crawl9, baidu_img

ROOT = crawl.ROOT
CAND = os.path.join(ROOT, "tools", "candidates17")
OUT = f"{ROOT}/tools/crawl19-result.json"
MINW, MINH, NEED = 1300, 760, 4

TASKS = {
    "临汾云丘山景区": ["云丘山 塔尔坡 古村", "云丘山 冰洞", "云丘山 祖师顶 风景", "云丘山 秋色"],
    "伊春林海奇石景区": ["汤旺河 石林 风景", "伊春 汤旺河 林海奇石", "伊春 石林 秋色", "汤旺河 国家公园"],
    "淮安周恩来故里景区": ["淮安 周恩来纪念馆", "淮安 驸马巷 故居", "淮安 河下古镇", "淮安 里运河 夜景"],
    "温州雁荡山风景名胜区": ["雁荡山 灵峰 夜景", "雁荡山 大龙湫 瀑布", "雁荡山 灵岩 风景", "雁荡山 云海"],
    "六安天堂寨旅游景区": ["天堂寨 瀑布", "天堂寨 云海", "天堂寨 主峰 风景", "天堂寨 秋色"],
    "九江庐山风景名胜区": ["庐山 三叠泉 瀑布", "庐山 如琴湖", "庐山 云海 日出", "庐山 五老峰"],
    "崇左德天跨国瀑布景区": ["德天瀑布 全景", "德天瀑布 航拍", "德天瀑布 中越", "明仕田园 德天"],
    "三亚蜈支洲岛旅游区": ["蜈支洲岛 航拍", "蜈支洲岛 情人桥", "蜈支洲岛 观日岩", "蜈支洲岛 海景"],
    "克拉玛依世界魔鬼城景区": ["魔鬼城 雅丹 日落", "乌尔禾 魔鬼城 风景", "魔鬼城 雅丹 全景", "魔鬼城 地貌"],
}


def dl(url, site):
    ref = ("https://" + site + "/") if site else "https://image.baidu.com/"
    return crawl.fetch(url, referer=ref, binary=True, timeout=25)


def crawl_one(spot, qs, existing):
    outdir = os.path.join(CAND, crawl.re.sub(r"[^\w\u4e00-\u9fa5]", "_", spot))
    os.makedirs(outdir, exist_ok=True)
    picked, seen, tried = [], set(), 0
    for q in qs:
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
                    if len(data) < 80000:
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
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))
    have = set()
    for s, ps in mapping.items():
        for p in ps:
            try:
                have.add(crawl.dhash(os.path.join(ROOT, p)))
            except Exception:
                pass
    done = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        futs = {ex.submit(crawl_one, s, q, have): s for s, q in TASKS.items()}
        for f in as_completed(futs):
            s = futs[f]
            try:
                _, got = f.result()
                done[s] = got
                print(s, "得", len(got), flush=True)
            except Exception as e:
                print("FAIL", s, e, flush=True)
                done[s] = []
    json.dump(done, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
