#!/usr/bin/env python3
"""封面生成脚本：填充模板占位符，用无头浏览器渲染 PNG。

用法：python cover-gen.py <输出PNG路径> <标题> <期次信息>
示例：python cover-gen.py output/2026-08-07-小个体低成本获客思路/2026-08-07-小个体低成本获客思路.png 小个体低成本获客思路 "本期：低成本获客｜5 位思想者｜5 条行动"
"""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

def main():
    if len(sys.argv) != 4:
        sys.exit("用法: python cover-gen.py <输出PNG> <标题> <期次信息>")

    out_png, title, meta = sys.argv[1], sys.argv[2], sys.argv[3]
    template_path = Path(__file__).resolve().parent / "cover-template.html"

    html = template_path.read_text(encoding="utf-8")
    html = html.replace("{{TITLE}}", title).replace("{{META}}", meta)
    # 头像素材相对路径 → 绝对 file:// URI：临时 HTML 写在系统 temp 目录，相对路径解析不到素材（曾致封面左边头像空白）
    avatar_src = Path(__file__).resolve().parent.parent / "视频" / "素材" / "图片拟人化与动画生成.png"
    html = html.replace("../视频/素材/图片拟人化与动画生成.png", avatar_src.as_uri())

    tmp_html = Path(tempfile.mkstemp(suffix=".html")[1])
    tmp_html.write_text(html, encoding="utf-8")

    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    browser = next((p for p in candidates if os.path.exists(p)), None)
    if not browser:
        tmp_html.unlink()
        sys.exit("未找到可用的 Edge 或 Chrome，无法生成封面")

    out_path = Path(out_png).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        [
            browser,
            "--headless",
            "--disable-gpu",
            "--screenshot=" + str(out_path),
            "--window-size=1410,600",
            "--virtual-time-budget=5000",
            tmp_html.as_uri(),
        ],
        check=False,
        capture_output=True,
    )

    if result.returncode != 0 or not out_path.exists():
        tmp_html.unlink(missing_ok=True)
        sys.exit(f"封面生成失败: {result.stderr.decode(errors='ignore')[:300]}")

    for _ in range(5):
        try:
            tmp_html.unlink()
            break
        except PermissionError:
            time.sleep(0.5)
    print(f"Cover generated: {out_path}")

if __name__ == "__main__":
    main()
