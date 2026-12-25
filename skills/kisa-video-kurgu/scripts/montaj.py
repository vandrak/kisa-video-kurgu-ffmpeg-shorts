#!/usr/bin/env python3
"""Vertical short-video assembly with ffmpeg: background, voice, captions, hook, music. No GPU needed."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import math
__version__ = "1.1.0"

# ASS script resolution. libass scales captions to the real video size, so this stays 1080x1920.
WIDTH, HEIGHT = 1080, 1920
SKILL_DIR = Path(__file__).resolve().parents[1]
SIZES = {"1080x1920": (1080, 1920), "720x1280": (720, 1280)}
DEFAULT_SIZE = "1080x1920"
BS = chr(92)
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
FITS = ("cover", "blur")
HIGHLIGHTS = {"yellow": "FFD400", "green": "3DDC84", "cyan": "22D3EE", "orange": "FF8A00", "pink": "FF4FA3"}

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


def parse_words(data):
    """[(word, start, end)] from Whisper ({"segments": [{"words": [...]}]}) or a flat word list."""
    if isinstance(data, dict):
        segments = data.get("segments")
        if not isinstance(segments, list):
            raise ValueError('words JSON object needs a "segments" list')
        raw = []
        for segment in segments:
            if not isinstance(segment, dict):
                raise ValueError("each segment must be an object")
            words = segment.get("words")
            if words is None:
                continue
            if not isinstance(words, list):
                raise ValueError('"words" in a segment must be a list')
            raw.extend(words)
    elif isinstance(data, list):
        raw = data
    else:
        raise ValueError("words JSON must be a list or an object with segments")
    result = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError(f"word entry must be an object, got {item!r}")
        text = item.get("word", item.get("text"))
        start, end = item.get("start"), item.get("end")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"word entry needs a non-empty 'word': {item!r}")
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in (start, end)):
            raise ValueError(f"word entry needs numeric 'start' and 'end': {item!r}")
        if not (math.isfinite(start) and math.isfinite(end) and end >= start):  # NaN also fails this test
            raise ValueError(f"word ends before it starts: {item!r}")
        result.append((text.strip(), float(start), float(end)))
    if not result:
        raise ValueError("no timed words found")
    return result


def load_words(path):
    """Read a Whisper or flat word-timing JSON file (UTF-8, optional BOM)."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"{path}: {error}") from None
    return parse_words(data)


def words_to_captions(words, max_words=4, duration=None):
    """Group timed words into captions of at most max_words, breaking at clause punctuation.
    Each caption is (start, end, text, spans) with spans [(word_start, word_end, word)]."""
    captions, current = [], []

    def flush():
        if not current:
            return
        start, end = current[0][1], current[-1][2]
        if duration is not None:
            start, end = min(start, duration), min(end, duration)
        if end > start:
            text = " ".join(word for word, _low, _high in current)
            spans = [(low, min(high, duration) if duration is not None else high, word)
                     for word, low, high in current]
            captions.append((start, end, text, spans))
        current.clear()

    for word, start, end in words:
        if duration is not None and start >= duration:
            break
        current.append((word, start, end))
        if len(current) >= max_words or re.search(r"[.!?…,;:]$", word.rstrip("\"'»”’)]}")):
            flush()
    flush()
    return captions


def ass_time(seconds):
    centis = round(seconds * 100)
    return f"{centis // 360000}:{centis // 6000 % 60:02}:{centis // 100 % 60:02}.{centis % 100:02}"


def ass_text(text):
    return text.replace(BS, "/").replace("{", "(").replace("}", ")").replace("\n", "\\N")


def ass_color(value):
    """A highlight colour as an ASS override value: a name from HIGHLIGHTS or #RRGGBB. ASS wants BGR."""
    text = str(value).strip().lower()
    text = HIGHLIGHTS.get(text, text.lstrip("#")).lower()
    if not re.fullmatch(r"[0-9a-f]{6}", text):
        raise ValueError(f"colour must be #RRGGBB or one of {', '.join(sorted(HIGHLIGHTS))} (got {value!r})")
    return f"&H{text[4:6]}{text[2:4]}{text[0:2]}&".upper()


def word_spans(start, end, text):
    """Split one caption's time into one slot per word, in proportion to word length (the voice is not measured)."""
    words = text.split()
    if not words:
        return []
    weights = [len(word) + 1 for word in words]
    total, spans, elapsed = sum(weights), [], 0
    for word, weight in zip(words, weights):
        spans.append((start + (end - start) * elapsed / total, start + (end - start) * (elapsed + weight) / total, word))
        elapsed += weight
    return spans


def build_ass(captions, hook, duration, font, highlight=None):
    document = ASS_HEADER.format(w=WIDTH, h=HEIGHT, font=font, left=60,
                                 right=int(WIDTH * 0.15), bottom=int(HEIGHT * 0.20))
    color = ass_color(highlight) if highlight else None
    events = []
    for caption in captions:
        start, end, text = caption[:3]
        spans = (caption[3] if len(caption) > 3 else word_spans(start, end, text)) if color else []
        if len(spans) < 2:  # one word, or highlight off: the caption stays still
            events.append((start, end, "Caption", ass_text(text)))
            continue
        for index, (low, high, _word) in enumerate(spans):  # same text each time, one word tinted
            line = " ".join((f"{{\\c{color}}}{ass_text(w)}{{\\c}}" if i == index else ass_text(w))
                            for i, (_a, _b, w) in enumerate(spans))
            events.append((low, end if index == len(spans) - 1 else high, "Caption", line))
    if hook:
        events.append((0, min(3.0, duration), "Hook", ass_text(hook)))
    for start, end, style, text in events:
        document += f"Dialogue: 0,{ass_time(start)},{ass_time(end)},{style},,0,0,0,,{text}\n"
    return document


def load_corrections(path):
    """Read a corrections file: {"replace": {"wrong spelling": "Right Spelling"}} (keys matched without case)."""
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    mapping = data.get("replace") if isinstance(data, dict) else None
    if not isinstance(mapping, dict) or not all(isinstance(k, str) and isinstance(v, str) and k.strip()
                                                for k, v in mapping.items()):
        raise ValueError(f"{path}: needs an object {{\"replace\": {{\"wrong\": \"right\"}}}}")
    return mapping


def apply_corrections(text, mapping):
    """Replace whole words or phrases, longest key first, ignoring case. Fixes ASR/brand spellings."""
    for wrong in sorted(mapping, key=len, reverse=True):
        pattern = re.compile(r"(?<!\w)" + re.escape(wrong.strip()) + r"(?!\w)", re.IGNORECASE)
        text = pattern.sub(lambda _match, right=mapping[wrong]: right, text)
    return text


def load_preset(name):
    """A preset is a JSON file with size, music_db, max_words. `name` is a file path or a bundled preset name."""
    path = Path(name)
    if not path.is_file():
        path = SKILL_DIR / "presets" / f"{name}.json"
    if not path.is_file():
        known = ", ".join(sorted(p.stem for p in (SKILL_DIR / "presets").glob("*.json")))
        raise ValueError(f"unknown preset {name!r} (bundled: {known or 'none'})")
    preset = json.loads(path.read_text(encoding="utf-8-sig"))
    if preset.get("size", DEFAULT_SIZE) not in SIZES:
        raise ValueError(f"{path}: size must be one of {', '.join(sorted(SIZES))}")
    return preset


def escape_filter_path(path, platform=None):
    """Escape a file path for an ffmpeg filter argument (ass=...), two levels as ffmpeg documents:
    option level (backslash, quote, colon) then filtergraph level (backslash, quote, brackets, comma, semicolon).
    Pure function: `platform` ("win32", "linux", "darwin") only decides whether backslashes are separators."""
    text = str(path)
    if (platform or sys.platform).startswith(("win", "cygwin", "msys")):
        text = text.replace(BS, "/")
    for special in (BS, "'", ":"):  # option level
        text = text.replace(special, BS + special)
    for special in (BS, "'", "[", "]", ",", ";"):  # filtergraph level
        text = text.replace(special, BS + special)
    return text


def find_tool(name, environ=None, which=shutil.which):
    """Resolve ffmpeg/ffprobe: env FFMPEG/FFPROBE (a file path) wins, else PATH. No hard-coded locations."""
    override = (os.environ if environ is None else environ).get(name.upper())
    if override:
        resolved = which(override) or (override if os.path.isfile(override) else None)
        if not resolved:
            raise RuntimeError(f"{name.upper()} points to {override!r}, which is not an executable file")
        return resolved
    resolved = which(name)
    if not resolved:
        raise RuntimeError(f"{name} not found on PATH (install it, or set the {name.upper()} environment variable)")
    return resolved


def has_filter(filters_output, name):
    """True when `ffmpeg -filters` output lists the filter (the ass filter needs libass)."""
    return any(len(parts) > 1 and parts[1] == name for parts in (line.split() for line in filters_output.splitlines()))


def frame_filter(width, height, fit="cover", focus=(0.5, 0.5)):
    """Filter chain that turns any background into a width x height frame, ending in the label [base].
    cover: fill the frame and crop the overflow; `focus` (0..1, 0.5 = centre) picks which part of a wide
    or tall source survives. blur: show the whole picture over a blurred, zoomed copy of itself."""
    fx, fy = focus
    if fit == "blur":
        return (f"[0:v]split[bgsrc][fgsrc];"
                f"[bgsrc]scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
                f"boxblur=30:3[bgblur];"
                f"[fgsrc]scale={width}:{height}:force_original_aspect_ratio=decrease[fgfit];"
                f"[bgblur][fgfit]overlay=(W-w)/2:(H-h)/2[base];")
    cropped = f"crop={width}:{height}"
    if (fx, fy) != (0.5, 0.5):
        cropped += f":(iw-{width})*{fx:.3f}:(ih-{height})*{fy:.3f}"
    return f"[0:v]scale={width}:{height}:force_original_aspect_ratio=increase,{cropped}[base];"


_FILTERS_CACHE = {}
_FILTERS_LOCK = threading.Lock()


def ffmpeg_filters(ffmpeg):
    """`ffmpeg -filters` output, cached per binary for the life of the process so batch jobs reuse it."""
    with _FILTERS_LOCK:
        if ffmpeg not in _FILTERS_CACHE:
            done = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True)
            _FILTERS_CACHE[ffmpeg] = done.stdout or ""
        return _FILTERS_CACHE[ffmpeg]


def ffmpeg_command(background, voice, music, out, duration, music_db, ass_path, size=DEFAULT_SIZE,
                   platform=None, ffmpeg="ffmpeg", fit="cover", focus=(0.5, 0.5), duck=False):
    width, height = SIZES[size]
    loop = ["-loop", "1"] if background.suffix.lower() in IMAGE_SUFFIXES else ["-stream_loop", "-1"]
    command = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
               *loop, "-i", str(background), "-i", str(voice)]
    graph = (frame_filter(width, height, fit, focus) +
             f"[base]fps=30,ass={escape_filter_path(ass_path, platform)},format=yuv420p[v];")
    loudness = "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]"
    if music:
        command += ["-stream_loop", "-1", "-i", str(music)]
        if duck:
            graph += (f"[2:a]volume={music_db}dB[bed];"
                      f"[1:a]asplit=2[voice][side];"
                      f"[bed][side]sidechaincompress=threshold=0.03:ratio=6:attack=25:release=350[duck];"
                      f"[voice][duck]amix=inputs=2:duration=first:normalize=0,{loudness}")
        else:
            graph += (f"[2:a]volume={music_db}dB[bed];"
                      f"[1:a][bed]amix=inputs=2:duration=first:normalize=0,{loudness}")
    else:
        graph += f"[1:a]{loudness}"
    return command + ["-filter_complex", graph, "-map", "[v]", "-map", "[a]", "-t", f"{duration:.3f}",
                      "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-c:a", "aac", "-b:a", "192k",
                      "-movflags", "+faststart", str(out)]


def parse_duration(text):
    try:
        value = float(str(text).strip())
    except ValueError:
        raise ValueError(f"cannot read a duration (got {str(text).strip()!r}); is it a valid audio/video file?") from None
    if not value > 0 or value == float("inf"):
        raise ValueError(f"duration must be positive, got {value}")
    return value


def media_duration(path, ffprobe="ffprobe"):
    command = [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode:
        raise ValueError(f"ffprobe could not read {path}: {done.stderr.strip()}")
    return parse_duration(done.stdout)


def probe_streams(path, ffprobe="ffprobe"):
    command = [ffprobe, "-v", "error", "-show_entries",
               "stream=codec_type,codec_name,width,height,pix_fmt,channels,duration:format=duration",
               "-of", "json", str(path)]
    done = subprocess.run(command, capture_output=True, text=True)
    if done.returncode:
        raise ValueError(f"ffprobe could not read {path}: {done.stderr.strip()}")
    return json.loads(done.stdout or "{}")


def qa_gate(info, size, duration, captions, tolerance=0.3):
    """Judge an ffprobe result. Returns [(ok, label, detail)]; the caller turns any failure into exit code 3."""
    width, height = SIZES[size]
    streams = info.get("streams", [])
    video = [s for s in streams if s.get("codec_type") == "video"]
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    checks = []
    v = video[0] if video else {}
    checks.append((bool(video) and (v.get("width"), v.get("height")) == (width, height), "resolution",
                   f"{v.get('width')}x{v.get('height')} (want {width}x{height})" if video else "no video stream"))
    checks.append((bool(video) and v.get("codec_name") == "h264" and v.get("pix_fmt") == "yuv420p", "video codec",
                   f"{v.get('codec_name')} {v.get('pix_fmt')} (want h264 yuv420p)"))
    a = audio[0] if audio else {}
    checks.append((bool(audio) and int(a.get("channels") or 0) >= 1, "audio stream",
                   f"{a.get('codec_name')} x{a.get('channels')}" if audio else "no audio stream"))
    try:
        total = float(info.get("format", {}).get("duration"))
    except (TypeError, ValueError):
        total = None
    checks.append((total is not None and abs(total - duration) <= tolerance, "duration",
                   f"{total} s (voice {duration:.2f} s, tolerance {tolerance} s)"))
    spans = []
    for stream in (v, a):
        try:
            spans.append(float(stream.get("duration")))
        except (TypeError, ValueError):
            pass
    checks.append((len(spans) < 2 or abs(spans[0] - spans[1]) <= tolerance, "audio/video length",
                   " vs ".join(f"{x:.2f} s" for x in spans) or "stream durations unavailable"))
    checks.append((captions > 0, "captions burned in", f"{captions} cues (no separate subtitle stream by design)"))
    return checks


def render(args):
    ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
    filters = ffmpeg_filters(ffmpeg)
    if not has_filter(filters, "ass"):
        raise RuntimeError("this ffmpeg has no 'ass' filter (built without libass). Install a full build: "
                           "apt install ffmpeg libass9 | brew install ffmpeg | winget install Gyan.FFmpeg")
    background, voice = (Path(p).resolve() for p in (args.background, args.voice))
    source = Path(args.srt or args.script or args.words_json).resolve()
    music = Path(args.music).resolve() if args.music else None
    words_file = Path(args.words_json).resolve() if args.words_json else None
    out = Path(args.out).resolve()
    for path in filter(None, (background, voice, source, music, words_file)):
        if not path.is_file():
            raise RuntimeError(f"missing input: {path}")
    summary, checklist_file = out.with_suffix(".json"), out.with_suffix(".qa.md")
    stills = [out.with_name(f"{out.stem}.qa{index}.jpg") for index in (1, 2, 3)]
    cover = out.with_name(f"{out.stem}.cover.jpg") if args.cover else None
    for target in (out, summary, checklist_file, *stills, *filter(None, [cover])):
        if target in (background, voice, source, music, words_file):
            raise RuntimeError(f"output must differ from inputs: {target}")
        if target.exists() and not args.overwrite:
            raise RuntimeError(f"output exists, pass --overwrite: {target}")
    duration = media_duration(voice, ffprobe)
    fixes = load_corrections(args.corrections) if args.corrections else None
    if words_file:
        words = load_words(words_file)
        if fixes:
            words = [(apply_corrections(word, fixes), start, end) for word, start, end in words]
            args.hook = apply_corrections(args.hook, fixes)
        cues = words_to_captions(words, args.max_words, duration)
        if not cues:
            raise RuntimeError("words JSON has no words inside the voice duration")
    else:
        text = source.read_text(encoding="utf-8-sig")
        if fixes:
            text, args.hook = apply_corrections(text, fixes), apply_corrections(args.hook, fixes)
        if args.srt:
            cues = parse_srt(text, duration)
        else:
            chunks = chunk_script(text, args.max_words)
            if not chunks:
                raise RuntimeError("script is empty")
            cues = timings(chunks, duration)
    timing = "srt" if args.srt else ("words_json" if words_file else "estimated")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".montaj-") as work:  # path goes through escape_filter_path
        ass_file = Path(work, "captions.ass").resolve()
        ass_file.write_text(build_ass(cues, args.hook, duration, args.font, args.highlight), encoding="utf-8")
        done = subprocess.run(ffmpeg_command(background, voice, music, out, duration, args.music_db, ass_file,
                                             args.size, ffmpeg=ffmpeg, fit=args.fit,
                                             focus=(args.focus_x, args.focus_y), duck=args.duck),
                              stderr=subprocess.PIPE, text=True,
                              encoding="utf-8", errors="replace")
        if done.returncode:
            raise RuntimeError(f"ffmpeg failed ({done.returncode}): {done.stderr.strip()[-600:]}")
    checks = qa_gate(probe_streams(out, ffprobe), args.size, duration, len(cues))
    metadata = {"video": out.name, "duration_s": round(media_duration(out, ffprobe), 2), "captions": len(cues),
                "size": args.size, "hook": args.hook, "music": bool(music), "duck": bool(args.duck and music),
                "fit": args.fit, "highlight": args.highlight, "cover": cover.name if cover else None,
                "timing": timing,
                "qa_gate": [{"check": label, "ok": ok, "detail": detail} for ok, label, detail in checks]}
    summary.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    frames = []
    for index, (frame, position) in enumerate(zip(stills, (0.1, 0.5, 0.9)), 1):
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-ss", f"{duration * position:.3f}",
                        "-i", str(out), "-frames:v", "1", "-q:v", "6", "-update", "1", str(frame)], check=True)
        frames.append(f"![frame {index}](<{frame.name}>)")
    if cover:  # the hook is on screen for the first 3 seconds, so a frame from inside that window works as a thumbnail
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-ss", f"{min(1.0, duration / 2):.3f}", "-i", str(out),
                        "-frames:v", "1", "-q:v", "3", "-update", "1", str(cover)], check=True)
    checklist = ["Captions match the voice", "Text stays inside the safe zone", "No watermark or burned-in text",
                 "Hook is readable in the first 2 seconds", "You have rights to footage, voice and music"]
    gate = [f"- [{'x' if ok else ' '}] gate {label}: {detail}" for ok, label, detail in checks]
    report = [f"# QA: {out.name}", "", "## Automatic gate", *gate, "", "## Manual",
              *(f"- [ ] {item}" for item in checklist), "", *frames, ""]
    checklist_file.write_text("\n".join(report), encoding="utf-8")
    print(out)
    failed = [f"{label}: {detail}" for ok, label, detail in checks if not ok]
    if failed:
        raise QaFailed("QA gate failed: " + "; ".join(failed))


class QaFailed(Exception):
    """The video was rendered but did not pass the output QA gate (exit code 3)."""


def qa_command(argv):
    parser = argparse.ArgumentParser(prog="montaj.py qa", description="QA gate for an existing video")
    parser.add_argument("video")
    parser.add_argument("--size", choices=sorted(SIZES), default=DEFAULT_SIZE)
    parser.add_argument("--duration", type=float, required=True, help="expected length in seconds (the voice)")
    parser.add_argument("--captions", type=int, default=1, help="number of burned-in cues (0 fails the gate)")
    parser.add_argument("--tolerance", type=float, default=0.3)
    args = parser.parse_args(argv)
    try:
        checks = qa_gate(probe_streams(args.video, find_tool("ffprobe")), args.size, args.duration,
                         args.captions, args.tolerance)
    except (RuntimeError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    for ok, label, detail in checks:
        print(f"{'OK  ' if ok else 'FAIL'} {label}: {detail}")
    return 0 if all(ok for ok, _, _ in checks) else 3


JOB_PATH_KEYS = {"background", "voice", "script", "srt", "words_json", "out", "music", "corrections", "preset"}


def job_to_argv(job, base, defaults=None, overwrite=False):
    """Turn one batch job (a dict of long option names, dashes written as underscores) into an argv list.
    Relative file names are taken relative to the folder of the jobs file."""
    merged = {**(defaults or {}), **job}
    argv = []
    for key, value in merged.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", str(key)):
            raise ValueError(f"bad option name {key!r}")
        flag = "--" + key.replace("_", "-")
        if value is True:
            argv.append(flag)
        elif value is False or value is None:
            continue
        else:
            text = str(value)
            if key in JOB_PATH_KEYS and not os.path.isabs(text) and not (key == "preset" and "/" not in text
                                                                         and not text.endswith(".json")):
                text = str(Path(base) / text)
            argv += [flag, text]
    if overwrite and "--overwrite" not in argv:
        argv.append("--overwrite")
    return argv


def batch_command(argv):
    parser = argparse.ArgumentParser(prog="montaj.py batch", description="Render many videos from one JSON file")
    parser.add_argument("jobs", help='JSON: {"defaults": {...}, "jobs": [{"background": ..., "voice": ..., ...}]}')
    parser.add_argument("--overwrite", action="store_true", help="overwrite existing outputs in every job")
    parser.add_argument("--workers", type=int, default=1, help="render this many videos in parallel (default 1)")
    args = parser.parse_args(argv)
    if args.workers < 1:
        parser.error("--workers must be at least 1")
    try:
        path = Path(args.jobs).resolve()
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        jobs = data if isinstance(data, list) else data.get("jobs")
        defaults = {} if isinstance(data, list) else data.get("defaults", {})
        if not isinstance(jobs, list) or not jobs or not all(isinstance(j, dict) for j in jobs):
            raise ValueError("needs a non-empty list of job objects (a bare list, or under the key \"jobs\")")
        if not isinstance(defaults, dict):
            raise ValueError("\"defaults\" must be an object")
    except (OSError, ValueError) as error:
        print(f"error: {args.jobs}: {error}", file=sys.stderr)
        return 1

    def run_job(number, job):
        label = f"job {number}/{len(jobs)} ({job.get('out', '?')})"
        try:
            code = main(job_to_argv(job, path.parent, defaults, args.overwrite))
        except (ValueError, SystemExit) as error:  # argparse exits with 2 on bad options
            code = error.code if isinstance(error, SystemExit) else 1
            if isinstance(error, ValueError):
                print(f"error: {error}", file=sys.stderr)
        return code, label

    pairs = list(enumerate(jobs, 1))
    if args.workers == 1 or len(jobs) == 1:
        results = [run_job(number, job) for number, job in pairs]
    else:
        with ThreadPoolExecutor(max_workers=min(args.workers, len(jobs))) as pool:
            futures = [pool.submit(run_job, number, job) for number, job in pairs]
            results = [future.result() for future in futures]
    codes = []
    for code, label in results:
        codes.append(code)
        print(f"{'OK  ' if code == 0 else 'FAIL'} {label}" + ("" if code == 0 else f" exit {code}"))
    bad = [c for c in codes if c]
    print(f"{len(codes) - len(bad)} of {len(codes)} videos rendered cleanly")
    return 0 if not bad else (3 if all(c == 3 for c in bad) else 1)


_IO_LOCK = threading.Lock()


def main(argv=None):
    with _IO_LOCK:
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv and argv[0] == "qa":
        return qa_command(argv[1:])
    if argv and argv[0] == "batch":
        return batch_command(argv[1:])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=f"montaj {__version__}")
    parser.add_argument("--background", required=True, help="video or still image")
    parser.add_argument("--voice", required=True, help="narration audio; sets the length")
    text = parser.add_mutually_exclusive_group(required=True)
    text.add_argument("--script", help="UTF-8 text that the voice reads; timing is estimated")
    text.add_argument("--srt", help="subtitle file with measured timing, e.g. from a transcription tool")
    text.add_argument("--words-json", help="Whisper word timestamps JSON or a flat [{word,start,end}] list")
    parser.add_argument("--out", required=True, help="output .mp4")
    parser.add_argument("--hook", default="", help="headline shown for the first 3 seconds")
    parser.add_argument("--music", help="background music, looped")
    parser.add_argument("--duck", action="store_true",
                        help="duck the music under the voice with sidechaincompress when --music is given")
    parser.add_argument("--music-db", type=float, help="music level in dB (default -22)")
    parser.add_argument("--size", choices=sorted(SIZES),
                        help=f"output size; 720x1280 renders faster and smaller (default {DEFAULT_SIZE})")
    parser.add_argument("--preset", help="bundled preset name or JSON file: size, music_db, max_words")
    parser.add_argument("--corrections", help='JSON {"replace": {"wrong": "Right"}} applied to captions and hook')
    parser.add_argument("--fit", choices=FITS, help="cover: fill the frame and crop (default); "
                        "blur: keep the whole picture over a blurred copy, good for landscape clips")
    parser.add_argument("--focus-x", type=float, default=0.5, help="cover crop position, 0 left .. 1 right (default 0.5)")
    parser.add_argument("--focus-y", type=float, default=0.5, help="cover crop position, 0 top .. 1 bottom (default 0.5)")
    parser.add_argument("--highlight", help="tint the word being spoken: yellow|green|cyan|orange|pink or #RRGGBB "
                        "(word timing comes from --words-json when given, estimated inside each caption otherwise)")
    parser.add_argument("--cover", action="store_true", help="also write <out>.cover.jpg, a thumbnail frame with the hook")
    parser.add_argument("--font", default="Arial")
    parser.add_argument("--max-words", type=int, help="words per caption (default 4)")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    try:
        preset = load_preset(args.preset) if args.preset else {}
    except (ValueError, OSError) as error:
        parser.error(str(error))
    for field, fallback in (("size", DEFAULT_SIZE), ("music_db", -22.0), ("max_words", 4), ("fit", "cover")):
        if getattr(args, field) is None:  # an explicit flag beats the preset, the preset beats the default
            setattr(args, field, preset.get(field, fallback))
    if args.max_words < 1:
        parser.error("--max-words must be at least 1")
    if args.fit not in FITS:
        parser.error(f"fit must be one of {', '.join(FITS)}")
    if not (0 <= args.focus_x <= 1 and 0 <= args.focus_y <= 1):
        parser.error("--focus-x and --focus-y must be between 0 and 1")
    if args.highlight:
        try:
            ass_color(args.highlight)
        except ValueError as error:
            parser.error(str(error))
    if Path(args.out).suffix.lower() != ".mp4":
        parser.error("--out must end in .mp4")
    if "," in args.font:
        parser.error("--font cannot contain a comma")
    try:
        render(args)
    except QaFailed as error:
        print(f"error: {error}", file=sys.stderr)
        return 3
    except (RuntimeError, OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
