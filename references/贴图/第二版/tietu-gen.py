#!/usr/bin/env python3
"""第二版贴图生成：封面 3:4（直接复用第 6 步 publish-gen 的 发布/封面-3-4.png）+
3 张 P 模板 3:4 渲染（人物①=tietu-34-P2.html、人物②=tietu-34-P3.html、行动=tietu-34-P4.html），
共 4 张，输出到 <copy.js 所在目录>../贴图/第二版/。第一版 xhs-gen 贴图不受影响。

用法：python tietu-gen.py "output/{日期}-{主题}/视频/{主题}.js" [--out 输出目录]

P2/P3/P4 的 3:4 模板为 P2/P3/P4视频模板-V1.html 的复制改造（body 1080×1440、.stage 移除
translateY(-140px)、素材路径加 视频/ 前缀）；渲染动画完成态截图（screen_max_rel + 缓冲），
模板引用的 视频结构步骤3.js 被路由为当期 copy.js 内容。

依赖：playwright（与 video-gen.py 一致）。
"""
import argparse
import importlib.util
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent  # references/贴图/第二版
VG_PATH = HERE.parent.parent / "视频" / "脚本" / "video-gen.py"


def load_vg():
    spec = importlib.util.spec_from_file_location('vg', VG_PATH)
    vg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vg)
    return vg


TW, TH = 1080, 1440  # 3:4 竖方
# (copy.js 屏 id, 3:4 模板文件名, 输出命名)
SCREENS = [(2, 'tietu-34-P2.html', '2-人物1'),
           (3, 'tietu-34-P3.html', '3-人物2'),
           (4, 'tietu-34-P4.html', '4-行动')]


def render_screens(copy_js, copy, outdir):
    """渲染 P2/P3/P4 的 3:4 动画完成态截图；模板引用的 视频结构步骤3.js 路由为 copy.js 内容。"""
    copy_src = Path(copy_js).read_text(encoding="utf-8")
    outdir.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for idx, tpl_name, tag in SCREENS:
            tpl = HERE / tpl_name
            if not tpl.exists():
                errors.append(f"缺模板 {tpl}")
                continue
            pg = b.new_page(viewport={"width": TW, "height": TH}, device_scale_factor=1)
            pg.route(lambda url: unquote(url).endswith('视频结构步骤3.js'),
                     lambda r: r.fulfill(status=200, content_type='application/javascript', body=copy_src))
            pg.on("pageerror", lambda e, idx=idx: errors.append(f"s{idx} pageerror: {e}"))
            pg.goto(tpl.resolve().as_uri(), wait_until="load")
            pg.evaluate("document.fonts.ready")
            wait = vg.screen_max_rel(copy, f"s{idx}") + 1600
            pg.wait_for_timeout(wait)
            out = outdir / f"{tag}.png"
            pg.screenshot(path=str(out), type="png")
            print(f"  {tag} -> {out}（等 {wait / 1000:.1f}s）", flush=True)
            pg.close()
        b.close()
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("copy_js", help="copy.js 路径（内容源）")
    ap.add_argument("--out", default=None, help="输出目录（默认 <copy.js 所在目录>../贴图/第二版）")
    args = ap.parse_args()

    global vg
    vg = load_vg()

    copy_js = Path(args.copy_js).resolve()
    copy = vg.parse_copy(copy_js)
    outdir = Path(args.out).resolve() if args.out else copy_js.parent.parent / "贴图" / "第二版"

    print(f"第二版贴图 -> {outdir}", flush=True)
    outdir.mkdir(parents=True, exist_ok=True)

    # 封面：直接复用第 6 步 publish-gen 生成的 封面-3-4.png
    cover_src = copy_js.parent / "发布" / "封面-3-4.png"
    if not cover_src.exists():
        sys.exit(f"缺封面源 {cover_src}，请先运行 publish-gen.py 生成四画幅封面")
    cover_dst = outdir / "1-封面.png"
    shutil.copy2(cover_src, cover_dst)
    print(f"  1-封面 -> {cover_dst}（复制 发布/封面-3-4.png）", flush=True)

    errors = render_screens(copy_js, copy, outdir)
    if errors:
        print("渲染报错（已尽力渲染，请核查）：", flush=True)
        for e in errors[:20]:
            print("  ", e, flush=True)
    print(f"DONE: 第二版贴图已生成到 {outdir}（4 张：封面/人物1/人物2/行动）", flush=True)


if __name__ == "__main__":
    main()
