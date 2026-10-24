#!/usr/bin/env python3
"""百度图片检索适配层：返回统一候选结构（img/width/height/title/site）"""
import json, re, sys, os, time
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import crawl

BAD_Q = ("攻略", "路线", "门票", "酒店", "民宿", "报价", "多少钱", "跟团", "自驾", "机票",
         "高铁", "天气", "地图", "导览", "简介", "介绍", "作文", "PPT", "海报", "壁纸",
         "头像", "logo", "表情", "手绘", "插画", "简笔", "矢量", "素材", "模板", "行程",
         "必去", "必看", "排行榜", "前十", "大全", "合集", "图片大全")


def search(q, pages=3):
    out = []
    for p in range(pages):
        url = ("https://image.baidu.com/search/acjson?tn=resultjson_com&logid=1&ipn=rj"
               "&ct=201326592&is=&fp=result&word=%s&pn=%d&rn=30" % (quote(q), p * 30))
        try:
            d = json.loads(crawl.fetch(url, referer="https://image.baidu.com/"))
        except Exception:
            break
        its = d.get("data") or []
        if not its:
            break
        for it in its:
            if not it:
                continue
            try:
                w, h = int(it.get("width") or 0), int(it.get("height") or 0)
            except Exception:
                continue
            if w < 1400 or h < 800:
                continue
            ar = w / h if h else 0
            if ar > 2.3 or ar < 0.8:
                continue
            title = it.get("fromPageTitleEnc") or ""
            if any(b.lower() in title.lower() for b in BAD_Q):
                continue
            ru = it.get("replaceUrl") or []
            obj = ""
            if isinstance(ru, list) and ru:
                obj = ru[0].get("ObjURL") or ru[0].get("ObjUrl") or ""
            elif isinstance(ru, str):
                m = re.search(r"'Ob[jJ]URL':\s*'([^']+)'", ru)
                obj = m.group(1) if m else ""
            src = obj or it.get("hoverURL") or it.get("middleURL") or ""
            if not src:
                continue
            out.append({"img": src, "width": w, "height": h, "title": title,
                        "site": (it.get("fromURLHost") or "").lower(),
                        "link": it.get("fromURL") or ""})
        time.sleep(0.15)
    # 去重
    seen, res = set(), []
    for it in out:
        if it["img"] in seen:
            continue
        seen.add(it["img"])
        res.append(it)
    return res


if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "张家界风景"
    r = search(q)
    print(len(r))
    for it in r[:12]:
        print(it["width"], it["height"], it["site"][:24], it["title"][:24], it["img"][:70])
