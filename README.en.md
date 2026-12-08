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

## Tests

```bash
python -m unittest discover -s tests
```

Run on Windows with Python 3.14. Not tried on macOS or Linux; use `python3` if `python` is missing.

## License

MIT
