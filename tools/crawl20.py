#!/usr/bin/env python3
"""清理水印/文字叠加/纯招牌图：定点重抓"""
import json, os, sys, hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl, crawl9, baidu_img

ROOT = crawl.ROOT
CAND = os.path.join(ROOT, "tools", "candidates17")
OUT = f"{ROOT}/tools/crawl20-result.json"
MINW, MINH, NEED = 1300, 760, 6

TASKS = {
    "呼伦贝尔大草原·莫尔格勒河景区": ["莫日格勒河 全景", "呼伦贝尔草原 河流 弯", "呼伦贝尔 夏营地", "莫尔格勒河 航拍"],
    "张家界武陵源-天门山旅游区": ["武陵源 峰林 云海", "张家界 袁家界 峰林", "天子山 云海", "张家界 金鞭溪"],
    "毕节织金洞景区": ["织金洞 洞内 景观", "织金洞 溶洞 钟乳石", "织金大峡谷", "织金洞 全景"],
    "清远连州地下河景区": ["连州地下河 洞内", "连州地下河 溶洞 游船", "连州地下河 景区", "连州地下河 钟乳石"],
    "阳江海陵岛大角湾海上丝路旅游区": ["海陵岛 大角湾 海滩", "海陵岛 闸坡 渔港", "海陵岛 十里银滩", "海陵岛 航拍"],
    "百色起义纪念园": ["百色起义纪念园 纪念碑", "百色 起义纪念馆", "百色 右江 风光", "百色起义纪念公园"],
    "宜昌清江画廊景区": ["清江画廊 全景", "清江画廊 游船", "长阳 清江 风光", "清江画廊 倒影峡"],
    "连云港连岛景区": ["连云港 连岛 海滨浴场", "连岛 大沙湾", "连岛 苏马湾", "连云港 连岛 航拍"],
    "潍坊青州古城景区": ["青州古城 偶园", "青州古城 街景", "青州 云门山", "青州古城 阜财门"],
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
            if tried > 90:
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
