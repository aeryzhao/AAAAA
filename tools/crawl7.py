#!/usr/bin/env python3
"""第七轮：替换分辨率不足的遗留图"""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
crawl.CAND = os.path.join(ROOT, "tools", "candidates7")


def main():
    todo = json.load(open(os.path.join(ROOT, "tools", "lowres-list.json"), encoding="utf-8"))
    need = {}
    for t in todo:
        need[t["spot"]] = need.get(t["spot"], 0) + 1
    audit = json.load(open(os.path.join(ROOT, "tools", "audit.json"), encoding="utf-8"))
    existing = {r["dhash"] for r in audit if r.get("dhash") is not None}

    out = {}
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(crawl.crawl_spot, s, n, existing): s for s, n in need.items()}
        i = 0
        for f in as_completed(futs):
            s = futs[f]
            try:
                spot, picked, tried = f.result()
                out[spot] = picked
                i += 1
                print(f"[{i}/{len(need)}] {spot} {len(picked)}/{need[s]}", flush=True)
            except Exception as e:
                out[s] = []
                print("FAIL", s, e, flush=True)
    json.dump(out, open(os.path.join(ROOT, "tools", "crawl7-result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    ok = sum(1 for s in need if len(out.get(s, [])) >= need[s])
    print(f"满足 {ok}/{len(need)}")


if __name__ == "__main__":
    main()
