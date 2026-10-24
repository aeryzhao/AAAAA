#!/usr/bin/env python3
"""针对复核不合格/候选不足的景区定点重抓"""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import crawl, crawl9

ROOT = crawl.ROOT
crawl.CAND = os.path.join(ROOT, "tools", "candidates10")
os.makedirs(crawl.CAND, exist_ok=True)

TASKS = {
    "中山孙中山故里旅游区": (2, ["翠亨村 孙中山故居", "中山 孙中山故里 纪念馆 建筑",
                                "中山 崖口 稻田 风光", "孙中山故里旅游区 全景"]),
    "佛山长鹿旅游休博园": (1, ["长鹿旅游休博园 全景", "顺德 长鹿农庄 机动游戏",
                              "长鹿休博园 动物王国"]),
    "大连老虎滩海洋公园·极地馆": (2, ["大连老虎滩 极地馆 白鲸", "老虎滩 海洋公园 海兽馆",
                                    "大连 老虎滩 跨海索道", "老虎滩 珊瑚馆 水母"]),
    "宜春明月山旅游区": (1, ["明月山 云谷飞瀑", "明月山 月亮湖 山顶", "宜春 明月山 云海 栈道"]),
    "绵阳北川羌城旅游区": (2, ["北川 吉娜羌寨", "北川羌城 羌族 碉楼 建筑", "北川 巴拿恰 商业街"]),
    "中共一大·二大·四大纪念馆景区": (2, ["中共一大纪念馆 外观", "中共二大会址 石库门",
                                       "中共四大纪念馆 上海", "中共一大会址 纪念馆 内景"]),
    "阿勒泰白沙湖景区": (2, ["白沙湖 阿勒泰 白桦林", "新疆 白沙湖 鸣沙山 湖",
                            "哈巴河 白沙湖 秋色"]),
}


def main():
    res = json.load(open(f"{ROOT}/tools/crawl9-result.json", encoding="utf-8"))
    mapping = json.load(open(f"{ROOT}/images-mapping.json", encoding="utf-8"))
    for spot, (need, qs) in TASKS.items():
        exist = set()
        for p in mapping.get(spot, []):
            try:
                exist.add(crawl.dhash(os.path.join(ROOT, p)))
            except Exception:
                pass
        crawl.queries = lambda name, _q=qs: _q
        got = []
        for attempt in range(3):
            try:
                _, picked, _ = crawl.crawl_spot(spot, need + 3, exist)
                got = picked
                break
            except Exception as e:
                time.sleep(3 * (attempt + 1))
                if attempt == 2:
                    print("FAIL", spot, e, flush=True)
        clean = []
        seen = set()
        for c in got:
            fp = os.path.join(ROOT, c["file"])
            if crawl9.framed(fp):
                continue
            try:
                dh = crawl.dhash(fp)
            except Exception:
                continue
            if any(bin(dh ^ x).count("1") <= 8 for x in seen):
                continue
            seen.add(dh)
            clean.append(c)
        res[spot] = clean
        print(f"{spot} 需{need} 得{len(clean)}", flush=True)
        for c in clean:
            print("   ", c["w"], "x", c["h"], c.get("site", "")[:20], c.get("title", "")[:26], flush=True)
    json.dump(res, open(f"{ROOT}/tools/crawl9-result.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
