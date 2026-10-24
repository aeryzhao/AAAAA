#!/usr/bin/env python3
"""把筛选出的候选图落盘替换原图，并更新 images-mapping.json"""
import json, os, shutil, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKUP = os.path.join(ROOT, "tools", "originals")
MAXW = 1600
QUALITY = 88


def save_as_jpeg(src, dst):
    im = Image.open(src)
    im = im.convert("RGB")
    if im.width > MAXW:
        h = int(im.height * MAXW / im.width)
        im = im.resize((MAXW, h), Image.LANCZOS)
    im.save(dst, "JPEG", quality=QUALITY, optimize=True, progressive=True)
    return im.size


def main(dry=False):
    todo = json.load(open(os.path.join(ROOT, "tools", "replace-list.json"), encoding="utf-8"))
    crawl = json.load(open(os.path.join(ROOT, "tools", "crawl-result.json"), encoding="utf-8"))
    mapping = json.load(open(os.path.join(ROOT, "images-mapping.json"), encoding="utf-8"))
    os.makedirs(BACKUP, exist_ok=True)

    # 按景区分配：每个景区按出现顺序取候选
    by_spot = {}
    for t in todo:
        by_spot.setdefault(t["spot"], []).append(t)

    applied, failed = [], []
    for spot, items in by_spot.items():
        cands = crawl.get(spot, [])
        for i, t in enumerate(items):
            if i >= len(cands):
                failed.append(t)
                continue
            c = cands[i]
            src = os.path.join(ROOT, c["file"])
            old_rel = t["path"].replace(ROOT + "/", "")
            # 原图备份
            bak = os.path.join(BACKUP, old_rel.replace("images/", ""))
            os.makedirs(os.path.dirname(bak), exist_ok=True)
            new_rel = os.path.splitext(old_rel)[0] + ".jpg"
            dst = os.path.join(ROOT, new_rel)
            if dry:
                applied.append((old_rel, new_rel))
                continue
            if os.path.exists(os.path.join(ROOT, old_rel)) and not os.path.exists(bak):
                shutil.copy2(os.path.join(ROOT, old_rel), bak)
            size = save_as_jpeg(src, dst)
            # 原文件若是不同扩展名，删除旧的
            if os.path.abspath(os.path.join(ROOT, old_rel)) != os.path.abspath(dst):
                if os.path.exists(os.path.join(ROOT, old_rel)):
                    os.remove(os.path.join(ROOT, old_rel))
            # 更新 mapping
            lst = mapping.get(spot, [])
            for k, v in enumerate(lst):
                if v == old_rel or os.path.splitext(v)[0] == os.path.splitext(old_rel)[0]:
                    lst[k] = new_rel
            mapping[spot] = lst
            applied.append((old_rel, new_rel, size, c.get("site"), c.get("title", "")[:30]))

    if not dry:
        json.dump(mapping, open(os.path.join(ROOT, "images-mapping.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
        json.dump([{"old": a[0], "new": a[1], "site": a[3], "title": a[4]} for a in applied],
                  open(os.path.join(ROOT, "tools", "applied.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)

    print(f"已替换 {len(applied)}，缺图 {len(failed)}")
    if failed:
        json.dump(failed, open(os.path.join(ROOT, "tools", "still-missing.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        for f in failed[:20]:
            print("  缺:", f["spot"], f["path"])


if __name__ == "__main__":
    main(dry="--dry" in sys.argv)
