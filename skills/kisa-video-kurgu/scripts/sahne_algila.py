#!/usr/bin/env python3
"""List the scene cuts of a video with ffmpeg's scene score, so you can pick a background without watching it all.

    python sahne_algila.py clip.mp4 [--threshold 0.3] [--json]

Prints each cut time, the length of every shot and the longest shot. A background with a very short longest
shot jumps around under the captions; montaj.py loops its background, so a long single shot is the safe choice.
Standard library + ffmpeg/ffprobe on PATH (or the FFMPEG / FFPROBE environment variables).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys


def parse_cuts(log):
    """Cut times (seconds, ascending, no duplicates) from `showinfo` lines of the selected frames."""
    times = sorted({float(m.group(1)) for m in re.finditer(r"pts_time:\s*([0-9.]+)", log)})
    return [t for t in times if t > 0]


def shots(cuts, duration):
    """(start, end) of every shot between the cuts."""
    edges = [0.0, *[c for c in cuts if 0 < c < duration], duration]
    return [(a, b) for a, b in zip(edges, edges[1:]) if b > a]


def tool(name):
    path = shutil.which(os.environ.get(name.upper()) or name)
    if not path:
        raise RuntimeError(f"{name} not found on PATH (or set the {name.upper()} environment variable)")
    return path


def run(args):
    ffmpeg, ffprobe = tool("ffmpeg"), tool("ffprobe")
    if not os.path.isfile(args.video):
        raise RuntimeError(f"missing input: {args.video}")
    probe = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", args.video],
                           capture_output=True, text=True)
    try:
        duration = float(probe.stdout.strip())
    except ValueError:
        raise RuntimeError(f"cannot read the duration of {args.video}") from None
    log = subprocess.run([ffmpeg, "-hide_banner", "-nostats", "-i", args.video, "-an", "-vf",
                          f"select='gt(scene,{args.threshold})',showinfo", "-f", "null", "-"],
                         capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    cuts = parse_cuts(log)
    parts = shots(cuts, duration)
    longest = max(parts, key=lambda p: p[1] - p[0])
    report = {"duration_s": round(duration, 2), "threshold": args.threshold, "cuts_s": [round(c, 2) for c in cuts],
              "shots": [{"start_s": round(a, 2), "end_s": round(b, 2)} for a, b in parts],
              "longest_shot_s": round(longest[1] - longest[0], 2)}
    if args.json:
        print(json.dumps(report, indent=2))
        return
    print(f"{len(cuts)} cuts in {duration:.1f}s (threshold {args.threshold})")
    for a, b in parts:
        print(f"  shot {a:7.2f} - {b:7.2f}  ({b - a:.2f}s)")
    print(f"longest shot: {report['longest_shot_s']}s")


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("video")
    parser.add_argument("--threshold", type=float, default=0.3, help="scene score 0..1, lower finds more cuts")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args(argv)
    if not 0 < args.threshold < 1:
        parser.error("--threshold must be between 0 and 1")
    try:
        run(args)
    except (RuntimeError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
