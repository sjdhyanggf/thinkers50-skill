# -*- coding: utf-8 -*-
"""从 Fontsource (jsdelivr) 下载中文字体子集字库到本地 fonts/<name>/。
用法: python download_font.py <fontsource-package-name>"""
import os
import re
import sys
import urllib.request

name = sys.argv[1]
base_url = f"https://cdn.jsdelivr.net/npm/@fontsource/{name}/"
outdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), name)
os.makedirs(os.path.join(outdir, "files"), exist_ok=True)

css = urllib.request.urlopen(base_url + "index.css").read().decode("utf-8")

refs = sorted(set(re.findall(r"url\(\./files/([^)]+?\.woff2)\)", css)))
print(f"{name}: {len(refs)} woff2 subsets")

for i, ref in enumerate(refs, 1):
    path = os.path.join(outdir, "files", ref)
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        continue
    try:
        data = urllib.request.urlopen(base_url + "files/" + ref, timeout=30).read()
        open(path, "wb").write(data)
        print(f"  [{i}/{len(refs)}] {ref} ({len(data)//1024}KB)")
    except Exception as e:
        print(f"  [{i}/{len(refs)}] FAIL {ref}: {e}")

# 仅保留 woff2 引用，去掉 woff（未下载）
cleaned = re.sub(r",\s*url\(\./files/[^)]+?\.woff\)\s*format\('woff'\)", "", css)
open(os.path.join(outdir, "index.css"), "w", encoding="utf-8").write(cleaned)
print("index.css cleaned, done")
