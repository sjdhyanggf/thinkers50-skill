#!/usr/bin/env python3
"""白板手绘视频生成（5 屏 P 系列）：读 {主题}.js → 口播（豆包语音 seed-audio-1.0 参考音色复刻，无 Key 直接报错）→
按屏用 P1–P5 模板逐帧渲染（window.__setTime 驱动，动画与预览 CSS 一致）→ 合成 MP4（口播 + 关键帧音效 sfx 混音）。

用法：
  python video-gen.py <copy.js路径> <输出.mp4>
  [--template 模板目录]  [--template-version V1|V2]  [--preview 只渲染静音动画]  [--keep 保留中间文件]
  [--screens <输出目录>]   # 渲染 5 个 P 屏（P1–P5）动画完成态截图，供逐屏确认模板

两步流程（推荐，音频先审核再合成）：
  1) python video-gen.py --voice-only <copy.js> <输出.mp4>   # 生成口播到 *_video_work/ 供审核
  2) python video-gen.py --compose    <copy.js> <输出.mp4>   # 复用已审核音频，渲染帧并合成最终视频

--preview：跳过口播与混音，仅渲染动画帧并合成静音 MP4，供画面确认；确认后再跑完整命令配音。

模板与头像目录默认取脚本同级：
  - 模板目录  <脚本目录>/模板/模板V1（P1视频模板-V1.html … P5视频模板-V1.html）或 模板/模板V2（…-V2.html），
    --template-version V1（默认）/ V2 决定用哪套，--compose 按屏选用逐帧渲染；--template 可传目录覆盖
  - 头像  <脚本目录>/素材/avatars/{copy.js 中 avatar 字段}.svg（P 模板按 avatar 字段自动注入；人物须先有专属头像，无 default.svg 兜底）

依赖：playwright、edge-tts、requests、imageio-ffmpeg（自带 ffmpeg 可执行文件）。
"""
import argparse, asyncio, json, os, re, shutil, subprocess, sys
from pathlib import Path
from urllib.parse import unquote

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

ARK_ENDPOINT = 'https://openspeech.bytedance.com/api/v3/tts/create'
ARK_MODEL = 'seed-audio-1.0'
SR = 44100
W, H, FPS = 1080, 1920, 30

CLOSING_TEXT = "会学习，敢担责，有热爱。他们怎么想，我们做什么，下期见。"  # 统一收尾 s6 口播标准文案
CLOSING_VOICE = "closing-voice.mp3"  # 公共收尾口播素材（脚本同级），s6 文案一致时直接复用


# ---------- copy.js ----------

def parse_copy(path):
    src = Path(path).read_text(encoding="utf-8")
    m = re.search(r'^window\.COPY\s*=\s*(\{.*\});', src, re.S | re.M)
    if not m:
        sys.exit(f"无法解析 copy.js：{path}（要求 window.COPY = {...}; 顶格书写，且内部为合法 JSON）")
    return json.loads(m.group(1))


def s1_anim_done(copy):
    """s1 屏动画到位且仍可见的时刻（ms）：kicker 在电脑屏内逐字打字完成 + ask 逐字打字完成，
    但不得晚于 s1 屏淡出开始（下一屏 at - 300）——否则截图落在 s2 屏区间、封面会显示成 s2。
    与 P1 模板打字参数一致：kicker 延迟 KICKER_START=450 后 90ms/字，ask 90ms/字。"""
    s1 = copy['screens'][0]
    _n = lambda t: len(re.sub(r'\*', '', t))
    ask_done = s1['ask']['at'] + _n(s1['ask']['text']) * 90
    kick_done = s1['kicker']['at'] + 450 + _n(s1['kicker']['text']) * 90
    anim = max(ask_done, kick_done)
    nxt = copy['screens'][1]['at'] if len(copy['screens']) > 1 else anim
    return min(anim, max(nxt - 300, 0))


def shift_copy(copy, cover_ms):
    """片头封面：整体平移时间轴 +cover_ms（屏 at / 文案块 at / voiceAt / 总时长），返回深拷贝。"""
    if cover_ms <= 0:
        return copy
    c = json.loads(json.dumps(copy))
    c['dur'] = copy['dur'] + cover_ms
    for sc in c['screens']:
        sc['at'] += cover_ms
        if 'voiceAt' in sc:
            sc['voiceAt'] += cover_ms
        for v in sc.values():
            if isinstance(v, dict) and 'at' in v:
                v['at'] += cover_ms
            elif isinstance(v, list):
                for it in v:
                    if isinstance(it, dict) and 'at' in it:
                        it['at'] += cover_ms
    return c


# ---------- 口播 ----------

def plain(*parts):
    return re.sub(r'\*', '', ''.join(parts)).replace('·', '，')


def _tts_guard(txt):
    """豆包对「XX说：」开头的引语偶发吞掉引导语：TTS 文本统一「说：」→「说，」规避（屏幕文字仍保留「XX说：」）。
    同型引导词「表示：」「的观点：」也一并规避（曾踩坑：s2「梁文锋表示：」引导语被吞）。"""
    def g(s):
        s = s.replace('表示：', '表示，')
        s = s.replace('的观点：', '的观点，')
        return s.replace('说：', '说，')
    if isinstance(txt, list):
        return [g(s) for s in txt]
    return g(txt)


def build_lines(copy):
    """每屏口播文本：优先用该屏 voice 字段（干净口播稿，短句口语化，供 TTS 朗读）；无则按文案拼装回退。
    所有 TTS 文本统一过 _tts_guard：豆包对「XX说：」开头的引语偶发吞掉引导语，去冒号规避。"""
    screens = copy['screens']
    lines = []
    for i, sc in enumerate(screens):
        if sc.get('voice'):
            lines.append((i, sc['voiceAt'], _tts_guard(sc['voice'])))
            continue
        sid = sc['id']
        if sid == 's1':
            txt = plain(sc['kicker']['text'], '。', sc['ask']['text'])
        elif sid in ('s2', 's3'):
            txt = re.sub(r'([，。])\s+', r'\1',
                         plain(sc['say']['text'], sc['quote']['text'], '。', sc['exp']['text']))
        elif sid == 's4':
            items = ''.join(f"{it['text']}。" for it in sc['items'])
            txt = plain(sc['title']['text'], items, sc['foot']['text'])
        elif sid == 's5':
            txt = plain(sc['quote']['text'], '。', sc['sig']['text'])
        else:
            raise ValueError(f"未知屏 {sid}")
        lines.append((i, sc['voiceAt'], _tts_guard(txt)))
    return lines


def dur_ms(ff, path):
    r = subprocess.run([ff, '-i', str(path), '-f', 'null', '-'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    m = re.search(r'Duration:\s*(\d+):(\d+):(\d+\.\d+)', r.stderr)
    if not m:
        return None
    h, mi, se = m.groups()
    return int(h) * 3600000 + int(mi) * 60000 + int(round(float(se) * 1000))


def head_silent(ff, path, check_s=0.3, thresh_db=-50):
    """检测音频开头 check_s 秒是否接近静音（TTS 偶发丢开头时重试用）。
    用 mean_volume 而非 max_volume：丢开头时该段是纯底噪/静音，mean 会远低于 -50dB；
    正常语音开头持续有声，mean 高于 -50dB。max 易被零散底噪峰值骗过。"""
    r = subprocess.run([ff, '-i', str(path), '-t', str(check_s), '-af', 'volumedetect', '-f', 'null', '-'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    m = re.search(r'mean_volume:\s*(-?[\d.]+) dB', r.stderr)
    return bool(m) and float(m.group(1)) < thresh_db


def _verbatim_guard(text):
    """豆包对开头的「XX说：」偶发吞掉引导语（当说话人标签静默处理）。给以说话人引导开头的文本套
    Verbatim 照读指令：指令前缀 + 双引号包住正文，强制逐字读、引导语不再被吞。"""
    if re.match(r'^[^，。！？…；]{1,8}说[：，]', text):
        return f'请把双引号内的内容一字不差地完整念出来："{text}"'
    return text


def _ref_audio_base64(ff, ref_path, work_dir):
    """参考音频 → base64。非 wav 一律转码为 wav（API 仅支持 wav/mp3/pcm/ogg_opus，m4a 不在其中；
    pcm 无头需采样率声明，统一转 wav 最稳）。限制：≤30s、≤10MB。wav 缓存于 work_dir/_ref.wav。"""
    import base64
    p = Path(ref_path)
    if not p.exists():
        sys.exit(f"参考音频不存在：{p}")
    dur = dur_ms(ff, str(p))
    if dur and dur > 30000:
        sys.exit(f"参考音频超 30s 限制（{dur / 1000:.1f}s）：{p.name}")
    if p.suffix.lower() == '.wav':
        return base64.b64encode(p.read_bytes()).decode()
    wav = work_dir / "_ref.wav"
    if not wav.exists():
        wav.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([ff, '-y', '-i', str(p), '-ac', '1', '-ar', '44100',
                            '-c:a', 'pcm_s16le', str(wav)],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        if r.returncode != 0 or not wav.exists():
            print(r.stderr[-1500:])
            sys.exit(f"参考音频转码失败：{p.name}")
    return base64.b64encode(wav.read_bytes()).decode()


class ArkTTS:
    """豆包语音同步合成（openspeech /api/v3/tts/create），参考音色复刻。pace 为 speech_rate（-50~100，100=2x）。
    只用参考音频（references 发 audio_data，text_prompt 用 @音频1 引用），不使用预设 speaker 音色。"""
    def __init__(self, key, ref_base64):
        self.key = key
        self.ref_base64 = ref_base64
    def base_pace(self):
        return 30
    def faster(self, pace):
        return min(pace + 5, 100)
    async def synth(self, out, text, pace):
        import base64
        import requests
        text = _verbatim_guard(text)
        body = {"model": ARK_MODEL, "text_prompt": f"@音频1 {text}",
                "references": [{"audio_data": self.ref_base64}],
                "audio_config": {"format": "mp3", "sample_rate": 44100,
                                 "pitch_rate": 1.2, "speech_rate": pace, "loudness_rate": 6},
                "watermark": {}}
        for attempt in range(6):
            try:
                r = requests.post(ARK_ENDPOINT,
                                  headers={"X-Api-Key": self.key,
                                           "Content-Type": "application/json"},
                                  json=body, timeout=300)
                if r.status_code != 200:
                    raise RuntimeError(f"豆包语音 {r.status_code}: {r.text[:200]}")
                d = r.json()
                audio = d.get("audio")
                if not audio:
                    raise RuntimeError(f"豆包语音响应无 audio: {str(d)[:200]}")
                Path(out).write_bytes(base64.b64decode(audio))
                return
            except Exception as e:
                if attempt == 5:
                    raise
                print(f"    retry {attempt + 1}/5: {type(e).__name__}", flush=True)
                await asyncio.sleep(3)


def _sync_closing(voice_dir, copy):
    """收尾口播统一封装：收尾屏 voice 与标准文案一致时，从公共素材 closing-voice.mp3 复制到该屏对应 sN.mp3
    （N 为收尾屏在 screens 中的索引+1，避免沿用固定 s6 导致 5 屏下读写错位）。
    文案不一致则不动（走正常 TTS 生成），返回已写入的文件名（如 s5.mp3）或 None。"""
    idx = next((i for i, sc in enumerate(copy['screens']) if sc['id'] == 's5'), None)
    if idx is None:
        return None
    v = copy['screens'][idx].get('voice')
    txt = ''.join(v) if isinstance(v, list) else (v or '')
    if txt.replace(' ', '') != CLOSING_TEXT.replace(' ', ''):
        return None
    here = Path(__file__).resolve().parent.parent  # references/视频 根
    closing = here / "素材" / "声音" / CLOSING_VOICE
    if not closing.exists():
        return None
    final = voice_dir / f"s{idx + 1}.mp3"
    shutil.copy2(closing, final)
    return final.name


def _join_segments(ff, voice_dir, sid, seg_mp3s, final):
    """把一屏口播的多段 mp3 拼成单条 s{sid}.mp3。单段直接改名为 final；多段转 wav 后 concat 拼回（段间有 TTS 自带停顿）。"""
    if len(seg_mp3s) == 1:
        os.replace(seg_mp3s[0], final)
        return
    tmp = voice_dir / f"_s{sid}_join"
    tmp.mkdir(exist_ok=True)
    wavs = []
    for k, p in enumerate(seg_mp3s):
        w = tmp / f"{k}.wav"
        subprocess.run([ff, '-y', '-i', str(p), '-ac', '1', '-ar', str(SR), str(w)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
        wavs.append(str(w))
    lst = tmp / "list.txt"
    lst.write_text('\n'.join(f"file '{w}'" for w in wavs), encoding='utf-8')
    r = subprocess.run([ff, '-y', '-f', 'concat', '-safe', '0', '-i', str(lst),
                        '-c:a', 'libmp3lame', '-b:a', '192k', '-ar', str(SR), str(final)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        print(r.stderr[-1500:])
        sys.exit(1)
    for p in seg_mp3s:
        p.unlink(missing_ok=True)
    shutil.rmtree(tmp, ignore_errors=True)


async def make_voice_async(ff, copy, voice_dir, tts, only=None):
    """逐屏生成口播（固定语速 pace=tts.base_pace()，不做按预算提速校准）。
    voice 为列表时逐段生成（每段一个 TTS 调用，规避长句丢字），再拼接成单条 sN.mp3。
    每段开头静音（疑似丢字）则重试同语速（最多 6 次）。
    only：可选的屏 id 集合（如 {'s3','s4'}），只重新生成这些屏，其余保留已有音频；None 则全量生成。"""
    lines = build_lines(copy)
    screens = copy['screens']
    voice_dir.mkdir(exist_ok=True)
    for idx, off, text in lines:
        if only and screens[idx]['id'] not in only:
            continue
        if screens[idx]['id'] == 's5':
            fname = _sync_closing(voice_dir, copy)
            if fname:
                d = dur_ms(ff, voice_dir / fname)
                print(f"  s5: 复用公共收尾素材 {CLOSING_VOICE}（{d / 1000:.2f}s）", flush=True)
                continue
        segs = text if isinstance(text, list) else [text]
        pace = tts.base_pace()
        seg_mp3s = []
        for si, seg in enumerate(segs):
            out = voice_dir / f"_s{idx + 1}_{si}.mp3"
            ok = False
            for _ in range(6):
                await tts.synth(out, seg, pace)
                d = dur_ms(ff, out)
                if d is None:
                    break
                if not head_silent(ff, out):
                    print(f"  s{idx + 1} 段{si + 1}/{len(segs)}: dur={d / 1000:6.2f}s pace={pace} OK", flush=True)
                    ok = True
                    break
                print(f"  s{idx + 1} 段{si + 1}/{len(segs)}: 开头静音(疑似开头丢失) 重试同一语速", flush=True)
            if not ok:
                print(f"  s{idx + 1} 段{si + 1}/{len(segs)}: WARN 测时长失败（口播已生成但未校准）", flush=True)
            seg_mp3s.append(out)
        final = voice_dir / f"s{idx + 1}.mp3"
        _join_segments(ff, voice_dir, idx + 1, seg_mp3s, final)
        d = dur_ms(ff, final)
        print(f"  s{idx + 1}: 合成 {d / 1000:6.2f}s（{len(segs)} 段）" if d else f"  s{idx + 1}: WARN 测时长失败", flush=True)


# ---------- 语音驱动时间轴 ----------

VOICE_GAP = 400   # 文字先出、声音跟进（ms）
SCREEN_GAP = 400  # 口播结束到切下一屏的余量（ms）


def _block_specs(sc):
    """返回 [(块引用, 文本), ...]：屏内各文案块及其文本，用于按字数比例定弹出时刻。"""
    sid = sc['id']
    if sid == 's1':
        specs = [(sc['kicker'], sc['kicker']['text']), (sc['ask'], sc['ask']['text'])]
    elif sid in ('s2', 's3'):
        specs = [(sc[k], sc[k]['text']) for k in ('name', 'title', 'say', 'quote', 'exp')]
    elif sid == 's4':
        specs = [(sc['title'], sc['title']['text'])]
        specs += [(it, it['text']) for it in sc['items']]
        specs += [(sc['foot'], sc['foot']['text'])]
    elif sid == 's5':
        specs = [(sc['quote'], sc['quote']['text']), (sc['sig'], sc['sig']['text'])]
    else:
        specs = []
    return specs


def _norm_tts(t):
    """口播/文案块归一化：去掉 *、「」与空白，·/、→ ，——用于在口播文本中锚定文案子句。"""
    t = re.sub(r'[「」*]', '', t)
    t = t.replace('·', '，').replace('、', '，')
    return re.sub(r'\s+', '', t)


def _anchor_ms(voice_txt, d, va, needle):
    """口播文本内子句 needle 的起始字符位置 → 时刻（假设匀速语速）。找不到返回 None。"""
    v, n = _norm_tts(voice_txt), _norm_tts(needle)
    i = v.find(n)
    if i < 0 or not v:
        return None
    return va + int(d * i / len(v))


def fit_timeline(ff, copy, voice_dir):
    """按语音真实时长重算各屏时间轴（屏 at / voiceAt / 文案块 at / dur），原地修改 copy 并返回摘要。
    每屏：屏开始弹首块文案 → 400ms 后口播进入 → 口播结束 +400ms 切下一屏；
    屏内后续文案块按字数比例分布在屏区间内（第 2 块起在「上一块念完」处弹出）。
    s2/s3 人物屏单独处理：name → title →「XX说：」先依次弹出，voiceAt 落在「XX说：」弹出后 400ms，
    quote/exp 按口播文本内位置（均匀语速近似）在口播过程中同步弹出。"""
    screens = copy['screens']
    durs = [dur_ms(ff, voice_dir / f"s{i + 1}.mp3") or 0 for i in range(len(screens))]
    cur = 0
    summary = []

    def _write_sfx(sc, va, d):
        """带 end 的持续音效（如打字声）：回写 at=voiceAt、end=voice 结束。"""
        for sfx in sc.get('sfx', []):
            if 'end' in sfx:
                sfx['at'] = va
                sfx['end'] = va + d
    for i, sc in enumerate(screens):
        d = durs[i]
        if sc['id'] in ('s2', 's3'):
            # 人物屏：名字/身份/引导语在屏开始同时弹出，voiceAt 稍延后（文字先出、声音跟进），
            # quote/exp 按口播文本内位置（均匀语速近似）在口播过程中同步弹出。
            sc['at'] = cur
            for key in ('name', 'title', 'say'):
                sc[key]['at'] = cur
            va = cur + VOICE_GAP
            sc['voiceAt'] = va
            voice_txt = ''.join(sc['voice']) if isinstance(sc.get('voice'), list) else (sc.get('voice') or '')
            for blk, key, frac in ((sc['quote'], 'quote', 0.3), (sc['exp'], 'exp', 0.7)):
                a = _anchor_ms(voice_txt, d, va, re.sub(r'\*', '', sc[key]['text']))
                blk['at'] = a if a is not None else va + int(d * frac)
            _write_sfx(sc, va, d)
            nxt = va + d + SCREEN_GAP
            summary.append((sc['id'], sc['at'], sc['voiceAt'], d, nxt))
            cur = nxt
            continue
        va = cur + VOICE_GAP
        span = VOICE_GAP + d  # 屏内文案分布区间：屏开始 → 口播结束
        sc['at'] = cur
        sc['voiceAt'] = va
        specs = _block_specs(sc)
        total = sum(len(re.sub(r'\*', '', t)) for _, t in specs)
        acc = 0
        for j, (blk, t) in enumerate(specs):
            n = len(re.sub(r'\*', '', t))
            blk['at'] = cur if j == 0 else cur + int(span * acc / total) if total else cur
            acc += n
        _write_sfx(sc, va, d)
        nxt = va + d + SCREEN_GAP
        summary.append((sc['id'], sc['at'], sc['voiceAt'], d, nxt))
        cur = nxt
    copy['dur'] = cur
    return summary


def write_copy(path, copy):
    """回写 copy.js：保留原文件 window.COPY = 之前的注释头，时间轴 body 用 JSON 重排。"""
    src = Path(path).read_text(encoding="utf-8")
    i = src.rfind('window.COPY')
    header = src[:i]
    body = json.dumps(copy, ensure_ascii=False, indent=2)
    Path(path).write_text(header + 'window.COPY = ' + body + ';\n', encoding="utf-8")


def print_timeline(summary, dur):
    for sid, at, va, d, nxt in summary:
        print(f"  {sid}: at={at / 1000:6.1f}s voiceAt={va / 1000:6.1f}s 口播{d / 1000:5.2f}s 切屏→{nxt / 1000:6.1f}s", flush=True)
    print(f"  总时长 {dur / 1000:.1f}s", flush=True)


# ---------- 渲染帧 ----------

def render_frames(copy_js, copy, templates_dir, frames_dir, dur_ms_total,
                  cover_ms=0, cover_anim_t=0, version="V1"):
    """按屏用 P1–P5 模板逐帧渲染：route 步骤3.js 提供当期 copy 内容，逐帧调 window.__setTime(rt) 驱动动画
    （P 模板内置 JS 动画引擎，与预览 CSS 动画一致）。切屏时重载对应模板。
    templates_dir 指向 模板/模板V1 或 模板/模板V2；文件名 P{i}视频模板-{version}.html 与版本一致。
    cover_ms>0 时片头前置静态封面：前 cover_ms 毫秒用 P1 模板渲染 s1 动画完成态（cover_anim_t 时刻，未偏移
    时间轴上 s1 动画完成时刻；若加 cover_ms 会落到 s2 屏区间、封面显示成 s2），之后正常动画。"""
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir()
    N = int(FPS * dur_ms_total / 1000)
    copy_src = Path(copy_js).read_text(encoding="utf-8")
    errors = []
    times = [sc['at'] for sc in copy['screens']]

    def on_console(m):
        try:
            url = m.location.get('url', '') if isinstance(m.location, dict) else str(m.location)
        except Exception:
            url = ''
        if m.type == "error" and '.woff' not in m.text and '.woff' not in url:
            errors.append(f"console:{m.type}: {m.text} ({url})")

    def screen_index(rt):
        k = 0
        for i, at in enumerate(times):
            if rt >= at:
                k = i
        return k

    with sync_playwright() as p:
        b = p.chromium.launch()
        pg, cur = None, None
        for i in range(N):
            t = i / FPS * 1000
            if cover_ms > 0 and t < cover_ms:
                sidx, rt = 0, cover_anim_t
            else:
                rt = t - cover_ms
                sidx = screen_index(rt)
            if sidx != cur:
                if pg:
                    pg.close()
                pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
                pg.route(lambda u: unquote(u).endswith('视频结构步骤3.js'),
                         lambda r: r.fulfill(status=200, content_type='application/javascript', body=copy_src))
                pg.on("pageerror", lambda e, sidx=sidx: errors.append(f"P{sidx + 1} pageerror: {e}"))
                pg.on("console", on_console)
                pg.goto((templates_dir / f"P{sidx + 1}视频模板-{version}.html").resolve().as_uri(), wait_until="load")
                pg.evaluate("document.fonts.ready")
                cur = sidx
            pg.evaluate(f"window.__setTime({rt})")
            pg.screenshot(path=str(frames_dir / f"{i:04d}.png"), type="png")
            if i % 120 == 0:
                print(f"  frame {i}/{N} ({t / 1000:.1f}s)", flush=True)
        if pg:
            pg.close()
        b.close()
    return errors


# ---------- 逐屏预览（P1–P5） ----------

def screen_max_rel(copy, sid):
    """该屏文案块最晚出现的相对时刻（ms，相对屏开始）。"""
    sc = next((x for x in copy['screens'] if x['id'] == sid), None)
    if not sc:
        return 0
    ats = []
    for v in sc.values():
        if isinstance(v, dict) and 'at' in v:
            ats.append(v['at'])
        elif isinstance(v, list):
            for it in v:
                if isinstance(it, dict) and 'at' in it:
                    ats.append(it['at'])
    return max((a - sc['at'] for a in ats), default=0)


def render_screens(copy_js_path, copy, out_dir, templates_dir, version="V1"):
    """渲染 5 个 P 屏（P1–P5）动画完成态截图到 out_dir/预览-P{i}.png，供逐屏确认模板。
    模板 script 引用的 视频结构步骤3.js 被路由为当期 copy.js 内容；等待该屏最晚动画结束后截图。"""
    copy_src = Path(copy_js_path).read_text(encoding="utf-8")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch()
        for i in range(1, 6):
            tpl = templates_dir / f"P{i}视频模板-{version}.html"
            if not tpl.exists():
                errors.append(f"缺模板 {tpl}")
                continue
            pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
            pg.route(lambda url: unquote(url).endswith('视频结构步骤3.js'),
                     lambda r: r.fulfill(status=200, content_type='application/javascript', body=copy_src))
            pg.on("pageerror", lambda e, i=i: errors.append(f"P{i} pageerror: {e}"))
            pg.goto(tpl.resolve().as_uri(), wait_until="load")
            pg.evaluate("document.fonts.ready")
            wait = screen_max_rel(copy, f"s{i}") + 1600
            pg.wait_for_timeout(wait)
            pg.screenshot(path=str(out / f"预览-P{i}.png"))
            print(f"  P{i} -> 预览-P{i}.png（等 {wait / 1000:.1f}s）", flush=True)
            pg.close()
        b.close()
    return errors


# ---------- 合成 + 混音 ----------

def frames_to_silent(ff, frames_dir, silent):
    # image2 序列输入：目录路径中的字面 % 需转义为 %%（序列占位 %04d 保留），
    # 否则含 % 的路径（如主题「每天进步1%…」）会触发 Invalid argument
    in_pattern = str(frames_dir).replace("%", "%%") + os.sep + "%04d.png"
    cmd = [ff, '-y', '-framerate', str(FPS), '-i', in_pattern,
           '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', '-preset', 'medium',
           '-movflags', '+faststart', str(silent)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        print(r.stderr[-3000:])
        sys.exit(1)


def _sfx_at_ms(sfx):
    """音效时刻：sfx.at 为绝对毫秒（js 规范：写具体时间，不写块引用/相对写法，时间由语音回写后照抄）。"""
    at = sfx.get('at')
    if not isinstance(at, (int, float)):
        print(f"  警告: sfx.at 需写具体毫秒，当前 {at!r} 已忽略（屏 {sfx.get('file', '?')}）", flush=True)
        return None
    return int(at)


def mix(ff, silent, voice_dir, sfx_dir, copy, out):
    """混音：各屏口播 + 关键帧音效（copy.js 每屏 sfx 驱动，后期换音效只改 js；开场音也走 sfx）。
    输入流：silent=0:v，s1..sN=1..N，音效=N+1..。"""
    screens, dur = copy['screens'], copy['dur']
    voice_at = [sc['voiceAt'] for sc in screens]

    sfx_specs = []
    for i, sc in enumerate(screens):
        for sfx in sc.get('sfx', []):
            at = _sfx_at_ms(sfx)
            if at is None:
                continue
            fname = str(sfx.get('file', ''))
            if not (sfx_dir / fname).exists():
                print(f"  警告: 音效文件不存在，跳过 {sfx_dir / fname}", flush=True)
                continue
            # 带 end 的持续音效（如打字声）：从 at 播放到 end 截断（秒）；无 end 播到文件结束
            end = sfx.get('end')
            dur = (end - at) / 1000 if isinstance(end, (int, float)) else None
            sfx_specs.append((at, fname, float(sfx.get('vol', 1.0)), dur))
    sfx_specs.sort(key=lambda x: x[0])

    inputs, filters = [], []
    for i in range(len(screens)):
        inputs += ['-i', str(voice_dir / f"s{i + 1}.mp3")]            # inputs 1..N
        filters.append(f"[{i + 1}:a]adelay={voice_at[i]}|{voice_at[i]}[a{i}]")
    for k, (at, fname, vol, dur) in enumerate(sfx_specs):
        inputs += ['-i', str(sfx_dir / fname)]                        # inputs N+1..
        f = f"[{len(screens) + 1 + k}:a]volume={vol}"
        if dur is not None:
            f += f",atrim=duration={dur:.3f},asetpts=PTS-STARTPTS"    # 裁剪到 end 时刻
        f += f",adelay={at}|{at}[asfx{k}]"
        filters.append(f)
    n_in = len(screens) + len(sfx_specs)
    filters.append(''.join(f"[a{i}]" for i in range(len(screens)))
                   + ''.join(f"[asfx{k}]" for k in range(len(sfx_specs)))
                   + f"amix=inputs={n_in}:normalize=0[out]")

    cmd = [ff, '-y', '-i', str(silent)] + inputs
    cmd += ['-filter_complex', ';'.join(filters)]
    cmd += ['-map', '0:v', '-map', '[out]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
            '-t', str(dur / 1000), '-movflags', '+faststart', str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if r.returncode != 0:
        print(r.stderr[-2500:])
        sys.exit(1)


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("copy_js", help="copy.js 路径（唯一内容/时间源）")
    ap.add_argument("out", help="输出 MP4 路径")
    ap.add_argument("--template", default=None, help="模板目录（默认 模板/模板{version}；可传 模板/模板V1 或 模板/模板V2 覆盖）")
    ap.add_argument("--template-version", choices=["V1", "V2"], default="V1",
                    help="模板版本：V1（默认）/ V2；决定使用 模板/模板V1 还是 模板/模板V2 下的 P1–P5 模板")
    ap.add_argument("--preview", action="store_true", help="只渲染静音动画视频（不配音不混音），用于画面确认")
    ap.add_argument("--screens", action="store_true",
                    help="渲染 5 个 P 屏（P1–P5）动画完成态截图到 <输出目录>，供逐屏确认模板，不渲染视频")
    ap.add_argument("--voice-only", action="store_true", help="仅生成口播到 *_video_work/ 供审核，不渲染帧不合成视频")
    ap.add_argument("--compose", action="store_true", help="复用 *_video_work/ 已生成的口播与音效，渲染帧并合成视频（需先跑 --voice-only）")
    ap.add_argument("--ark-key", default=None, help="豆包语音 X-Api-Key（优先于环境变量 DOUBAO_API_KEY / ARK_API_KEY；不设直接报错，参考音色复刻必需）")
    ap.add_argument("--ref-audio",
                    default=str(Path(__file__).resolve().parent.parent / "素材" / "声音" / "参考音色.m4a"),
                    help="参考音频复刻音色（默认 素材/声音/参考音色.m4a；≤30s、≤10MB；m4a 自动转 wav；需豆包 Key）")
    ap.add_argument("--cover", type=float, default=0.0,
                    help="片头封面秒数：开头先显示 s1 完整画面（静态），随后进入正常动画；默认 0 不加")
    ap.add_argument("--only", default=None,
                    help="仅重新生成指定屏口播（逗号分隔，如 --only s3,s4），其余屏保留已有音频；不传则全量生成")
    ap.add_argument("--keep", action="store_true", help="保留中间帧/音频（输出旁 *_video_work/）")
    ap.add_argument("--fit-time", action="store_true",
                    help="按 *_video_work/voice/ 真实口播时长重算 copy.js 时间轴并回写，不生成语音、不渲染")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent.parent  # references/视频 根
    templates_dir = Path(args.template) if args.template else here / "模板" / f"模板{args.template_version}"
    if not templates_dir.exists():
        sys.exit(f"缺少模板目录：{templates_dir}（应含 P1视频模板-{args.template_version}.html … P5视频模板-{args.template_version}.html）")

    copy = parse_copy(args.copy_js)
    cover_ms = int(args.cover * 1000)
    if cover_ms > 0:
        copy = shift_copy(copy, cover_ms)
        cover_anim_t = s1_anim_done(copy)  # 封面静态帧取偏移后时间轴上的 s1 动画完成时刻
    else:
        cover_anim_t = 0

    if args.screens:
        errors = render_screens(args.copy_js, copy, args.out, templates_dir, args.template_version)
        if errors:
            print("渲染报错（已尽力渲染，请核查）：", flush=True)
            for e in errors[:20]:
                print("  ", e, flush=True)
        print(f"DONE(5 屏预览输出): {Path(args.out).resolve()}（预览-P1..P5.png）", flush=True)
        return

    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    work = out.parent / (out.stem + "_video_work")
    ff = imageio_ffmpeg.get_ffmpeg_exe()

    def pick_tts():
        ark_key = args.ark_key or os.environ.get("DOUBAO_API_KEY") or os.environ.get("ARK_API_KEY")
        if not ark_key:
            kf = Path(__file__).resolve().parent.parent / "DOUBAO_API_KEY.txt"
            if kf.exists():
                ark_key = kf.read_text(encoding="utf-8").strip()
        if not ark_key:
            sys.exit("缺少豆包语音 Key：请设环境变量 DOUBAO_API_KEY、带 --ark-key，或在 references/视频/DOUBAO_API_KEY.txt 存放 Key（参考音色复刻必需，无 Key 不合成）")
        b64 = _ref_audio_base64(ff, args.ref_audio, work)
        return (ArkTTS(ark_key, ref_base64=b64),
                f"豆包 seed-audio-1.0，参考音色复刻（{Path(args.ref_audio).name}），固定 1.3x 语速")

    if args.voice_only:
        work.mkdir(exist_ok=True)  # 不清空已有音频，支持 --only 增量重生成
        only = set(x.strip() for x in args.only.split(',')) if args.only else None
        tts, desc = pick_tts()
        scope = '仅 ' + ','.join(sorted(only)) if only else '全量'
        print(f"生成口播（{desc}，{scope}）...", flush=True)
        voice_dir = work / "voice"
        asyncio.run(make_voice_async(ff, copy, voice_dir, tts, only))
        print(f"DONE(音频已生成): {work}（口播在 voice/）", flush=True)
        # 语音为源真相：全量或增量后时间轴都按真实时长重算并回写 copy.js
        summary = fit_timeline(ff, copy, voice_dir)
        write_copy(args.copy_js, copy)
        print(f"时间轴已按语音回写: {args.copy_js}", flush=True)
        print_timeline(summary, copy['dur'])
        return

    voice_dir = work / "voice"
    if args.fit_time:
        if not voice_dir.exists():
            sys.exit(f"缺少音频 {voice_dir}，请先运行 --voice-only 生成并审核")
        summary = fit_timeline(ff, copy, voice_dir)
        write_copy(args.copy_js, copy)
        print(f"时间轴已按语音回写: {args.copy_js}", flush=True)
        print_timeline(summary, copy['dur'])
        return

    if args.compose:
        if not voice_dir.exists():
            sys.exit(f"缺少音频 {voice_dir}，请先运行 --voice-only 生成并审核")
        _sync_closing(voice_dir, copy)  # 收尾口播统一复用公共素材（文案一致时）
    else:
        # 不清空 voice 音频：只清理旧的渲染中间产物（口播由下方全量生成覆盖重写）
        work.mkdir(exist_ok=True)
        for p in ('frames', 'silent.mp4'):
            q = work / p
            if q.is_dir():
                shutil.rmtree(q, ignore_errors=True)
            elif q.exists():
                q.unlink()

    print("1/5 渲染动画帧（按屏用 P1–P5 模板 + 路由 copy.js）...", flush=True)
    frames = work / "frames"
    errors = render_frames(args.copy_js, copy, templates_dir, frames, copy['dur'], cover_ms, cover_anim_t, args.template_version)

    print("2/5 帧合成动画视频 ...", flush=True)
    if args.preview:
        frames_to_silent(ff, frames, out)  # 预览：直接输出静音 MP4
        shutil.rmtree(frames, ignore_errors=True)  # 只删帧，保留 voice 口播与音效
        if errors:
            print("JS 渲染报错（已尽力渲染，请核查）：", flush=True)
            for e in errors[:20]:
                print("  ", e, flush=True)
        print(f"DONE(预览，静音): {out}  ({out.stat().st_size / 1048576:.1f} MB)", flush=True)
        return

    silent = work / "silent.mp4"
    frames_to_silent(ff, frames, silent)

    if args.compose:
        print(f"3/5 复用已审核口播 {voice_dir} ...", flush=True)
    else:
        tts, desc = pick_tts()
        print(f"3/5 生成口播（{desc}）...", flush=True)
        asyncio.run(make_voice_async(ff, copy, voice_dir, tts))

    print("4/5 混音口播与关键帧音效（sfx 由 {主题}.js 驱动，文件缺失自动跳过）...", flush=True)
    mix(ff, silent, voice_dir, here / "素材" / "声音", copy, out)

    if not args.keep:
        # 保留口播（voice/），仅清理渲染中间产物，以便后续用 --only 只重生成单段口播
        for p in ('frames', 'silent.mp4'):
            q = work / p
            if q.is_dir():
                shutil.rmtree(q, ignore_errors=True)
            elif q.exists():
                q.unlink()

    if errors:
        print("JS 渲染报错（已尽力渲染，请核查）：", flush=True)
        for e in errors[:20]:
            print("  ", e, flush=True)
    size = out.stat().st_size / 1048576
    print(f"DONE: {out}  ({size:.1f} MB)", flush=True)


if __name__ == "__main__":
    main()
