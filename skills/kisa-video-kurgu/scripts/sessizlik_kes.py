#!/usr/bin/env python3
"""Cut long silences out of a voice recording (or any audio/video) with ffmpeg silencedetect.

Audio output, no fixed temp paths, validated input, pure planning functions. Standard library + ffmpeg.

    python sessizlik_kes.py voice.wav voice.cut.wav [--db -30] [--min 0.6] [--pad 0.12]

Run it BEFORE montaj.py and give montaj the trimmed file; with --srt, transcribe the trimmed file.
"""
import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def parse_silences(log):
    """(start, end) pairs from ffmpeg silencedetect output. A silence still open at EOF ends at None."""
    silences, start = [], None
    for line in log.splitlines():
        found = re.search(r"silence_start:\s*(-?[\d.]+)", line)
        if found:
            start = max(0.0, float(found.group(1)))
            continue
        found = re.search(r"silence_end:\s*(-?[\d.]+)", line)
        if found and start is not None:
            silences.append((start, float(found.group(1))))
            start = None
    if start is not None:
        silences.append((start, None))
    return silences


def keep_ranges(silences, duration, pad=0.12, min_keep=0.10):
    """The speech to keep: the complement of the silences, widened by `pad` and merged."""
    keeps, position = [], 0.0
    for start, end in silences:
        end = duration if end is None else min(end, duration)
        if start - position > 0.05:
            keeps.append([max(0.0, position - pad), min(duration, start + pad)])
        position = max(position, end)
    if duration - position > 0.05:
        keeps.append([max(0.0, position - pad), duration])
    merged = []
    for low, high in keeps:
        if merged and low <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], high)
        else:
            merged.append([low, high])
    return [(low, high) for low, high in merged if high - low > min_keep]


def build_graph(keeps):
    parts = [f"[0:a]atrim=start={low:.3f}:end={high:.3f},asetpts=PTS-STARTPTS[a{i}];"
             for i, (low, high) in enumerate(keeps)]
    labels = "".join(f"[a{i}]" for i in range(len(keeps)))
    return "".join(parts) + f"{labels}concat=n={len(keeps)}:v=0:a=1[a]"


def filter_file_flag(ffmpeg):
    """Flag that makes ffmpeg read a filtergraph from a file. FFmpeg 7+ replaced -filter_complex_script with -/filter_complex."""
    done = subprocess.run([ffmpeg, "-version"], capture_output=True, text=True, errors="replace")
    match = re.search(r"ffmpeg version n?(\d+)", done.stdout or "")
    if match:
        return "-/filter_complex" if int(match.group(1)) >= 7 else "-filter_complex_script"
    return "-/filter_complex" if "-/filter_complex" in (done.stdout or "") else "-filter_complex_script"


def filter_command(ffmpeg, source, out, graph_path, codec, flag=None):
    """ffmpeg argv that reads the filtergraph from a file, so its length never hits the command-line limit."""
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(source),
            flag or filter_file_flag(ffmpeg), str(graph_path), "-map", "[a]", *codec, str(out)]


def run(args):
    ffmpeg, ffprobe = (shutil.which(t) for t in ("ffmpeg", "ffprobe"))
    if not (ffmpeg and ffprobe):
        raise RuntimeError("ffmpeg and ffprobe must be on PATH")
    source, out = Path(args.input).resolve(), Path(args.output).resolve()
    if not source.is_file():
        raise RuntimeError(f"missing input: {source}")
    if source == out:
        raise RuntimeError("output must differ from input")
    if out.exists() and not args.overwrite:
        raise RuntimeError(f"output exists, pass --overwrite: {out}")
    done = subprocess.run([ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries", "format=duration",
                           "-of", "csv=p=0", str(source)], capture_output=True, text=True)
    try:
        duration = float(done.stdout.strip())
    except ValueError:
        raise RuntimeError(f"{source} has no readable audio stream") from None
    log = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(source), "-vn", "-af",
                          f"silencedetect=noise={args.db}dB:d={args.min}", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    silences = parse_silences(log)
    keeps = keep_ranges(silences, duration, args.pad)
    if not keeps:
        raise RuntimeError("everything counts as silence; raise --db (for example -40)")
    kept = sum(high - low for low, high in keeps)
    print(f"{len(silences)} silences, {len(keeps)} speech parts: {duration:.1f}s -> {kept:.1f}s")
    graph = build_graph(keeps)
    out.parent.mkdir(parents=True, exist_ok=True)
    codec = ["-c:a", "pcm_s16le"] if out.suffix.lower() == ".wav" else ["-c:a", "aac", "-b:a", "192k"]
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".sessizlik-") as work:
        graph_path = Path(work, "graph.txt").resolve()
        graph_path.write_text(graph, encoding="utf-8")
        done = subprocess.run(filter_command(ffmpeg, source, out, graph_path, codec),
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise RuntimeError(f"ffmpeg failed: {done.stderr.strip()[-500:]}")
    print(out)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("input")
    parser.add_argument("output", help=".wav or .m4a/.aac")
    parser.add_argument("--db", type=float, default=-30.0, help="silence threshold in dB (default -30)")
    parser.add_argument("--min", type=float, default=0.6, help="shortest silence to cut, seconds")
    parser.add_argument("--pad", type=float, default=0.12, help="speech kept around each cut, seconds")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    if args.min <= 0 or args.pad < 0:
        parser.error("--min must be positive and --pad cannot be negative")
    try:
        run(args)
    except (RuntimeError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
