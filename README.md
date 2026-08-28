# Thinkers 50 Skill

**一句话内容生产引擎**：给一个话题 → AI 从 63 位顶尖思想者（Thinkers 50 人物库）检索**真实观点**（联网内容级验证 + 原文出处），产出**公众号文章、竖屏短视频、小红书图文贴图**三端成品。

核心理念：**他们怎么想，我们做什么** —— 名人真实观点 + 5 条可勾检的行动清单。

---

## ✨ 效果展示

一键产出三端内容（示例｜完整样例见 `assets/example/`）：

| 公众号文章封面 | 视频 5 屏成片 | 小红书图文贴图 |
|---|---|---|
| ![文章封面](assets/example/cover.png) | ![视频预览1](assets/example/预览-P1.png) | ![贴图封面](assets/example/01-每天进步1%，一年后是37倍-封面.png) |

- **成片视频**（1080×1920，约 40s，参考音色复刻口播）：[example.mp4](assets/example/example.mp4)
- **完整文章**：[2026-08-25 文章全文](assets/example/2026-08-25-每天进步百分之1，一年后是37倍.md)
- **贴图六件套**：封面 + 3 张人物金句卡 + 行动卡（`assets/example/0*.png`）
- **三平台发布文案**：抖音 / 小红书 / 视频号（`assets/example/文案-*.txt`）

> 示例为真实一期成品：主题《每天进步 1%，一年后是 37 倍》，人物 Angela Duckworth / Naval Ravikant / Jeff Bezos / Satya Nadella。

## 🚀 快速开始（3 步）

```bash
# 1. 获取
git clone https://github.com/sjdhyanggf/thinkers50-skill.git
cd thinkers50-skill

# 2. 安装为 skill（Claude Code / 通用 agents 运行时二选一）
cp -r thinkers50-skill ~/.claude/skills/thinkers50        # Claude Code
# cp -r thinkers50-skill ~/.agents/skills/thinkers50      # 通用 agents 运行时

# 3. 配好依赖后大功告成
#    Python 3.12 + playwright / 豆包 TTS Key / 自备参考音色
```

然后对助手说：`/thinkers50 话题：{你的话题}`。

详细安装、用法、依赖见：

- 📦 [安装指南](docs/INSTALL.md)
- 🎬 [使用指南（三端流程）](docs/USAGE.md)
- 🔧 [前置依赖（Python / 豆包 Key / 参考音色）](docs/PREREQUISITES.md)

## 🧩 能产出什么

| 端 | 产物 | 规格 |
|---|---|---|
| 公众号文章 | `{日期}-{主题}.md` + 封面 png | 3-5 位人物观点（橙色高亮 + 原文出处斜体下划线）+ 5 条行动 |
| 短视频 | 1080×1920 MP4（约 40s） | 5 屏结构，参考音色复刻口播，含关键帧音效 |
| 图文贴图 | 1080×1440 竖图组 | 封面 + 人物金句卡 + 行动卡 + 公众号发布文案 |

所有观点**不编造**：人物限定知识库 63 人，来源经 WebSearch 内容级验证且浏览器可访问，发布时间真实可查。

## 📁 仓库结构

```
thinkers50-skill/
├── SKILL.md              # 技能定义（frontmatter + 6 步流程 + 纪律 + 已踩坑）
├── QUICK-REFERENCE.md    # 速查卡
├── references/
│   ├── 文章/             # knowledge-base.csv(63人) · 输出模板 · 验证规则 · 选题库
│   ├── 视频/             # 模板 V1/V2 · p-anim 动画引擎 · video-gen/publish-gen 脚本 · 素材(头像/字体/音效)
│   └── 贴图/             # xhs-gen · tietu-gen · cover-gen
├── assets/example/       # 一期真实成品样例（效果展示）
└── docs/                 # 安装 / 使用 / 前置依赖
```

## 📄 License

MIT License — 可自由使用、修改、商用，保留版权声明即可。详见 [LICENSE](LICENSE)。