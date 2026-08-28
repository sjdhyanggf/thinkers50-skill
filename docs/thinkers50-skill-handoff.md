# Thinkers50 Skill —— 项目说明与交接文档

> 用途：快速向（重新开始的）AI 会话交付上下文，读完即可恢复工作。
> 本文档不替代 skill 内部的 SKILL.md（那是执行规范），这里是「项目是怎么搭的、当前做到哪、下次从哪继续」。

---

## 1. 这是什么

一个 **Claude / pi coding-agent 的 skill**：围绕「Thinkers 50 思想者知识库」，按固定流水线产出内容，
覆盖 **三种输出**（同一主题三端复用）：

- **公众号文章**：话题 → 匹配人物 → 检索真实观点 → 5 条行动
- **短视频**：5 屏（s1 钩子 → s2/s3 人物 → s4 行动 → s5 收尾），豆包 TTS 口播 + P 系列 HTML 模板逐帧渲染 → MP4
- **公众号图文贴图**（两版）

**主目录**：`skills/thinkers50/`（源）
**部署副本**：`.claude/skills/thinkers50/`（运行时真正加载的，由 `sync-skill.sh` 从主目录全量同步；改完记得跑同步）

---

## 2. 目录结构速览（references/ 下）

- `文章/`：`knowledge-base.csv`（63 位思想者）、`output-template.md`（文章骨架）、`verification-rules.md`（来源验证红线）、`topic-list.md`（预置话题兜底）
- `视频/`：
  - `模板/` → **可分两套版本的 P 系列渲染模板**：
    - `模板V1/` P1…P5视频模板-V1.html（原版，仅动画+排版）
    - `模板V2/` P1…P5视频模板-V2.html（**本会话新增**，见 §4）
    - `p-anim.js`（**留在 模板/ 根，公共动画库，路径不动**）
    - `publish-cover.html`（封面独立模板，不动）
  - `规范/`：`视频结构.md`（5 屏时间轴）、`视频结构步骤1/2/3.js`（参考输出，步骤3 也是当期 copy 驱动的路由目标）、`屏类型配方.md`、`封面设计规范.md`、`视频元素库.md`
  - `素材/`：`fonts/`（快乐体/黄油体/站酷小薇等）、`avatars/`（人物专属头像 SVG）、`声音/`（参考音色、公共收尾 closing-voice.mp3、关键帧音效 mp3）
  - `脚本/`：`video-gen.py`（口播/时间轴/渲染/合成，核心）、`publish-gen.py`（四画幅封面+三平台文案）
- `贴图/`：第一版 `xhs-gen.py`（公众号图文）、第二版 `tietu-gen.py`（视频 P 屏轻量图）

---

## 3. 运行流程（严格 6+2 步）

1. **搜热点选题** → 3-5 方向（须能匹配 3-4 人）→ 用户选
2. **匹配人物** → 读 CSV 匹配 3-5 人（只许库内人物）
3. **检索观点** → WebSearch 内容级验证，每人 核心观点(60-90字)+展开(120-150字)+【原文出处】，发布时间须 2025 起真实可查，验证不过就换源/放弃
4. **行动清单** → 固定 5 条可勾检行动
5. **组装写文件** → `output/{日期}-{主题}/`，含封面图
6. **告知结果**
7. **生成视频**（手动）：js 文案 → 豆包语音试听 → 时间轴回写 → P 模板截图确认 → 合成 MP4 → 四画幅封面 → 三平台文案
8. **生成贴图**（手动）：两版

**铁纪律**：不编造观点/链接/时间；人物必须出自 CSV；每步等用户确认。

---

## 4. 本会话做了什么（最近提交 88322ca）

**新增 V2 视频模板 + 模板目录重构**：

```text
references/视频/模板/
├── p-anim.js                    ← 公共动画库（留在根）
├── publish-cover.html           ← 封面模板（不动）
├── 模板V1/  P1…P5视频模板-V1.html  ← 原 V1 原样移入（内容未改，仅修相对路径）
└── 模板V2/  P1…P5视频模板-V2.html  ← 新建
```

- **V2 设计原则**：基础手绘风（配色/顶栏/手绘质感）与 V1 一致，**只变动画+排版**，**只用快乐体(E001)+黄油体(E002)** 两种字体（其余龙藏/站酷小薇/志邙星/马善政一概不用）。
- **每屏变化**：
  - **P1**：断言=放大进入(E207)+手绘下划线描边(E203)；反问=逐词蹦出(E204)+双下划线(E106)；过渡思维云**居中**（与 V1 一致，别放到底部）
  - **P2/P3**：人物屏**镜像**（头像在右、气泡尾朝右上 E305）；整体**右滑入**；exp=**便签纸**(E306)旋转落下；quote 弹跳落地+核心词椭圆描边
  - **P4**：行动卡**便签居中堆叠+左右交错旋转**；依次弹跳落地；核心词**放大**(E109)；foot 印章
  - **P5**：品牌句放大进入 + **动态椭圆线**（椭圆遮罩 dasharray 用 **2400**，因字号 84 使椭圆周长 ~2000，沿用 V1 的 1200 会导致"加载露一段再重画"的 bug）
- **代码改动**：
  - `video-gen.py`：新增 **`--template-version V1|V2`**（默认 V1），模板目录按版本选 `模板/模板V1` 或 `模板/模板V2`；`render_frames` / `render_screens` 文件名随版本；`--template` 仍可整目录覆盖
  - `p-anim.js`：新增 **`PA.zoom`**(E207 放大进入) / **`PA.slide`**(E208 滑入)
  - `SKILL.md`：第 7 步补充两套模板说明
- **附带入库**（非本会话改动、属 skill 已有演进）：`publish-gen.py` 封面标题剥除 `*` 高亮；新增 kevin-kelly.svg、naval-ravikant.svg 头像

---

## 5. 关键约定 / 坑位（改模板必读）

1. **模板双机制**：每个 P 模板内 `reset()` 用 **CSS 动画**（`--screens` 预览截图只走 CSS），`window.__setTime(rt)` 用 **JS（PA.*）逐帧复刻**（`--compose` 合成走 JS）。两者动画参数必须一致。
2. **相对路径**：模板在 `模板V1/` `模板V2/` 子目录，故引用为 `../../素材/...`、`../../规范/视频结构步骤3.js`、`../p-anim.js`（比原 `模板/` 根深一层）。
3. `video-gen.py` 运行时 `route` 会把模板内引用的 `视频结构步骤3.js` 替换为当期 `{主题}.js` 内容。
4. **渲染需用对的 python**：`C:/Program Files/Python312/python.exe`（装了 playwright+imageio_ffmpeg）；anaconda 的 python 没有这些依赖。冒烟验证命令：
   `python 脚本/video-gen.py --screens --template-version V2 "规范/视频结构步骤3.js" <输出目录>`
   应 5 屏各 1080×1920 渲染、无 pageerror。
5. **椭圆描边 dasharray 必须大于实际椭圆周长**，否则静止态遮不住、露弧/重画。
6. 改完 `skills/thinkers50/` 记得 **`bash sync-skill.sh`** 同步部署副本 `.claude/`，否则运行时不会生效。

---

## 6. 使用方式

```bash
# V2 预览 5 屏
python 脚本/video-gen.py --screens --template-version V2 ".../视频/{主题}.js" ".../视频"
# V2 合成（与 --voice-only / --compose 同一版本参数）
python 脚本/video-gen.py --template-version V2 --compose ".../{主题}.js" ".../{主题}.mp4"
```
不传 `--template-version` → 默认 V1，行为与改前一致。

---

## 7. 下次可继续的方向（未做）

- V3+ 模板：照 `模板V2/` 再开 `模板V3/`，脚本无需再改（已做成目录驱动）
- V2 若要做更多动画变体：在 `p-anim.js` 补新 `PA.*` 函数 + 对应 CSS keyframe
- 考虑把 `--template-version` 写入 `{主题}.js` 的 cover/字段，实现按期/按主题自动选模板（当前是命令行手动指定）

---

## 运行环境备注

- 项目根：`D:/Workspace/claude/get-agent`
- 渲染/合成依赖 Python312 + playwright + imageio-ffmpeg；豆包 TTS 需 `X-Api-Key`（`DOUBAO_API_KEY` 环境变量 / `--ark-key` / `references/视频/DOUBAO_API_KEY.txt`）
- git 仓库：改完 skill 提交，`.claude` 副本由 sync 保证一致后一并提交
