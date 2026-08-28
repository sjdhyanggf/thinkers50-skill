# 安装指南（INSTALL）

把 thinkers50 安装为 agent skill，让它能被你的 AI 助手发现并调用。

## 1. 获取

```bash
git clone https://github.com/sjdhyanggf/thinkers50-skill.git
cd thinkers50-skill
```

## 2. 放置到 skill 目录

按你使用的运行环境选择**一个**目标目录，把整个 `thinkers50-skill` 文件夹复制/移动进去：

| 运行时 | Skill 目录 | 说明 |
|---|---|---|
| Claude Code | `~/.claude/skills/` | 放进后需重启会话生效 |
| 通用 agents 运行时（pi / Codex / Gemini CLI / Copilot CLI 等） | `~/.agents/skills/` | 跨运行时统一别名 |

以 Claude Code 为例：

```bash
mkdir -p ~/.claude/skills
cp -r thinkers50-skill ~/.claude/skills/thinkers50
# 或直接软链，便于随仓库更新
ln -s "$(pwd)/thinkers50-skill" ~/.claude/skills/thinkers50
```

> 技能目录安全命精：运行时会按 `~/.agents/skills/<技能名>/SKILL.md` 扫描，技能名取文件夹名，故安装副本须命名为 `thinkers50`。

## 3. 验证安装

新开会话，输入：

```
/thinkers50
```

若助手回复「请给一个话题」（或开始流程第 1 步搜热点），说明安装成功。

## 4. 首次使用前准备

- 按 `docs/PREREQUISITES.md` 配置 Python + 豆包 TTS Key
- 将**你自己的**录音样本放到 `references/视频/素材/声音/参考音色.m4a`（视频口播使用，仓库不附带）

## 常见问题

- **助手不识别 /thinkers50**：确认文件夹名是 `thinkers50` 且 `SKILL.md` 在其根；重启会话
- **找不到 Python**：脚本依赖 Python 3.12（见 PREREQUISITES.md），用 3.12 绝对路径运行
- 更多见 `docs/PREREQUISITES.md` 与 `docs/USAGE.md`。