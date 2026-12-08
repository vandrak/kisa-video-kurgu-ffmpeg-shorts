#!/usr/bin/env python3
"""Vertical short-video assembly with ffmpeg: background, voice, captions, hook, music. No GPU needed."""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

WIDTH, HEIGHT = 1080, 1920
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{font},90,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,5,0,2,{left},{right},{bottom},1
Style: Hook,{font},72,&H00FFFFFF,&H00FFFFFF,&HFF000000,&H60000000,-1,0,0,0,100,100,0,0,4,0,18,8,{left},{right},220,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def chunk_script(text, max_words=4):
    """Split into captions of at most max_words, never across sentence or clause punctuation."""
    chunks = []
    for clause in re.split(r"(?<=[.!?…,;:])\s+|\n+", text.strip()):
        words = clause.split()
        if not words:
            continue
        count = -(-len(words) // max_words)
        size, extra = divmod(len(words), count)
        start = 0
        for index in range(count):
            end = start + size + (index < extra)
            chunks.append(" ".join(words[start:end]))
            start = end
    return chunks


def timings(chunks, duration):
    """Share the voice duration in proportion to caption length."""
    total = sum(len(chunk) for chunk in chunks)
    result, elapsed = [], 0
    for chunk in chunks:
        start = duration * elapsed / total
        elapsed += len(chunk)
        result.append((start, duration * elapsed / total, chunk))
    return result


def parse_srt(text, duration):
    """Return (start, end, text) captions from SRT, clipped to the voice duration."""
    stamp = r"(\d+):(\d\d):(\d\d)[,.](\d{1,3})"
    captions = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = block.split("\n")
        for index, line in enumerate(lines):
            match = re.match(rf"\s*{stamp}\s*-->\s*{stamp}", line)
            if not match:
                continue
            parts = match.groups()
            start, end = (int(h) * 3600 + int(m) * 60 + int(s) + int(f.ljust(3, "0")) / 1000
                          for h, m, s, f in (parts[:4], parts[4:]))
            body = " ".join(" ".join(lines[index + 1:]).split())
            if end <= start:
                raise ValueError(f"SRT cue ends before it starts: {line.strip()}")
            if body and start < duration:
                captions.append((start, min(end, duration), re.sub(r"</?[a-zA-Z][^>]*>", "", body)))
            break
    if not captions:
        raise ValueError("no usable SRT cues")
    return captions


def ass_time(seconds):
    centis = round(seconds * 100)
    return f"{centis // 360000}:{centis // 6000 % 60:02}:{centis // 100 % 60:02}.{centis % 100:02}"


def ass_text(text):
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def build_ass(captions, hook, duration, font):
    document = ASS_HEADER.format(w=WIDTH, h=HEIGHT, font=font, left=60,
                                 right=int(WIDTH * 0.15), bottom=int(HEIGHT * 0.20))
    events = [(start, end, "Caption", text) for start, end, text in captions]
    if hook:
        events.append((0, min(3.0, duration), "Hook", hook))
    for start, end, style, text in events:
        document += f"Dialogue: 0,{ass_time(start)},{ass_time(end)},{style},,0,0,0,,{ass_text(text)}\n"
    return document


def ffmpeg_command(background, voice, music, out, duration, music_db):
    loop = ["-loop", "1"] if background.suffix.lower() in IMAGE_SUFFIXES else ["-stream_loop", "-1"]
    command = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
               *loop, "-i", str(background), "-i", str(voice)]
    graph = (f"[0:v]scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,"
             f"crop={WIDTH}:{HEIGHT},fps=30,ass=captions.ass,format=yuv420p[v];")
    loudness = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]"
    if music:
        command += ["-stream_loop", "-1", "-i", str(music)]
        graph += (f"[2:a]volume={music_db}dB[bed];"
                  f"[1:a][bed]amix=inputs=2:duration=first:normalize=0,{loudness}")
    else:
        graph += f"[1:a]{loudness}"
    return command + ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", f"{duration:.3f}",
                      "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
                      "-movflags", "+faststart", str(out)]


def media_duration(path):
    command = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]
    return float(subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip())


def render(args):
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise RuntimeError(f"{tool} not found on PATH")
    background, voice = (Path(p).resolve() for p in (args.background, args.voice))
    source = Path(args.srt or args.script).resolve()
    music = Path(args.music).resolve() if args.music else None
    out = Path(args.out).resolve()
    for path in filter(None, (background, voice, source, music)):
        if not path.is_file():
            raise RuntimeError(f"missing input: {path}")
    summary, checklist_file = out.with_suffix(".json"), out.with_suffix(".qa.md")
    stills = [out.with_name(f"{out.stem}.qa{index}.jpg") for index in (1, 2, 3)]
    for target in (out, summary, checklist_file, *stills):
        if target in (background, voice, source, music):
            raise RuntimeError(f"output must differ from inputs: {target}")
        if target.exists() and not args.overwrite:
            raise RuntimeError(f"output exists, pass --overwrite: {target}")
    duration = media_duration(voice)
    text = source.read_text(encoding="utf-8-sig")
    if args.srt:
        cues = parse_srt(text, duration)
    else:
        chunks = chunk_script(text, args.max_words)
        if not chunks:
            raise RuntimeError("script is empty")
        cues = timings(chunks, duration)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as work:
        # ffmpeg runs inside the work folder so the ass filter needs no path escaping.
        captions = build_ass(cues, args.hook, duration, args.font)
        Path(work, "captions.ass").write_text(captions, encoding="utf-8")
        subprocess.run(ffmpeg_command(background, voice, music, out, duration, args.music_db),
                       cwd=work, check=True)
    metadata = {"video": out.name, "duration_s": round(media_duration(out), 2), "captions": len(cues),
                "hook": args.hook, "music": bool(music), "timing": "srt" if args.srt else "estimated"}
    summary.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    frames = []
    for index, (frame, position) in enumerate(zip(stills, (0.1, 0.5, 0.9)), 1):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{duration * position:.3f}",
                        "-i", str(out), "-frames:v", "1", "-q:v", "6", "-update", "1", str(frame)], check=True)
        frames.append(f"![frame {index}](<{frame.name}>)")
    checklist = ["Captions match the voice", "Text stays inside the safe zone", "No watermark or burned-in text",
                 "Hook is readable in the first 2 seconds", "You have rights to footage, voice and music"]
    report = [f"# QA: {out.name}", "", *(f"- [ ] {item}" for item in checklist), "", *frames, ""]
    checklist_file.write_text("\n".join(report), encoding="utf-8")
    print(out)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--background", required=True, help="video or still image")
    parser.add_argument("--voice", required=True, help="narration audio; sets the length")
    text = parser.add_mutually_exclusive_group(required=True)
    text.add_argument("--script", help="UTF-8 text that the voice reads; timing is estimated")
    text.add_argument("--srt", help="subtitle file with measured timing, e.g. from a transcription tool")
    parser.add_argument("--out", required=True, help="output .mp4")
    parser.add_argument("--hook", default="", help="headline shown for the first 3 seconds")
    parser.add_argument("--music", help="background music, looped")
    parser.add_argument("--music-db", type=float, default=-22.0)
    parser.add_argument("--font", default="Arial")
    parser.add_argument("--max-words", type=int, default=4)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    if args.max_words < 1:
        parser.error("--max-words must be at least 1")
    if Path(args.out).suffix.lower() != ".mp4":
        parser.error("--out must end in .mp4")
    if "," in args.font:
        parser.error("--font cannot contain a comma")
    try:
        render(args)
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
