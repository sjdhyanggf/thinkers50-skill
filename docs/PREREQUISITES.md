# 前置依赖（PREREQUISITES）

## Python 3.12（必需）

`video-gen.py`（合成/渲染/发布）与 `xhs-gen.py`/`tietu-gen.py`（贴图）均为 Python 脚本，依赖 **playwright** 渲染 HTML 模板：

```bash
# Windows（下载安装 Python 3.12 后）
"C:/Program Files/Python312/python.exe" -m pip install playwright
"C:/Program Files/Python312/python.exe" -m playwright install chromium

# macOS / Linux
python3.12 -m pip install playwright && python3.12 -m playwright install chromium
```

> 注意 anaconda 内置 Python 默认不含 playwright 所需浏览器，建议用独立 3.12。

## 豆包语音 TTS（视频口播必需）

口播由字节豆包语音合成（`seed-audio-1.0`，支持**参考音色复刻**）。

1. 注册/登录[火山引擎豆包语音控制台](https://console.volcengine.com/)（语音技术 → 音色复刻）
2. 开通音色复刻能力，创建应用，获得 `X-Api-Key`（注意：是语音控制台的 Key，**不是**方舟 ARK Key、不是 coding token）
3. 配置方式三选一（优先级从上到下）：
   ```bash
   export DOUBAO_API_KEY=你的Key          # 推荐：环境变量
   # 或命令行参数 --ark-key 你的Key
   # 或在本仓库 references/视频/DOUBAO_API_KEY.txt 存放 Key（勿提交到 git）
   ```

无 Key 时脚本会直接报错退出（不合成），可先完文章/贴图流程。

## 参考音色（用户自备，仓库不附带）

任何愿意被复刻为口播的声音样本：

- 位置：`references/视频/素材/声音/参考音色.m4a`
- 要求：≤30s、≤10MB；wav / mp3 / pcm / ogg_opus 均可（m4a 自动转 wav）；建议一段平稳、吐字清晰的独白
- 切换参考音色后，口播需**全量重新生成**（新老音色混用会不连贯）
- 公共收尾（s5「下期见」）复用仓库自带 `closing-voice.mp3`，无需自备

## 可选

- ffmpeg：脚本内部调用（Windows 下可随 Python 环境安装）；合成前确认可用
- WebSearch：检索与验证人物观点依赖助手的联网搜索能力