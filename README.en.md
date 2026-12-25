<img src="docs/img/logo.svg" width="96" alt="kisa-video-kurgu logo">
![Python stdlib](https://img.shields.io/badge/python-3.9%20%2B%20stdlib-3776AB) ![FFmpeg](https://img.shields.io/badge/ffmpeg-CPU%20only-007808) [![Release](https://img.shields.io/github/v/release/vandrak/kisa-video-kurgu-ffmpeg-shorts)](https://github.com/vandrak/kisa-video-kurgu-ffmpeg-shorts/releases) ![License](https://img.shields.io/badge/license-MIT-green)

# kisa-video-kurgu: an agent skill that edits vertical shorts with ffmpeg

English · [Türkçe](README.md)

kisa-video-kurgu is an agent skill and Python command-line tool. From a background clip, a voice recording and a script it assembles a 9:16 short for YouTube Shorts, Instagram Reels or TikTok. It needs no GPU and runs locally on ffmpeg. The output has captions inside the platform safe zone, a headline for the first 3 seconds, optional music, -14 LUFS loudness and 3 QA frames. It does not generate voice or footage; it only combines files you give it.

![Input, prep, montaj.py and output steps](docs/img/overview.en.svg)

## What it does

- **Framing:** crops a landscape source around the centre (`--fit cover`), moves the crop with `--focus-x`, or shows the whole picture over a blurred copy of itself (`--fit blur`).
- **Word highlight:** `--highlight yellow` tints the word being spoken. Pass `--words-json words.json` (Whisper `segments[].words[]` or a flat `[{"word","start","end"}]` list) to use each word's real start and end time (`timing: "words_json"`); otherwise timing is estimated from letter counts inside each caption.
- **Music ducking:** `--duck` with `--music` uses ffmpeg `sidechaincompress` to lower the music automatically while the voice speaks.
- **Thumbnail:** `--cover` saves a frame that shows the hook as `.cover.jpg`.
- **Batch:** `montaj.py batch jobs.json [--workers N]` renders every job in a JSON file, sequentially or with N parallel workers, and caches `ffmpeg -filters` in-process. A failed job does not stop the others.
- **Silence cutting:** `sessizlik_kes.py` removes long pauses from the voice; the filtergraph is passed in a temporary file so hundreds of cuts stay clear of command-line limits.
- **Scene-cut listing:** `sahne_algila.py` prints the cut points and the longest shot of a background. The background loops, so one long shot is the safe choice.
- **Output gate:** ffprobe checks resolution, codec, audio stream and length. A failure gives exit code 3.
- **Corrections and presets:** a dictionary for brand names and speech-to-text slips, plus ready settings for 720p and 1080p.

![montaj.py terminal output](docs/img/demo.svg)

The output above is a real run on a made-up landscape clip and a sine-wave voice.

## Which agents can use it?

`SKILL.md` follows the open Agent Skills format. `kur.py` copies the skill into the folder of the tools below. The folder mapping was written from each tool's documentation and is checked by tests; running the skill inside those tools has not been tried.

| Tool | `--hedef` | User folder | Project folder |
|---|---|---|---|
| Claude Code | `claude` | `~/.claude/skills` | `.claude/skills` |
| Codex CLI | `codex` | `~/.agents/skills` | `.agents/skills` |
| Gemini CLI | `gemini` | `~/.gemini/skills` | `.gemini/skills` |
| OpenCode | `opencode` | `~/.config/opencode/skills` | `.opencode/skills` |
| Cursor | `cursor` | `~/.cursor/skills` | `.cursor/skills` |
| GitHub Copilot CLI | `copilot` | `~/.copilot/skills` | `.github/skills` |
| Antigravity | `antigravity` | `~/.gemini/config/skills` | `.agents/skills` |
| Shared folder | `agents` | `~/.agents/skills` | `.agents/skills` |

For agents that do not read skills, `AGENTS.md` summarises the same rules. The scripts are plain command-line programs and work without any agent.

## Install

You need Python 3.8+ and `ffmpeg` plus `ffprobe` on PATH, built with libass. Nothing else.

```bash
git clone https://github.com/vandrak/kisa-video-kurgu-ffmpeg-shorts kisa-video-kurgu
cd kisa-video-kurgu
python kur.py --hedef claude,codex      # user scope
```

Add `--proje .` to install into a project, `--kuru` to only print the plan, and use `--hedef all` for every tool. An existing skill is left alone unless you pass `--overwrite`; then the old copy moves to a sibling `skills-yedek` folder.

To install by hand, copy `skills/kisa-video-kurgu` into your tool's skills folder. Then ask your agent to "make a short video from this voice and picture".

### Installing ffmpeg (libass required)

| System | Command |
|---|---|
| Windows | `winget install Gyan.FFmpeg` |
| Debian/Ubuntu | `sudo apt install ffmpeg` (ships with libass; otherwise `libass9`) |
| macOS | `brew install ffmpeg` |

If the tools are not on PATH, set the `FFMPEG` and `FFPROBE` environment variables to their file paths. `ffmpeg -filters | grep ass` should print one line.

## Quick start

```bash
python skills/kisa-video-kurgu/scripts/montaj.py \
  --background bg.mp4 --voice voice.wav --script script.txt \
  --hook "Short headline" --music music.mp3 --out out/video.mp4
```

Next to the video it writes a `.json` summary, a `.qa.md` checklist and 3 JPEG frames. Pass `--srt voice.srt` instead of `--script` to take timing from a subtitle file (for example from a speech-to-text tool).

A landscape clip at 720p with word highlight and a thumbnail:

```bash
python montaj.py --background wide.mp4 --voice voice.wav --script script.txt --hook "Headline" \
  --preset shorts-720p --fit blur --highlight yellow --cover --out out/video.mp4
```

Batch rendering from `jobs.json`:

```json
{
  "defaults": {"voice": "voice.wav", "preset": "shorts-720p", "highlight": "yellow"},
  "jobs": [
    {"background": "a.mp4", "script": "a.txt", "hook": "First", "out": "out/a.mp4"},
    {"background": "b.mp4", "script": "b.txt", "hook": "Second", "out": "out/b.mp4", "fit": "blur"}
  ]
}
```

```bash
python montaj.py batch jobs.json --workers 2
```

Option names are the long flags with underscores (`music_db`, `focus_x`). Relative file names are resolved against the folder of the JSON file. `--workers` defaults to 1.

## Command reference

| Option | Meaning | Default |
|---|---|---|
| `--background`, `--voice` | Background (video or still) and voice; the voice sets the length | required |
| `--script` / `--srt` / `--words-json` | Text (timing estimated), SRT (timing from the file) or Whisper/flat word-timing JSON | one required |
| `--out` | Output `.mp4` | required |
| `--hook` | Headline at the top for the first 3 seconds | none |
| `--music`, `--music-db`, `--duck` | Looped music, its level and automatic ducking under the voice | none, -22 dB, off |
| `--size`, `--preset` | `1080x1920` or `720x1280`; `shorts-1080p`, `shorts-720p` or a JSON file | 1080x1920 |
| `--fit`, `--focus-x`, `--focus-y` | `cover` or `blur`; crop position 0..1 | cover, 0.5, 0.5 |
| `--highlight` | `yellow`, `green`, `cyan`, `orange`, `pink` or `#RRGGBB` | off |
| `--cover` | Writes `<out>.cover.jpg` | off |
| `--corrections` | JSON that fixes spellings in captions and hook (`corrections.example.json`) | none |
| `--font`, `--max-words`, `--overwrite` | Font, most words per caption, replace existing files | Arial, 4 |
| `batch jobs.json [--workers N]` | Batch rendering; N parallel workers (default 1) | |
| `qa video.mp4 --duration 12.5` | Runs the output gate on an existing file | |

An explicit flag beats the preset, and the preset beats the default. Exit codes: 0 success, 1 error, 2 invalid option, 3 video rendered but failed the output gate.

Helper scripts:

- `sessizlik_kes.py voice.wav voice.cut.wav [--db -30] [--min 0.6] [--pad 0.12]` cuts silences. If you use an SRT, transcribe the trimmed file.
- `sahne_algila.py clip.mp4 [--threshold 0.3] [--json]` prints cut times and the longest shot.

## How it works

1. `montaj.py` fits the background to a 9:16 frame, mixes the voice with optional music and brings the result to -14 LUFS.
2. It burns captions in with libass. 20% stays free at the bottom and 15% on the right; the hook sits at the top.
3. An ffprobe gate checks resolution, h264/yuv420p, audio stream, length and the audio/video length difference. Any failure gives exit code 3.

## Limits

- With `--script`, caption and word-highlight timing is estimated from text length. For accurate timing, turn the voice into an SRT and pass `--srt`, or pass word timestamps with `--words-json`; the highlight is still spread by estimate inside each caption when neither is given.
- One background only, no scene transitions. It does not track the speaker; set `--focus-x` by hand.
- If the font is missing, libass picks another one.
- It never uploads or posts anything.
- You are responsible for the rights to footage, voice and music.
- Tried on Windows with Python 3.14; not tried on macOS or Linux.

## FAQ

### Can I make short videos without a GPU?
Yes. Everything runs on the CPU through ffmpeg.

### Can it turn a landscape video into a vertical one?
`--fit cover` crops around the centre, and a value such as `--focus-x 0.2` slides the crop window. `--fit blur` keeps the whole picture over a blurred background without cropping.

### How is caption timing decided?
With `--script` it is estimated from text length. For better timing, turn the voice into an SRT with a transcription tool and pass `--srt`. The skill does not require any transcription tool.

### Does it upload the video?
No. The tool never uploads anything.

## Tests

```bash
python -X utf8 -m unittest discover -s tests
```

Tests that need ffmpeg are skipped when it is missing. Release history: [CHANGELOG.md](CHANGELOG.md).

## Other tools

Open-source tools for AI coding agents by the same author:

- [turkcelint](https://github.com/vandrak/turkcelint): Catches an AI rewrite of Turkish text that changed a number, date, negation or obligation.
- [turkce-tetik](https://github.com/vandrak/turkce-tetik): Dependency-free hook that matches a Turkish prompt to the installed skill that fits.
- [hata-hafizasi-agent-memory](https://github.com/vandrak/hata-hafizasi-agent-memory): Local error memory for agents: records error, root cause and fix, shows them when the error returns.
- [oturum-devir-agent-handoff](https://github.com/vandrak/oturum-devir-agent-handoff): Lets another session or agent tool pick up where one stopped, through HANDOFF.md.
- [t3-orkestra-multi-agent](https://github.com/vandrak/t3-orkestra-multi-agent): Cost-aware multi-agent orchestration: delegation rules, fallback chains, plan check, worktree lanes.
- [skill-evrim-agent-skills](https://github.com/vandrak/skill-evrim-agent-skills): Drafts SKILL.md from evidence, lints it against the spec, secrets and links, and packs a versioned zip.
- [bayt-kanitli-re-reverse-engineering](https://github.com/vandrak/bayt-kanitli-re-reverse-engineering): Verifies agents' reverse-engineering claims (offsets, structs, checksums) against the file's bytes.

## Author

[Süleyman Arif Gürü](https://www.sektorpostasi.com/yazarlar/suleyman-arif-guru/), digital marketing and SEO specialist. He publishes at [Sektör Postası](https://www.sektorpostasi.com/); more tools at [github.com/vandrak](https://github.com/vandrak).

## License

MIT, see `LICENSE`.