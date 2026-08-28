#!/usr/bin/env python3
"""生成视频发布包：四画幅封面（9:16/3:4/16:9/1:1）+ 三份发布文案。

用法：python publish-gen.py <copy.js> <视频文件夹>
产出到 <视频文件夹>/发布/：
  封面-9-16.png   封面-3-4.png   封面-16-9.png   封面-1-1.png
  文案-抖音.txt   文案-小红书.txt   文案-视频号.txt

封面为独立海报（非视频截屏）：顶栏品牌 + 问题区(kicker/ask) + 人物区(头像/名字/金句)。
四画幅同一模板 publish-cover.html，按 data-format 切换布局；5 维变体（容器/版式/强调色/
装饰/标题字体）由主题哈希选择，见 规范/封面设计规范.md；{主题}.js 的 cover 字段可覆盖。

依赖：Edge/Chrome（headless 渲染封面）。
"""
import argparse
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def load_vg(here):
    """加载 脚本/ 目录的 video-gen.py（文件名带连字符无法直接 import），复用 parse_copy。"""
    spec = importlib.util.spec_from_file_location('vg', here / "脚本" / 'video-gen.py')
    vg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(vg)
    return vg


def _avatar_svg(sc, avatars_dir):
    """人物屏 avatar 字段 → 内联 SVG 内容；缺专属头像直接报错（SKILL：不得用 default.svg 兜底）。"""
    fname = sc.get('avatar')
    if not fname:
        sys.exit(f"人物 {sc.get('name', {}).get('text', '?')} 缺 avatar 字段：请按形象设计专属头像 SVG 后重跑")
    p = avatars_dir / fname
    if not p.exists():
        sys.exit(f"专属头像缺失: {p}（SKILL：不得用 default.svg 兜底，请先补齐该人物头像再生成）")
    return p.read_text(encoding="utf-8")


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


# ---------- 封面变体（位置固定 + 元素替换，见 规范/封面设计规范.md） ----------

BUBBLES = ['E301', 'E305']  # A 位气泡族：E301 气泡 / E305 气泡变体（按哈希换）
CLOUD = 'E304'             # B 位思维云：固定
DECO_POOL = ['star']  # 装饰只保留问题区左侧五角星（强调色固定黄，封面不用蓝/红/绿换色）
FONTS = ['kuaile', 'longcang']


def pick_variant(topic, cover=None):
    """按主题哈希选变体（A 位气泡选型/左右互换）；cover 可整体(variant)或分维度(font/deco/swap/el)覆盖。

    位置骨架固定：竖排画幅上标题下人物、人物区上下两卡；16-9 问题区在左、人物区纵排在右；
    见 publish-cover.html；swap 只交换两格的人物与容器（内容分配层），CSS 骨架不变。
    """
    cover = cover or {}
    h = cover.get('variant')
    if h is None:
        h = int(hashlib.md5((topic or '').encode('utf-8')).hexdigest(), 16)
    el = {'a': BUBBLES[h % 2], 'b': CLOUD}  # a=人物①(s2) A 位气泡族 / b=人物②(s3) B 位思维云
    if isinstance(cover.get('el'), dict):
        el.update(cover['el'])
    return {
        'el': el,
        'swap': cover.get('swap', (h // 2) % 2),
        'font': cover.get('font', 'kuaile'),  # 标题固定黄油体（去掉龙藏/快乐体轮换）
        'deco': cover.get('deco', []),  # 默认无装饰（问题区五角星已按要求去掉）
    }


def star_svg():
    """五角星装饰：置于问题区大标题左侧（模板 .p-star），不挡 logo。"""
    return ('<svg viewBox="0 0 120 120">'
            '<path d="M60 6 L74 46 L114 60 L74 74 L60 114 L46 74 L6 60 L46 46 Z" fill="#FDBA3E" '
            'stroke="#2b2b2b" stroke-width="5"/><circle cx="60" cy="60" r="12" fill="#B87214"/></svg>')


def deco_html(names):
    """按装饰名生成注入模板的 SVG 片段（定位 class 见模板 .deco）。"""
    svg = {
        'question': ('<svg class="d-question" viewBox="0 0 150 150">'
                     '<path d="M75 22 Q 120 22 120 64 Q 120 92 92 100 L92 118" fill="none" '
                     'stroke="#B87214" stroke-width="11" stroke-linecap="round"/>'
                     '<circle cx="92" cy="134" r="9" fill="#B87214"/></svg>'),
        'arrow': ('<svg class="d-arrow" viewBox="0 0 150 120">'
                  '<path d="M12 96 Q 66 96 116 40" fill="none" stroke="#2b2b2b" stroke-width="10" '
                  'stroke-linecap="round"/><path d="M116 40 l-4 30 M116 40 l-30 -4" stroke="#2b2b2b" '
                  'stroke-width="10" stroke-linecap="round" fill="none"/></svg>'),
        'wave': ('<svg class="d-wave" viewBox="0 0 600 26" preserveAspectRatio="none">'
                 '<path d="M0 14 Q 75 2 150 13 T 300 13 T 450 13 T 600 13" fill="none" '
                 'stroke="#FDBA3E" stroke-width="6" stroke-linecap="round"/></svg>'),
    }
    return ''.join(svg[n] for n in names if n in svg)


FORMATS = {
    '9-16': (1080, 1920),
    '3-4': (1080, 1440),
    '16-9': (1920, 1080),
    '4-3': (1440, 1080),
    '1-1': (1080, 1080),
}


def render_cover(here, template, data, size, out_png):
    """填占位符 → 临时 HTML（模板目录旁保证字体相对路径）→ 无头浏览器截图。"""
    html = Path(template).read_text(encoding="utf-8")
    for k, v in data.items():
        html = html.replace("{{" + k + "}}", str(v))
    tmp_html = here / "模板" / ".publish_tmp_cover.html"
    tmp_html.write_text(html, encoding="utf-8")
    browser = find_browser()
    if not browser:
        safe_unlink(tmp_html)
        sys.exit("未找到可用的 Edge 或 Chrome，无法生成封面")
    fd, png_name = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    tmp_png = Path(png_name)
    safe_unlink(tmp_png)
    try:
        result = subprocess.run(
            [browser, "--headless", "--disable-gpu", "--screenshot=" + str(tmp_png),
             "--window-size={},{}".format(size[0], size[1]), "--virtual-time-budget=6000",
             tmp_html.as_uri()],
            check=False, capture_output=True,
        )
    finally:
        safe_unlink(tmp_html)
    if result.returncode != 0 or not tmp_png.exists():
        sys.exit(f"封面渲染失败(returncode={result.returncode}, exists={tmp_png.exists()}): "
                 f"{result.stderr.decode(errors='ignore')[:300]}")
    out = Path(out_png)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(tmp_png, out)
    print(f"generated: {out}")


# ---------- 发布文案 ----------

def _cn(name):
    """'李开复 Kai-Fu Lee' -> '李开复'；无空格则原样。"""
    return name.split(' ')[0] if name else name


def _plain(text):
    t = re.sub(r'\*', '', text or '')
    t = re.sub(r'\s*·\s*', '，', t)          # 「· 适应变化 ·」→「，适应变化，」
    return re.sub(r'([，。])\s+', r'\1', t)  # 逗号/句号后多余空格规整


def _title(head, tail, limit=20):
    """封面主标题（head 完整优先）：head 剥除 * 高亮后按纯文本计长，limit 字内原样返回，超出才截断补省略号。
    head+tail 拼接会无分隔粘连并硬截断在词中间，故不拼 tail；反问由评论区讨论句承载。"""
    p = _plain(head)
    return p if len(p) <= limit else p[:limit - 1] + "…"


def _discuss(tail):
    """从副标题问句派生评论区讨论句：'靠什么决策？' -> '你靠什么决策？评论区聊聊。'
    ask 反问句本身以「你」开头时不重复前缀：'你还在这么用？' -> '你还在这么用？评论区聊聊。'"""
    q = re.sub(r'[。！\s]', '', tail or '')
    if q and '？' in q:
        stem = q.replace('？', '')
        return f"{'' if stem.startswith('你') else '你'}{stem}？评论区聊聊。"
    return "你怎么看？评论区聊聊。"


def build_douyin(topic, head, tail, people, items):
    lines = [_title(head, tail), ""]
    for cn, quote, _exp in people:
        lines.append(f"{cn}：{quote}")
    if items:
        lines.append("")
        lines.append(f"视频末尾有 {len(items)} 条行动，可截图照着做。")
    lines.append(_discuss(tail))
    lines += ["", "#AI #知识分享 #职场", "", "封面选图：抖音 9:16"]
    return "\n".join(lines)


def build_xhs(topic, head, tail, people, items):
    lines = [f"【{_title(head, tail)}】", ""]
    for cn, quote, _exp in people:
        lines.append(f"{cn}：{quote}")
    if items:
        lines.append("")
        lines.append(f"视频末尾有 {len(items)} 条行动，可截图照着做。")
    lines.append(_discuss(tail))
    lines += ["", "#AI #知识分享 #职场", "", "封面选图：小红书 3:4"]
    return "\n".join(lines)


def build_shipinhao(topic, head, tail, people, items):
    lines = [_title(head, tail), ""]
    for cn, quote, _exp in people:
        lines.append(f"{cn}说：{quote}")
    if items:
        lines.append("")
        lines.append(f"视频末尾有 {len(items)} 条行动，可截图照着做。")
    lines.append(_discuss(tail))
    lines += ["", "关注「他们怎么想，我们做什么」，每周把顶尖思想者的话，变成你的行动清单。",
              "", "封面选图：视频号 9:16 或 1:1"]
    return "\n".join(lines)


def build_posts(copy):
    s1 = copy['screens'][0]
    p1, p2 = copy['screens'][1], copy['screens'][2]   # 人物①=s2，人物②=s3
    s4 = copy['screens'][3]                            # 行动屏
    topic = copy['brandSub']
    head, tail = s1['kicker']['text'], s1['ask']['text']
    people = []
    for sc in (p1, p2):
        cn = _cn(sc['name']['text'])
        people.append((cn, _plain(sc['quote']['text']), _plain(sc['exp']['text'])))
    items = [_plain(it['text']) for it in s4['items']]
    return topic, head, tail, people, items


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("copy_js", help="copy.js 路径（内容源）")
    ap.add_argument("outdir", help="视频文件夹（发布/ 在其下）")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent.parent  # references/视频 根
    vg = load_vg(here)
    copy = vg.parse_copy(args.copy_js)
    outdir = Path(args.outdir) / "发布"
    outdir.mkdir(parents=True, exist_ok=True)

    template = here / "模板" / "publish-cover.html"
    avatars = here / "素材" / "avatars"

    # 第 6 步 · 四画幅封面（主题哈希选变体：A 位气泡选型/左右互换/装饰/字体）
    s1 = copy['screens'][0]
    p1, p2 = copy['screens'][1], copy['screens'][2]   # 人物①=s2，人物②=s3
    topic = copy['brandSub']
    variant = pick_variant(topic, copy.get('cover'))
    print("渲染封面 · 变体：A 气泡 {}/B 思维云 · 左右{} · 装饰 {} · 字体 {}".format(
        variant['el']['a'], '互换' if variant['swap'] else '原位',
        "/".join(variant['deco']), variant['font']), flush=True)

    base = {
        'BRAND_NAME': copy['brandName'],
        'BRAND_SUB': topic,
        'HEAD': s1['kicker']['text'],   # 大标题 head 墨色
        'TAIL': s1['ask']['text'],      # 大标题 tail 橙色（反问）
        'STAR': star_svg() if 'star' in variant['deco'] else '',
        'DECO': deco_html([d for d in variant['deco'] if d != 'star']),
        'FONT': variant['font'],
        'SWAP': '1' if variant['swap'] else '0',
    }
    people = [
        {
            'avatar': _avatar_svg(p1, avatars),
            'name': _cn(p1['name']['text']),
            'title': p1['title']['text'],
            'quote': p1['quote']['text'],
            'el': variant['el']['a'],
        },
        {
            'avatar': _avatar_svg(p2, avatars),
            'name': _cn(p2['name']['text']),
            'title': p2['title']['text'],
            'quote': p2['quote']['text'],
            'el': variant['el']['b'],
        },
    ]
    if variant['swap']:  # 左右互换：交换两格的人物与容器（内容分配层，CSS 骨架不变）
        people = people[::-1]
    for i, (fmt, size) in enumerate(FORMATS.items()):
        data = dict(base)
        data['FORMAT'] = fmt
        for n, p in (('P1', people[0]), ('P2', people[1])):
            data[n + '_AVATAR'] = p['avatar']
            data[n + '_NAME'] = p['name']
            data[n + '_TITLE'] = p['title']
            data[n + '_QUOTE'] = p['quote']
            data[n + '_EL'] = p['el']
        print(f"渲染 {fmt} 封面...", flush=True)
        render_cover(here, template, data, size, outdir / f"封面-{fmt}.png")

    # 第 7 步 · 三平台发布文案
    topic, head, tail, people, items = build_posts(copy)
    posts = {
        "文案-抖音.txt": build_douyin(topic, head, tail, people, items),
        "文案-小红书.txt": build_xhs(topic, head, tail, people, items),
        "文案-视频号.txt": build_shipinhao(topic, head, tail, people, items),
    }
    for name, text in posts.items():
        p = outdir / name
        p.write_text(text, encoding="utf-8")
        print(f"generated: {p}")

    print(f"DONE: 发布包已生成到 {outdir}（{len(FORMATS)} 封面 + 3 文案）", flush=True)


if __name__ == "__main__":
    main()
