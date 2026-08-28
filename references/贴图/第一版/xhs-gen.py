#!/usr/bin/env python3
"""根据 thinkers50 输出文档生成公众号图文贴图与发布文案。

用法：python xhs-gen.py <文档md路径>
- 解析文档：主题、开篇引言、人物（英文名/中文名、身份）、核心观点、前 5 条行动
- 读取 <md同目录>/贴图/公众号发布指南.md 的公众号题目与金句卡钩子
- 输出到 <md同目录>/贴图/：1 张主题封面卡 + 每位人物 1 张金句卡 + 1 张行动卡（1080×1440，3:4 竖图，文件名带顺序号）+ 1 份公众号发布文案（txt）
"""
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def find_browser():
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    return next((p for p in candidates if os.path.exists(p)), None)


def safe_unlink(path, retries=5):
    for _ in range(retries):
        try:
            path.unlink()
            return
        except PermissionError:
            time.sleep(0.5)


def render(html_text, out_path):
    fd, html_name = tempfile.mkstemp(suffix=".html")
    os.close(fd)
    tmp_html = Path(html_name)
    tmp_html.write_text(html_text, encoding="utf-8")
    browser = find_browser()
    if not browser:
        safe_unlink(tmp_html)
        sys.exit("未找到可用的 Edge 或 Chrome，无法生成图文贴图")
    # Edge 在 Windows 上无法把截图直接写入含中文的绝对路径，先截到 ASCII 临时路径再移动
    fd, png_name = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    tmp_png = Path(png_name)
    safe_unlink(tmp_png)
    result = subprocess.run(
        [
            browser,
            "--headless",
            "--disable-gpu",
            "--screenshot=" + str(tmp_png),
            "--window-size=1080,1440",
            "--virtual-time-budget=5000",
            tmp_html.as_uri(),
        ],
        check=False,
        capture_output=True,
    )
    if result.returncode != 0 or not tmp_png.exists():
        sys.exit(f"渲染失败(returncode={result.returncode}, exists={tmp_png.exists()}): {result.stderr.decode(errors='ignore')[:300]}")
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(tmp_png, out)
    safe_unlink(tmp_html)
    print(f"generated: {out}")


def parse(md_path):
    text = Path(md_path).read_text(encoding="utf-8")
    topic = re.search(r"^# (.+)$", text, re.M).group(1).strip()

    # 开篇引言：标题与「## 一」之间的引言引用块，排除栏目标识行
    lead = ""
    for line in text.splitlines():
        if line.startswith("## "):
            break
        if line.startswith("> "):
            content = line[2:].strip()
            if content and not content.startswith("**他们怎么想"):
                lead += content

    people = []
    heads = list(re.finditer(r"^### (.+)$", text, re.M))
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        seg = text[m.start():end]
        if "## 二、我们做什么" in seg:
            seg = seg[:seg.index("## 二、我们做什么")]
        name = m.group(1).strip()
        if " / " in name:
            en, cn = name.split(" / ", 1)
        else:
            en, cn = name, ""
        # 身份：优先匹配「**身份**：」标签，回退到第一行非空裸文本
        rest = seg.split("\n", 1)[1] if "\n" in seg else ""
        m_id = re.search(r"\*\*身份\*\*：(.+)", seg)
        if m_id:
            title = m_id.group(1).strip()
        else:
            title = next((ln.strip() for ln in rest.splitlines() if ln.strip() and not ln.strip().startswith("**")), "")
        # 观点：核心观点中的颜色高亮词组转为卡片高亮，剥掉加粗标记
        q = re.search(r"\*\*核心观点\*\*：(.+)", seg)
        if q:
            quote = re.sub(r'<span style="color:#ffa900">(.*?)</span>', r'<span class="hl">\1</span>', q.group(1))
            quote = re.sub(r"\*\*", "", quote).strip()
        else:
            quote = ""
        people.append({"en": en, "cn": cn, "title": title, "quote": quote})

    actions = re.findall(r"^> \*\*(?!核心观点|展开解读)(.+?)\*\*：(.+)$", text, re.M)
    return topic, lead, people, actions


def read_guide(guide_path):
    """读取公众号发布指南：图片清单 + 公众号题目，返回 (hooks, gzh_title)。"""
    hooks = {}
    gzh_title = ""
    if not Path(guide_path).exists():
        return hooks, gzh_title
    for line in Path(guide_path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^- 金句｜(.+?)｜(.+)$", line.strip())
        if m:
            hooks[m.group(1).strip()] = m.group(2).strip()
            continue
        t = re.match(r"^\*\*公众号题目\*\*：(.+)$", line.strip())
        if t:
            gzh_title = t.group(1).strip()
    return hooks, gzh_title


def build_gzh_post(topic, title, lead, people, actions):
    t = title or topic
    lines = [t, ""]
    if lead:
        lines += [lead, ""]
    lines.append("他们怎么想：")
    for p in people:
        if not p["quote"]:
            continue
        core = re.sub(r"<[^>]+>", "", p["quote"]).strip()
        lines.append(f"· {p['cn'] or p['en']}：{core}")
    lines += ["", "我们做什么（本周可落地）："]
    for i, (act, desc) in enumerate(actions[:5], 1):
        lines.append(f"{i}. {act}：{desc}")
    lines += [
        "",
        "配图按文件名顺序插入：01 主题封面卡 → 各人物金句卡 → 行动卡。",
        f"发布时：标题填「{t}」，摘要取开篇引言，正文用文章全文，封面用第 1 张主题封面卡。",
    ]
    return "\n".join(lines)


def main():
    if len(sys.argv) != 2:
        sys.exit("用法: python xhs-gen.py <文档md路径>")
    md = Path(sys.argv[1])
    if not md.exists():
        sys.exit(f"文件不存在: {md}")

    topic, lead, people, actions = parse(md)
    base = Path(__file__).resolve().parent
    c_html = (base / "xhs-cover-template.html").read_text(encoding="utf-8")
    q_html = (base / "xhs-quote-template.html").read_text(encoding="utf-8")
    a_html = (base / "xhs-actions-template.html").read_text(encoding="utf-8")
    outdir = md.parent / "贴图"
    outdir.mkdir(parents=True, exist_ok=True)
    hooks, gzh_title = read_guide(outdir / "公众号发布指南.md")

    seq = 0
    made = 0

    # 01 主题封面卡：轮播第一张，主题 + 开篇引言 + 人数信息
    seq += 1
    h = (c_html
         .replace("{{TOPIC}}", html.escape(topic))
         .replace("{{LEAD}}", html.escape(lead))
         .replace("{{META}}", html.escape(f"{len(people)} 位思想者 × 5 条行动")))
    render(h, outdir / f"{seq:02d}-{topic}-封面.png")
    made += 1

    for p in people:
        if not p["quote"]:
            print(f"跳过 {p['en'] or p['cn']}: 未提取到核心观点")
            continue
        seq += 1
        hook_html = ""
        hook = hooks.get(p["en"], "")
        if hook:
            hook_html = ('<div class="hook-line"></div><div class="hook-title">'
                         + html.escape(hook) + '</div>')
        h = (q_html
             .replace("{{HOOK}}", hook_html)
             .replace("{{QUOTE}}", p["quote"])
             .replace("{{AUTHOR}}", html.escape(f"{p['en']} / {p['cn']}".strip(" /")))
             .replace("{{TITLE}}", html.escape(p["title"]))
             .replace("{{TOPIC}}", html.escape(topic)))
        fname = f"{seq:02d}-{topic}-{p['en'].replace(' ', '-')}-金句.png"
        render(h, outdir / fname)
        made += 1

    items = []
    for i, (act, desc) in enumerate(actions[:5], 1):
        items.append(
            f'<div class="item"><div class="num">{i:02d}</div>'
            f'<div class="text"><b>{html.escape(act)}</b>：{html.escape(desc)}</div></div>'
        )
    if items:
        seq += 1
        h = a_html.replace("{{ITEMS}}", "\n    ".join(items)).replace("{{TOPIC}}", html.escape(topic))
        render(h, outdir / f"{seq:02d}-{topic}-行动.png")
        made += 1

    post_path = outdir / f"{topic}-公众号发布文案.txt"
    post_path.write_text(build_gzh_post(topic, gzh_title, lead, people, actions), encoding="utf-8")
    print(f"generated: {post_path}")

    print(f"完成：{made} 张图（1 张封面 + {len(people)} 位人物金句卡 + 1 张行动卡）+ 1 份公众号发布文案，输出至 {outdir}")


if __name__ == "__main__":
    main()
