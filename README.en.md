<img src="docs/img/logo.svg" width="96" alt="kisa-video-kurgu logo">

# kisa-video-kurgu

**A skill and Python CLI that assemble vertical short videos without a GPU.**

[Türkçe](README.md)

From a background, a voice track and its text it renders a 1080x1920 video: captions in a safe zone, a headline for the first 3 seconds, optional music, -14 LUFS audio and 3 QA frames. Everything runs locally with ffmpeg. It does not generate voice or imagery.

![Background + voice + text → montaj.py → 9:16 video + QA](docs/img/overview.en.svg)

## Install

Copy `skills/kisa-video-kurgu` into your agent's skill folder:

```bash
git clone https://github.com/vandrak/kisa-video-kurgu
mkdir -p ~/.claude/skills ~/.agents/skills
cp -r kisa-video-kurgu/skills/kisa-video-kurgu ~/.claude/skills/    # Claude Code
cp -r kisa-video-kurgu/skills/kisa-video-kurgu ~/.agents/skills/    # agents reading ~/.agents/skills (e.g. Codex)
```

Windows PowerShell:

```powershell
git clone https://github.com/vandrak/kisa-video-kurgu
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse kisa-video-kurgu\skills\kisa-video-kurgu "$HOME\.claude\skills\"
```

Then say "edit a short video from this voice and image".

Requirements: Python 3.8+, `ffmpeg` and `ffprobe` with libass on PATH.

### Installing ffmpeg (libass required)

| System | Command |
|---|---|
| Windows | `winget install Gyan.FFmpeg` |
| Debian/Ubuntu | `sudo apt install ffmpeg` (ships with libass; otherwise `libass9`) |
| macOS | `brew install ffmpeg` |

If the tools are not on PATH, set `FFMPEG` and `FFPROBE` to their file paths. `ffmpeg -filters | grep ass` must print a line.

## Command line

```bash
python skills/kisa-video-kurgu/scripts/montaj.py \
  --background bg.mp4 --voice voice.wav --script script.txt \
  --hook "Short headline" --music music.mp3 --out out/video.mp4
```

Pass `--srt voice.srt` instead of `--script` to take timing from a file (e.g. Whisper output).

Options: `--music-db` (default -22), `--font` (Arial), `--max-words` (4), `--overwrite`. A `.json`, a `.qa.md` and 3 JPEG frames are written next to the video.

## Limits

- With `--script`, caption timing is estimated from text length, not measured from audio.
- One background, no scene transitions.
- If the font is missing, libass picks another one.
- No upload or posting.
- Rights to footage, voice and music are your responsibility.

## More features

- `--size 720x1280` (default `1080x1920`) and `--preset shorts-720p|shorts-1080p|file.json`: an explicit flag beats the preset, the preset beats the default.
- `--corrections corrections.json`: fixes misspellings in captions and the hook (`corrections.example.json`).
- `scripts/sessizlik_kes.py voice.wav voice.cut.wav`: cuts long silences from the voice.
- Output gate: ffprobe checks resolution, codec, audio stream, duration and audio/video length difference; any failure gives exit code **3**. Run it later with `montaj.py qa video.mp4 --duration 12.5 --size 720x1280`.

The silence cut, corrections dictionary and preset ideas are adapted from the MIT-licensed [avenoxskills](https://github.com/avenox-studio/avenoxskills); the code is rewritten (see `NOTICE.md`).

## Tool compatibility

The scripts are tool-independent command-line programs, and SKILL.md uses the open Agent Skills format (only `name` + `description`). `kur.py` copies the skill into your tool's folder (checked against official docs, Dec 2026):

| Tool | `--hedef` | User folder | Project folder (`--proje`) |
|---|---|---|---|
| Claude Code | `claude` | `~/.claude/skills` | `.claude/skills` |
| Codex CLI | `codex` | `~/.agents/skills` | `.agents/skills` |
| Gemini CLI | `gemini` | `~/.gemini/skills` (`~/.agents/skills` is read too) | `.gemini/skills` |
| OpenCode | `opencode` | `~/.config/opencode/skills` | `.opencode/skills` |
| Cursor | `cursor` | `~/.cursor/skills` | `.cursor/skills` |
| GitHub Copilot CLI | `copilot` | `~/.copilot/skills` | `.github/skills` |
| Antigravity | `antigravity` | `~/.gemini/config/skills` | `.agents/skills` |
| Shared path | `agents` | `~/.agents/skills` | `.agents/skills` |

```bash
python kur.py --hedef claude,codex        # into your user folder
python kur.py --hedef all --proje . --kuru  # into a project, plan only
```

An existing skill is left alone unless you pass `--overwrite`; then the old copy moves to a `skills-yedek` folder. `AGENTS.md` carries the same rules for agents that do not read skills.

## Tests

```bash
python -m unittest discover -s tests
```

Run on Windows with Python 3.14. Not tried on macOS or Linux; use `python3` if `python` is missing.

## License

MIT
