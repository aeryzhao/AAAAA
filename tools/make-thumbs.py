#!/usr/bin/env python3
"""给列表卡片生成多尺寸 WebP 缩略图（480 / 960 宽）。

用法：
  python3 tools/make-thumbs.py            # 只补缺失或比原图旧的
  python3 tools/make-thumbs.py --force    # 全量重生成
  python3 tools/make-thumbs.py --check    # 只检查完整性

输出：images/thumbs/<宽>/<原文件名>.webp
原图（images/*.jpg）不被改动，详情弹窗仍使用原图。
需要 Pillow（DSH 环境可用 bundled Python 运行）。
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
MAPPING = ROOT / 'images-mapping.json'
OUT_DIR = ROOT / 'images' / 'thumbs'
# 480 宽用于普通屏卡片，960 宽用于 2x/3x 屏与窄屏放大的卡片
SIZES = {480: 78, 960: 80}


def load_sources():
    data = json.loads(MAPPING.read_text(encoding='utf-8'))
    seen = set()
    sources = []
    for group in data.values():
        for rel in group or []:
            if rel not in seen:
                seen.add(rel)
                sources.append(rel)
    return sources


def thumb_path(rel: str, width: int) -> Path:
    name = Path(rel).name
    return OUT_DIR / str(width) / (Path(name).stem + '.webp')


def build_one(args):
    rel, width, quality, force = args
    src = ROOT / rel
    dest = thumb_path(rel, width)
    if not force and dest.exists() and dest.stat().st_mtime >= src.stat().st_mtime:
        return 0, dest.stat().st_size, 'skip'
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix('.tmp.webp')
    try:
        with Image.open(src) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode != 'RGB':
                im = im.convert('RGB')
            h = max(1, round(im.height * width / im.width))
            resized = im.resize((width, h), Image.Resampling.LANCZOS)
            resized.save(tmp, 'WEBP', quality=quality, method=4)
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink()
    return 1, dest.stat().st_size, 'done'


def git_index_paths():
    try:
        out = subprocess.check_output(['git', 'ls-files', '-z', '--', 'images'], cwd=ROOT)
    except Exception:
        return None
    return {p for p in out.decode('utf-8').split('\0') if p}


def check(sources):
    missing = []
    for rel in sources:
        for width in SIZES:
            p = thumb_path(rel, width)
            if not p.exists():
                missing.append(str(p.relative_to(ROOT)))
    if missing:
        print(f'缺失 {len(missing)} 个缩略图，例如：')
        for m in missing[:10]:
            print('  ' + m)
        return 1
    tracked = git_index_paths()
    if tracked is not None:
        wrong_case = [rel for rel in sources if rel not in tracked]
        if wrong_case:
            print(f'大小写不一致：{len(wrong_case)} 个 mapping 路径与 git 索引中的实际文件名不同（Linux / GitHub Pages 会 404）：')
            for w in wrong_case[:10]:
                print('  ' + w)
            return 1
    print(f'OK：{len(sources)} 张原图 × {len(SIZES)} 个尺寸 = {len(sources) * len(SIZES)} 个缩略图齐全')
    return 0


def main():
    parser = argparse.ArgumentParser(description='生成列表卡片的多尺寸 WebP 缩略图')
    parser.add_argument('--force', action='store_true', help='忽略已有文件，全量重生成')
    parser.add_argument('--check', action='store_true', help='只检查缩略图完整')
    parser.add_argument('--workers', type=int, default=min(4, os.cpu_count() or 1))
    args = parser.parse_args()

    sources = load_sources()
    if args.check:
        raise SystemExit(check(sources))

    tasks = [(rel, width, q, args.force) for rel in sources for width, q in SIZES.items()]
    started = time.time()
    done = skipped = 0
    total_bytes = 0
    print(f'生成 {len(tasks)} 个缩略图，{args.workers} 个进程…', flush=True)
    if args.workers <= 1:
        results = (build_one(t) for t in tasks)
    else:
        pool = ProcessPoolExecutor(max_workers=args.workers)
        results = pool.map(build_one, tasks, chunksize=8)
    for i, (did, size, status) in enumerate(results, 1):
        done += did
        skipped += (status == 'skip')
        total_bytes += size
        if i % 200 == 0:
            print(f'  {i}/{len(tasks)}…', flush=True)
    if args.workers > 1:
        pool.shutdown(wait=True)
    print(f'完成：新生成 {done}，跳过 {skipped}，共 {total_bytes / 1048576:.1f} MB，用时 {time.time() - started:.1f}s')
    print('检查：', 'OK' if check(sources) == 0 else 'FAILED')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
