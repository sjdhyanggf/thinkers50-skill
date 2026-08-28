# P 模板动效升级方案 V1

> 范围：`references/视频/模板/P1视频模板-V1.html` ~ `P5视频模板-V1.html` + 公共动画库 `p-anim.js`
> 目标：从「一次性入场动画」升级为「声音驱动 + 节奏分层 + 微动效持续」的动效体系
> 边界：不动字体分工（E0 总则）、顶栏固定层、米色背景、文案结构、时间轴由语音驱动规则

---

## 一、现状速览

### 动效基础设施

`p-anim.js` 提供 4 个动效函数：

| 函数 | 用途 | 时长 | 触发逻辑 |
|---|---|---|---|
| `pop` | 上移淡入弹出 | 450ms（P5 用 500ms） | delay = 元素 `at` |
| `drop` | 弹跳落地（带回弹） | 600ms | delay = 元素 `at` |
| `draw` | SVG 椭圆描边 | 900ms（P5 用 1000ms） | delay = 元素 `at` + 900 |
| `stamp` | 印章啪一下盖下 | 400ms | delay = 元素 `at` |

### 5 个模板的动效组合

| 屏 | 模板现有动效 |
|---|---|
| P1 钩子 | kicker `pop` / ask 逐字打字 / bridge `drop` |
| P2 人物① | avatar/name/title/bubble/quote/exp `pop` + quote 椭圆 `draw` |
| P3 人物② | 同 P2（代码与 P2 几乎完全一致） |
| P4 行动 | title/r0/r1/r2 `pop` + foot `stamp` |
| P5 收尾 | quote `pop` + 椭圆 `draw` + sig `pop` |

---

## 二、当前动效体系的 5 个主要短板

### 1. 静态一次性，入场后死画面
所有动效都是元素入场时播放一次，整屏进入静止状态。9 秒的人物屏里，除入场 0.6s 外有 8+ 秒完全静止，视觉无生气。

### 2. 未利用口播节奏（最大遗漏）
所有动效 delay 锚定 `at`（文案块开始时刻），但 `{主题}.js` 已记录 `voiceAt`（口播真实开始时刻）——**核心词描边应在口播念到该词的瞬间才画**，现在是文案块一开始就画完，与口播脱节。

### 3. 屏间硬切，无过渡
上一屏结束 → 下一屏 `pop` 入场，无淡出、无位移延续，节奏感弱，5 个屏像 5 张幻灯片。

### 4. 缺焦点引导
所有元素同时静止呈现，观众视线无引导，缺少「现在看这里」的视觉指挥。

### 5. 配方表设计的元素大量未落地
`屏类型配方.md` 设计了完整 E 编号体系，但模板只实现了一小部分：

| 配方元素 | 状态 | 说明 |
|---|---|---|
| E109 放大强调 | 未实现 | 行动核心词应放大 |
| E106 双下划线 | 未实现 | 钩子断言核心词 |
| E204 逐词弹出 | 未实现 | 行动条按节拍弹入 |
| E205 弹跳落地 | 仅 P1 bridge 用 | 应推广到 quote |
| E207 放大进入 | 未实现 | 反问/收尾品牌句应用 |
| E406 大问号 | 未实现 | 反问衬底 |
| E407 对勾 | 未实现 | foot 落勾 |
| E411 四角星 | 未实现 | 氛围装饰 |

---

## 三、设计原则

1. **声音驱动优先**：核心词描边/放大对齐 `voiceAt`（口播念到的瞬间），不是 `at`
2. **节奏分层**：主元素先动、次元素 50-100ms 跟进，整屏有呼吸
3. **微动效持续**：avatar 轻微浮动、印章定格后微震、品牌句描边后微亮
4. **屏间过渡**：上一屏元素淡出/位移 + 下一屏元素接力入场
5. **不破坏现有约束**：voice 单条整句、语速 1.2x、文案与口播逐字一致、预览模式与视频模式视觉等效

---

## 四、动效升级清单（按屏）

### 通用层（跨屏共用）

| 编号 | 动效 | 实现 | 依赖 |
|---|---|---|---|
| T1 | 声音驱动描边 | `draw` 的 delay 用 `voiceAt + 词内偏移` 而非 `at + 900` | `voiceAt` 已回写 |
| T2 | 焦点高亮 | 核心词在口播念到时才加粗变色，念过 200ms 后恢复 | `voiceAt` + 词在 voice 中的字符偏移 |
| T3 | 屏间过渡 | 屏末 300ms 内当前屏元素整体下移 20px + 透明度衰减至 0.6 | 屏结束时刻已知 |
| T4 | 微动效库 | `PA` 新增 `pulse`（呼吸）/ `wobble`（摇摆）/ `glow`（描边微亮）三个函数 | 无 |

### P1 钩子屏

| 元素 | 现状 | 升级 |
|---|---|---|
| kicker 断言 | `pop` 450ms | 改 `drop`（E205 弹跳落地），更有"砸下断言"的气场 |
| ask 反问 | 逐字打字 110ms/字 | 改为整体出现 + 核心词在口播念到时 `glow` 一次（声音驱动） |
| 大问号 E406 | 无 | 反问句右上角加大问号 SVG，从顶部 60px 处 `drop` 落下 |
| 四角星 E411 | 无 | 屏四角加四角星 SVG，背景慢闪（2s 周期 opacity 0.3→0.6） |
| bridge 思维云 | `drop` 600ms | 念到时尾巴微弹一次（`wobble` 300ms） |

### P2 / P3 人物屏

| 元素 | 现状 | 升级 |
|---|---|---|
| avatar | `pop` 一次 | 入场 `pop` 后转入 `pulse`（4s 周期，±2px 浮动 + scale 1→1.02） |
| name/title/say | 错峰 `pop` 0/180/360 | 间距改 120ms（更紧凑） |
| quote 椭圆描边 | `draw` delay = `at + 900` | 改 `draw` delay = `voiceAt + 词内偏移`（声音驱动） |
| quote 气泡 | `pop` 一次 | 描边完成的瞬间气泡整体 `wobble` 200ms（视觉反馈） |
| exp 关键词 | 直接加粗橙 | 在口播念到该词时才加粗变色（`T2` 焦点高亮），念过 300ms 后保持 |
| 修复 bug | — | 修 `qEllipse` id 冲突（一句话多个 `*词*` 时只有首个动） |

### P4 行动屏

| 元素 | 现状 | 升级 |
|---|---|---|
| title | `pop` | 改 `drop`（更压场） |
| 行动条 r0/r1/r2 | 各自 `pop`，delay 取 `items[i].at` | 改 `stepIn`（逐词弹出 E204），每条内部按字逐个 50ms 弹入；条间间隔 250ms |
| 编号贴纸 | 静态 | 出现前 100ms 预备抖动（`wobble` 100ms）再 `pop` |
| 行动核心词 | 直接高亮 | 口播念到时才高亮（`T2`） |
| foot 印章 | `stamp` 400ms | 盖下后加 200ms 抖动 + 冲击波环（外圈 SVG circle 从 scale 1→1.5 透明度衰减） |
| 对勾 E407 | 无 | foot 盖完瞬间旁边落一个对勾 SVG（`drop` 200ms） |

### P5 收尾屏

| 元素 | 现状 | 升级 |
|---|---|---|
| 品牌句椭圆描边 | `draw` 1000ms delay=700 | 改 `draw` delay=`voiceAt + 词内偏移`，与口播同步画完 |
| 品牌句字体 | 快乐体（`script`） | 配方表说应用龙藏 E006，需对齐 |
| SVG 描边粗细 | 百分比 viewBox + `preserveAspectRatio="none"`，描边在长句上下方向被压扁变形 | 改固定 viewBox + 重算 rx/ry，与 P2/P3 视觉一致 |
| 下期见 sig | `pop` 500ms | 入场后转入 `wobble`（6s 周期，±1.5deg 摇摆） |
| 四角星 E411 | 无 | 屏四角加四角星，2s 周期慢闪 |

---

## 五、`p-anim.js` 函数库扩展

新增 3 个函数（与现有 4 个等效：预览 CSS 模式 + 视频 JS 模式各一份）：

```js
/* T4-pulse 呼吸：持续浮动 + 微缩放，循环 */
function pulse(el, dt, delay, opt) {
  opt = opt || {};
  var period = opt.period || 4000;     // 周期 ms
  var ampY = opt.ampY || 2;             // 浮动幅度 px
  var ampS = opt.ampS || 0.02;         // 缩放幅度
  var t = (dt - delay) % period / period;  // 0→1 循环
  var phase = Math.sin(t * Math.PI * 2);
  el.style.transform = 'translateY(' + (ampY * phase).toFixed(2) + 'px) scale(' + (1 + ampS * phase).toFixed(3) + ')';
}

/* T4-wobble 摇摆：单次或循环，rotate */
function wobble(el, dt, delay, dur, opt) {
  opt = opt || {};
  var amp = opt.amp || 1.5;             // 摇摆幅度 deg
  var loop = opt.loop || false;
  var p = (dt - delay) / dur;
  if (!loop) p = PA.clamp(p, 0, 1);
  else p = (dt - delay) % dur / dur;
  var phase = Math.sin(p * Math.PI * 2);
  el.style.transform = 'rotate(' + (amp * phase).toFixed(2) + 'deg)';
}

/* T4-glow 描边微亮：stroke 颜色循环过渡 */
function glow(el, dt, delay, opt) {
  opt = opt || {};
  var period = opt.period || 2000;
  var colors = opt.colors || ['#FDBA3E', '#FFC768', '#FDBA3E'];
  var t = (dt - delay) % period / period;
  var idx = Math.floor(t * (colors.length - 1));
  // 简化：直接切色，不做插值（避免引入颜色库）
  el.style.stroke = colors[idx];
}
```

> 注：`pulse` / `wobble` 是 transform 类动效，与 `pop` 的 transform 会冲突，需要 `pop` 完成后再切换到 `pulse`/`wobble`（用 `dt > delay + popDur` 判断）。

---

## 六、实施分阶段

| 阶段 | 内容 | 改动文件 | 风险 | 价值 |
|---|---|---|---|---|
| 一 | 声音驱动描边（T1）+ 焦点高亮（T2） | `p-anim.js` + 5 个模板 | 低（依赖 voiceAt 已回写） | 高（最大提升项） |
| 二 | 微动效库（T4）+ avatar 呼吸 + 印章抖动 + sig 摇摆 | `p-anim.js` + P2/P3/P4/P5 | 中（影响整屏观感，需调参） | 高 |
| 三 | 屏间过渡（T3） | `p-anim.js` + 5 个模板 | 中（时间轴需预留 300ms 余量） | 中 |
| 四 | 补齐 E 元素（E109/E204/E406/E407/E411/E205 推广） | 5 个模板 | 低（视觉装饰） | 中 |
| 五 | bug 修复：P5 SVG 描边粗细 + P2/P3 qhl id 冲突 + P5 字体对齐配方 | P5 + P2/P3 | 低 | 中 |

每阶段独立可回归，互不阻塞。

---

## 七、不动的边界

- **字体分工（E0 总则）**：快乐体主力、龙藏收尾品牌句、站酷小薇正文、黄油体标签、志邙星手写——角色分工不动
- **顶栏固定层**：`brandName` + 每屏 `subs` 副题——不动
- **米色背景 + 网格底**：不动
- **文案结构**：kick/ask/bridge/avatar/name/title/say/quote/exp/title/items/foot/quote/sig 字段不动
- **时间轴由语音驱动**：`at`/`voiceAt`/`dur` 由 `video-gen.py --voice-only` 自动回写，模板只读不算
- **voice 单条整句、语速 1.2x**：不动
- **预览模式（CSS animation）与视频模式（PA 函数）视觉等效**：每个动效两份实现必须等价

---

## 八、需要先对齐的命名问题（前置）

升级前必须先解决：

1. **屏序命名不一致**
   - `屏类型配方.md`：P1 钩子 / P2 人物 / P3 行动 / P4 收尾（4 屏）
   - `SKILL.md` 与 `视频结构.md`：s1 钩子 / s2 s3 人物 / s4 行动 / s5 收尾（5 屏）
   - 模板文件：P1-P5（5 屏，与 SKILL 一致）
   - **建议**：统一为 SKILL 的 s1-s5（5 屏），修订配方 P3 行动→s4、P4 收尾→s5

2. **P5 字体与配方不一致**
   - 配方 P4（实际 P5）说「品牌句用龙藏 E006 大字」
   - P5 模板实际用 `script` 类（ZCOOL KuaiLe 快乐体）
   - **建议**：要么改模板字体为龙藏，要么修配方表，二选一

3. **P5 SVG 描边粗细问题**（已列第五阶段）

---

## 九、回归验证

- 已生成的视频集任选 1 期，用升级后模板重渲，对比新旧 `预览-P*.png` 与最终 MP4
- 检查预览模式（浏览器开 HTML）与视频模式（`--screens` 渲染）视觉一致
- 检查 `publish-gen.py` 生成的发布封面视觉无回归（封面是独立海报，但复用了 P2/P3 头像与品牌句结构）
- 检查 `tietu-gen.py` 第二版贴图复用的 P2/P3/P4 模板渲染无回归

---

## 十、待你拍板的关键决策点

1. **阶段一先行 vs 全阶段并行**：阶段一低风险高收益，建议先做阶段一再看；其他阶段可并行
2. **微动效幅度**：`pulse` 浮动 2px / `wobble` 摆 1.5deg / `glow` 颜色循环——幅度需实测调，方案值是起点
3. **屏间过渡时长 300ms**：会占用屏末 300ms，需确认时间轴余量够（语速固定 1.2x，每屏 9s 留 300ms 是 3.3%）
4. **龙藏字体（E006）**：P5 是否切换字体？需确认是否引入 `long-cang/index.css`（项目 `素材/fonts/long-cang/` 已存在）
5. **配方 vs 模板对齐**：先修配方表对齐模板（快），还是改模板对齐配方（慢但更彻底）
