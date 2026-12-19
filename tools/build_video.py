"""Build a <5 minute narrated Video Abstract from the defense slides.

Requires: PyMuPDF (in the project venv), ffmpeg/ffprobe, Windows SAPI Chinese voice.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
SLIDES_PDF = ROOT / "deliverables" / "slides" / "Steam独立游戏定价与发行决策_答辩.pdf"
OUT = ROOT / "deliverables" / "video"
OUT.mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.gettempdir()) / "steam-video-build"
TMP.mkdir(parents=True, exist_ok=True)

# (slide number in the 17-slide deck, narration text)
NARRATION = [
    (1, "这是一项关于 Steam 付费独立游戏的统计建模项目。我们用两万八千四百款商店快照，"
        "研究价格、语言和功能与累计评论、破圈概率的关系，并把结果做成五页交互系统。"),
    (2, "上线前，团队要决定价格、语言、平台和功能。我们关心：价格每加一美元，典型评论量会变多少？"
        "中文、多人、成就与破圈胜算有什么关系？这个价格有足够的历史样本支持吗？"),
    (3, "原始数据有十五万四千多条记录。按独立游戏、年份、付费、价格不超过六十美元、"
        "累计评论至少十条逐层筛选，最后留下两万八千四百款，二十五列，没有缺失。"
        "快照不能完整回溯首发状态，结论只描述快照上的条件关联。"),
    (4, "最终样本里，好评率达到百分之八十、累计评论却不足五百条的游戏有一万四千二百一十五款，"
        "占百分之五十点零五。两项都达到的只有两千七百八十八款，占百分之九点八二。"
        "这里的叫座，仅指评论规模，不是销量或收入。"),
    (5, "价格与对数评论数的相关系数是零点二二二，分箱平均热度在高价区达到峰值，但高价组样本很少。"
        "支持简体中文的组，评论数中位数是九十七，未列组是二十九；差异显著，"
        "但预算、题材和发行年限也在同时起作用。"),
    (6, "建模使用同一份按破圈标签分层的八十二十切分：两万二千七百二十款训练，五千六百八十款保留。"
        "回归预测累计评论数的对数，分类预测是否破圈；预处理、调参和阈值都在训练侧完成，"
        "保留集只用于最终评估。"),
    (8, "固定其他输入，价格从九点九九美元加到十点九九美元时，无多人模式的典型评论量高百分之六点二三，"
        "有多人模式高百分之七点九三。价格平方项为负，转折点大约在四十四点九五和五十四点零一美元，"
        "但置信区间越过训练上限，不能据此确定最优价格。"),
    (9, "默认 Logit 的保留集 AUC 是零点七六八，平均精确率零点二八五，Brier 分数零点零八零；"
        "随机森林的 AUC 略高，为零点七九八。阈值从零点五降到训练侧约登指数选出的零点一零零四后，"
        "召回率从百分之三点九四提高到百分之七十点七九，精确率降到百分之二十点五九。"),
    (10, "在其他变量固定时，列有中文的游戏，破圈优势是未列中文的三点六七倍，"
         "百分之九十五区间为三点三零到四点零九。优势不是概率：如果未列中文时破圈概率是百分之十，"
         "按这个优势换算约为百分之二十八点九七。抢先体验的区间跨过一，方向不确定。"),
    (11, "把评论门槛降到零条，样本从两万八千四百增加到六万零九百三十七，"
         "破圈率从百分之九点八二降到百分之四点五八。ROC 曲线下面积从零点七六八升到零点八三一，"
         "平均精确率从零点二八五降到零点二二七，Brier 从零点零八零降到零点零三九。"
         "指标变了，基准率也变了。"),
    (13, "五页系统里，发行模拟器让用户输入十五项基础特征，模型自动构造十七项扩展特征，"
         "输出典型评论量、破圈概率、销量情景和风险分档。销量只是每条评论二十到五十五份的经验换算；"
         "价格扫描在五十美元内按美分计算，并显示每个价格档的样本量。"),
    (14, "为了避免在稀疏区间推荐价格，我们按五美元一档统计历史样本，每档至少三十款才进入候选。"
         "默认观察年限三年时，高价档只有二十五款甚至三款。"
         "默认情景下两个目标的候选价都是二十美元；九点九九和十四点九九的对比是评论量多四十三点七条、"
         "破圈概率高四点四四个百分点。"),
    (16, "模型可以比较情景差异、识别条件关联的方向和区间、检查价格档的样本支持；"
         "但它不能证明因果，不能预测真实首发，也不能估计利润。下一步需要带日期的首发历史、"
         "因果设计和外部验证，并把成本和价格弹性纳入模型。"),
    (17, "我们想把模型当作发行讨论的罗盘，而不是预言机。所有数据、代码、报告和这个视频都在公开仓库里，"
         "谢谢大家。"),
]

TTS_RATE = 2
LEAD = 0.20
TAIL = 0.25


def ffprobe_duration(path):
    exe = shutil.which("ffprobe") or "ffprobe"
    r = subprocess.run([exe, "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def render_slides():
    doc = pymupdf.open(SLIDES_PDF)
    for n, _ in NARRATION:
        page = doc[n - 1]
        scale = 1920 / page.rect.width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
        path = TMP / f"slide_{n:02d}.png"
        pix.save(path)
        print("slide", n, pix.width, pix.height)


def synthesize():
    items = [{"wav": str(TMP / f"audio_{n:02d}.wav"), "text": text} for n, text in NARRATION]
    data = TMP / "narration.json"
    data.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    ps = TMP / "tts.ps1"
    ps.write_text(
        "Add-Type -AssemblyName System.Speech\n"
        "$items = Get-Content -Raw -Encoding UTF8 '" + str(data).replace("'", "''") + "' | ConvertFrom-Json\n"
        "$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer\n"
        "$synth.SelectVoice('Microsoft Huihui Desktop')\n"
        f"$synth.Rate = {TTS_RATE}\n"
        "foreach ($it in $items) {\n"
        "  $synth.SetOutputToWaveFile($it.wav)\n"
        "  $synth.Speak([string]$it.text)\n"
        "}\n"
        "$synth.SetOutputToNull()\n"
        "$synth.Dispose()\n",
        encoding="utf-8",
    )
    exe = shutil.which("pwsh") or shutil.which("powershell") or "pwsh"
    subprocess.run([exe, "-NoProfile", "-File", str(ps)], check=True)
    for n, _ in NARRATION:
        print("audio", n, round(ffprobe_duration(TMP / f"audio_{n:02d}.wav"), 2))


def build_video():
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    entries = []
    t = 0.0
    srt_lines = []
    for i, (n, text) in enumerate(NARRATION, 1):
        audio = TMP / f"audio_{n:02d}.wav"
        dur = ffprobe_duration(audio) + LEAD + TAIL
        seg = TMP / f"seg_{i:02d}.mp4"
        vf = (f"[0:v]scale=1920:1080:flags=lanczos,format=yuv420p[v];"
              f"[1:a]adelay={int(LEAD*1000)}:all=1,apad=pad_dur={TAIL}[a]")
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30",
                        "-i", str(TMP / f"slide_{n:02d}.png"), "-i", str(audio),
                        "-filter_complex", vf, "-map", "[v]", "-map", "[a]",
                        "-t", f"{dur:.3f}", "-r", "30", "-c:v", "libx264", "-preset", "fast",
                        "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                        "-ar", "44100", "-movflags", "+faststart", str(seg)],
                       check=True)
        entries.append(f"file '{seg.as_posix()}'")
        start, end = t, t + dur
        srt_lines.append(f"{i}\n{fmt_time(start)} --> {fmt_time(end)}\n{text}\n")
        t = end
        print("seg", i, "slide", n, f"{dur:.1f}s", "total", f"{t:.1f}s")
    list_file = TMP / "concat.txt"
    list_file.write_text("\n".join(entries) + "\n", encoding="utf-8")
    out = OUT / "Steam独立游戏定价与发行决策_VideoAbstract.mp4"
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(list_file), "-c", "copy", "-movflags", "+faststart", str(out)], check=True)
    srt = OUT / "Steam独立游戏定价与发行决策_VideoAbstract.srt"
    srt.write_text("\n".join(srt_lines), encoding="utf-8")
    # narration script
    lines = ["# Video Abstract 旁白稿", "",
             f"视频时长约 {t/60:.1f} 分钟；旁白：Microsoft Huihui（zh-CN）。", ""]
    for i, ((n, text), _) in enumerate(zip(NARRATION, srt_lines), 1):
        lines += [f"## 镜头 {i:02d} · 幻灯片 {n}", "", text, ""]
    (OUT / "VideoAbstract_旁白稿.md").write_text("\n".join(lines), encoding="utf-8")
    shutil.copy(TMP / f"slide_{NARRATION[0][0]:02d}.png", OUT / "video_poster.png")
    print("FINAL", out, round(ffprobe_duration(out), 2), out.stat().st_size)
    return t


def fmt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


if __name__ == "__main__":
    render_slides()
    synthesize()
    total = build_video()
    if total >= 300:
        print("WARNING: video is >= 5 minutes:", total)
        sys.exit(2)
