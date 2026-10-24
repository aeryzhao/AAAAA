#!/usr/bin/env python3
"""汇总四轮抓取结果，为每个待换图槽位确定最终候选"""
import json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POOLS = {
    "p1": "crawl-result.json", "p2": "crawl2-result.json",
    "p3": "crawl3-result.json", "p4": "crawl4-result.json", "p5": "crawl5-result.json",
}
# 人工复核后指定的替换（idx -> 池:序号）
OVERRIDE = {
    11: ("p2", 1), 113: ("p2", 1), 127: ("p2", 1), 174: ("p2", 1),
    188: ("p2", 1), 193: ("p2", 1), 194: ("p2", 2), 197: ("p2", 1),
    199: ("p2", 1), 204: ("p2", 1), 388: ("p2", 1), 419: ("p3", 1),
    424: ("p2", 1), 446: ("p3", 1), 456: ("p2", 1), 479: ("p2", 1),
    495: ("p3", 1), 496: ("p2", 1), 507: ("p2", 1), 532: ("p2", 1),
    545: ("p2", 1), 638: ("p2", 1), 651: ("p2", 1), 739: ("p3", 1),
    748: ("p2", 1), 749: ("p3", 1), 778: ("p2", 1), 786: ("p3", 1),
    799: ("p3", 1), 842: ("p2", 1), 241: ("p5", 3), 728: ("p4", 3),
    155: ("p4", 1), 156: ("p3", 1), 157: ("p2", 3), 307: ("p4", 1),
    308: ("p4", 2), 376: ("p3", 1), 382: ("p4", 1), 383: ("p4", 2),
    759: ("p4", 1),
}
# 按景区补齐（用于 pass1 没有候选的槽位）
EXTRA = {
    "肇庆星湖风景名胜区": [("p2", 1)],
    "日喀则扎什伦布寺景区": [("p2", 1)],
    "保定清西陵景区": [("p2", 1)],
    "淮安周恩来故里景区": [("p3", 1), ("p5", 1), ("p5", 3)],
    "南昌滕王阁旅游区": [("p2", 1)],
    "广安邓小平故里旅游区": [("p3", 1), ("p5", 1)],
    "南充朱德故里景区": [("p2", 1), ("p3", 1), ("p5", 3)],
    "安阳殷墟景区": [("p4", 1), ("p3", 1), ("p2", 3)],
    "喀什帕米尔旅游区": [("p4", 1), ("p4", 2)],
    "鸡西虎头旅游景区": [("p4", 1), ("p4", 2)],
    "西安秦始皇帝陵博物院景区": [("p4", 3)],
    "银川水洞沟旅游区": [("p4", 1)],
    "通化高句丽文物古迹旅游景区": [("p3", 1)],
    "徐州云龙湖景区": [("p3", 1)],
    "绍兴鲁迅故里·沈园景区": [("p3", 1)],
    "泉州清源山风景名胜区": [("p3", 1)],
    "西安城墙·碑林历史文化景区": [("p3", 1)],
    "海东互助土族故土园景区": [("p3", 1)],
    "太原晋祠天龙山景区": [("p3", 1)],
    "马鞍山采石矶景区": [("p3", 1)],
    "吐鲁番葡萄沟景区": [("p5", 2), ("p5", 3)],
    "乐山东方佛都景区": [("p5", 3)],
}


def main():
    pools = {k: json.load(open(os.path.join(ROOT, "tools", v), encoding="utf-8"))
             for k, v in POOLS.items() if os.path.exists(os.path.join(ROOT, "tools", v))}
    todo = json.load(open(os.path.join(ROOT, "tools", "replace-list.json"), encoding="utf-8"))

    by_spot = {}
    for t in todo:
        by_spot.setdefault(t["spot"], []).append(t)

    used = {k: set() for k in pools}
    plan, unassigned = [], []

    for spot, slots in by_spot.items():
        p1 = pools.get("p1", {}).get(spot, [])
        p1_i = 0
        extra = list(EXTRA.get(spot, []))
        extra_i = 0
        for t in slots:
            pick = None
            if t["idx"] in OVERRIDE:
                pool, pos = OVERRIDE[t["idx"]]
                lst = pools.get(pool, {}).get(spot, [])
                if len(lst) >= pos:
                    pick = (pool, pos - 1, lst[pos - 1])
            if pick is None:
                if p1_i < len(p1):
                    pick = ("p1", p1_i, p1[p1_i])
                    used["p1"].add((spot, p1_i))
                    p1_i += 1
            if pick is None:
                while extra_i < len(extra):
                    pool, pos = extra[extra_i]
                    key = (pool, pos - 1)
                    if (spot, pool, key[1]) not in used[pool]:
                        lst = pools.get(pool, {}).get(spot, [])
                        if len(lst) >= pos:
                            pick = (pool, pos - 1, lst[pos - 1])
                            used[pool].add((spot, pool, key[1]))
                            extra_i += 1
                            break
                        used[pool].add((spot, pool, key[1]))
                    extra_i += 1
            if pick is None:
                unassigned.append(t)
                continue
            plan.append({"idx": t["idx"], "spot": spot, "path": t["path"],
                         "file": pick[2]["file"], "site": pick[2].get("site", ""),
                         "pool": pick[0], "w": pick[2]["w"], "h": pick[2]["h"]})

    json.dump(plan, open(os.path.join(ROOT, "tools", "plan.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"已定 {len(plan)} / 待定 {len(unassigned)}")
    for u in unassigned:
        print("  待定:", u["idx"], u["spot"])
    # 每个景区最终图片数
    print("\n槽位分配异常检查（同一景区重复用同一文件）:")
    seen = {}
    for p in plan:
        k = (p["spot"], p["file"])
        if k in seen:
            print("  重复:", p["spot"], p["file"])
        seen[k] = 1


if __name__ == "__main__":
    main()
