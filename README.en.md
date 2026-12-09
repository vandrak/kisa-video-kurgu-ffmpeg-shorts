<img src="docs/img/logo.svg" width="96" alt="kisa-video-kurgu logo">

# kisa-video-kurgu: an agent skill that edits vertical short videos (Shorts, Reels) with ffmpeg

[Türkçe](README.md) · English

kisa-video-kurgu is an agent skill and Python command-line tool that turns a background clip or image, a voice recording and a script into a 9:16 short video for YouTube Shorts, Instagram Reels or TikTok. It needs no GPU: everything runs locally on the CPU with ffmpeg. The output has captions in a safe zone, a headline for the first 3 seconds, optional music, -14 LUFS audio and 3 QA frames. It does not generate voice or imagery; it only assembles the files you provide.

![Background + voice + text → montaj.py → 9:16 video + QA](docs/img/overview.en.svg)

## Which agents does it work with?

`SKILL.md` uses the open Agent Skills format, and `kur.py` copies the skill into the folder of Claude Code, Codex CLI, Gemini CLI, OpenCode, Cursor, GitHub Copilot CLI, Antigravity or the shared `~/.agents/skills` path. For agents that do not read skills, `AGENTS.md` carries the same rules. The scripts are tool-independent command-line programs and also work without any agent.

## How do I install it?

Requirements: Python 3.8+, and `ffmpeg` plus `ffprobe` with libass on PATH.

```bash
git clone https://github.com/vandrak/kisa-video-kurgu-ffmpeg-shorts kisa-video-kurgu
cd kisa-video-kurgu
python kur.py --hedef claude,codex      # into your user folder
```

`--hedef` accepts `claude`, `codex`, `gemini`, `opencode`, `cursor`, `copilot`, `antigravity`, `agents` and `all`. Add `--proje .` to install into a project, or `--kuru` to print the plan only. An existing skill is left alone unless you pass `--overwrite`; then the old copy moves to a `skills-yedek` folder.

To install by hand, copy `skills/kisa-video-kurgu` into your agent's skill folder (for example `~/.claude/skills/`). Then tell your agent "edit a short video from this voice and image".

### Installing ffmpeg (libass required)

| System | Command |
|---|---|
| Windows | `winget install Gyan.FFmpeg` |
| Debian/Ubuntu | `sudo apt install ffmpeg` (ships with libass; otherwise `libass9`) |
| macOS | `brew install ffmpeg` |

If the tools are not on PATH, set `FFMPEG` and `FFPROBE` to their file paths. `ffmpeg -filters | grep ass` must print a line.

## How do I use it?

```bash
python skills/kisa-video-kurgu/scripts/montaj.py \
  --background bg.mp4 --voice voice.wav --script script.txt \
  --hook "Short headline" --music music.mp3 --out out/video.mp4
```

A `.json` summary, a `.qa.md` checklist and 3 JPEG frames are written next to the video. Pass `--srt voice.srt` instead of `--script` to take timing from a file (e.g. Whisper output).

Main options:

- `--size 720x1280` (default `1080x1920`) and `--preset shorts-720p|shorts-1080p|file.json`: an explicit flag beats the preset, the preset beats the default.
- `--corrections corrections.json`: fixes misspellings in captions and the hook (see `corrections.example.json`).
- `--music-db` (default -22), `--font` (Arial), `--max-words` (4), `--overwrite`.
- `scripts/sessizlik_kes.py voice.wav voice.cut.wav`: cuts long silences from the voice.

## How does it work?

1. `montaj.py` fits the background into a 9:16 frame, mixes the voice with optional music and normalizes loudness to -14 LUFS.
2. It burns captions in with libass, keeping 20% free at the bottom and 15% at the right; the headline sits at the top. With `--script`, caption timing is estimated from text length.
3. An ffprobe gate checks resolution, h264/yuv420p, an audio stream, duration and the audio/video length difference. Any failure gives exit code **3**. Run the gate later with `montaj.py qa video.mp4 --duration 12.5 --size 720x1280`.

## Limits

- With `--script`, caption timing is estimated from text length, not measured from audio.
- One background, no scene transitions.
- If the font is missing, libass picks another one.
- No upload or posting.
- Rights to footage, voice and music are your responsibility.
- Tested on Windows with Python 3.14; not tried on macOS or Linux.

## FAQ

### Can I edit a short video without a GPU?
Yes. Rendering runs on the CPU through ffmpeg. You only need ffmpeg built with libass and Python 3.8+.

### How is caption timing decided?
With `--script`, timing is estimated from text length. For tighter timing, transcribe the voice to SRT with any transcription tool and pass it with `--srt`.

### Which AI coding agents can use it?
`kur.py` has ready folder mappings for Claude Code, Codex CLI, Gemini CLI, OpenCode, Cursor, GitHub Copilot CLI and Antigravity. For other tools, copy the skill folder yourself or point the agent at `AGENTS.md`.

### Can it render 720p?
Yes: pass `--size 720x1280` or `--preset shorts-720p`. The default is 1080x1920.

### Does it upload the video for me?
No. The tool never uploads or posts anything; publishing and the rights to the material are up to you.

## Tests

```bash
python -m unittest discover -s tests
```

Tests that need ffmpeg are skipped when it is missing.

## Credits

The silence cut, corrections dictionary and preset ideas are adapted from the MIT-licensed [avenoxskills](https://github.com/avenox-studio/avenoxskills); the code is rewritten (see `NOTICE.md`).

## License

MIT, see `LICENSE`.
