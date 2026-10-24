#!/usr/bin/env python3
"""按 plan.json 落地替换图片"""
import json, os, shutil, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BAK = os.path.join(ROOT, "tools", "originals")
MAXW, Q = 1600, 88


def save_jpeg(src, dst):
    im = Image.open(src).convert("RGB")
    if im.width > MAXW:
        im = im.resize((MAXW, int(im.height * MAXW / im.width)), Image.LANCZOS)
    im.save(dst, "JPEG", quality=Q, optimize=True, progressive=True)
    return im.size


def main():
    plan = json.load(open(os.path.join(ROOT, "tools", "plan.json"), encoding="utf-8"))
    mapping = json.load(open(os.path.join(ROOT, "images-mapping.json"), encoding="utf-8"))
    os.makedirs(BAK, exist_ok=True)
    done = 0
    for p in plan:
        old_rel = p["path"].replace(ROOT + "/", "")
        old_abs = os.path.join(ROOT, old_rel)
        src_abs = os.path.join(ROOT, p["file"])
        if not os.path.exists(src_abs):
            print("跳过(源不存在)", p["file"], p["spot"])
            continue
        bak = os.path.join(BAK, old_rel.replace("images/", "", 1))
        os.makedirs(os.path.dirname(bak), exist_ok=True)
        if os.path.exists(old_abs) and not os.path.exists(bak):
            shutil.copy2(old_abs, bak)
        new_rel = os.path.splitext(old_rel)[0] + ".jpg"
        new_abs = os.path.join(ROOT, new_rel)
        size = save_jpeg(src_abs, new_abs)
        if os.path.abspath(old_abs) != os.path.abspath(new_abs) and os.path.exists(old_abs):
            os.remove(old_abs)
        lst = mapping.get(p["spot"], [])
        for i, v in enumerate(lst):
            if os.path.splitext(v)[0] == os.path.splitext(old_rel)[0]:
                lst[i] = new_rel
        mapping[p["spot"]] = lst
        p["new"] = new_rel
        p["final_size"] = size
        done += 1
    json.dump(mapping, open(os.path.join(ROOT, "images-mapping.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    json.dump(plan, open(os.path.join(ROOT, "tools", "applied.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"替换完成 {done}/{len(plan)}")


if __name__ == "__main__":
    main()
