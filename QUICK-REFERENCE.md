# Thinkers50 Skill · 快速卡片（新手即用）

> 完整细节见 `docs/thinkers50-skill-handoff.md`。这里是执行时最常踩的命令与约定，贴这里速查。

## 三端流程
文章(6步) → 视频(手动) → 贴图(手动)。每步等用户确认；不编造观点/链接/时间；人物只许来自 `references/文章/knowledge-base.csv`。

## 关键命令（用 Python312，anaconda 没有 playwright）
```bash
cd references/视频
# 渲染 5 屏预览（选版本）
python 脚本/video-gen.py --screens --template-version V2 "规范/视频结构步骤3.js" <输出目录>
# 生成 -> 合成 视频
python 脚本/video-gen.py --voice-only --template-version V2 ".../{主题}.js" ".../{主题}.mp4"
python 脚本/video-gen.py --compose    --template-version V2 ".../{主题}.js" ".../{主题}.mp4"
# 不传 --template-version = 默认 V1
```
豆包 Key：环境变量 `DOUBAO_API_KEY` 或 `references/视频/DOUBAO_API_KEY.txt`（X-Api-Key，非 ARK）。

## 纪律（必须遵守）
- **调用任何语音（生成口播 / --compose 合成之前 / 重缀 TTS）都必须先询问用户，得到同意才执行**；不要默认跑 --voice-only / --compose / TTS。
- 只改部分屏文案时：用 `--only s1` 只重生成改动屏的语音，再 `--fit-time` 用已有音频重算时间轴；不要无谓全量重配所有屏。

## 改完代码务必
```bash
bash sync-skill.sh        # 主目录 skills/ → 部署副本 .claude/（不跑运行时不生效）
```

## 模板结构（已重构，勿回旧路径）
```
references/视频/模板/
├── p-anim.js            ← 公共动画库（留根）
├── publish-cover.html   ← 封面（不动）
├── 模板V1/ P1..P5 视频模板-V1.html   原版
└── 模板V2/ P1..P5 视频模板-V2.html   新增（快乐体+黄油体，动画排版不同）
```

## 模板双机制（两眼都看）
- `reset()` 用 **CSS 动画** → 供 `--screens` 预览截图
- `window.__setTime` 用 **JS `PA.*`** → 供 `--compose` 合成
- 两者动画参数必须一致。

## 模板内相对路径（在子目录，比原来深一层）
```
../../素材/...    ../../规范/视频结构步骤3.js    ../p-anim.js
```

## 已踩的坑（勿再犯）
- 椭圆描边 `dasharray` 必须 > 椭圆实际周长（P5 品牌句字号84 → 周长~2000，须用 2400；用 1200 会"加载露一段再重画"）
- P1 已定为**两节拍**（kicker 断言 + ask 反问，**无 bridge 思维云过渡**）——别再加回 bridge
- V2 只用快乐体(E001)+黄油体(E002)，不用龙藏/站酷小薇/志邙星/马善政

## 最近状态
- 提交 `88322ca`：新增 V2 模板 + 模板目录重构 + `--template-version` 参数
- V1 语义/外观不变，默认仍走 V1；`--template-version V2` 走新版
