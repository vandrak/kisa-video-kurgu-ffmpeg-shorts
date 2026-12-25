# AGENTS.md

Rules for any coding agent (Codex CLI, Gemini CLI, OpenCode, Cursor, Antigravity, Copilot CLI, Claude Code) working in or with this repo.

## What this is
`skills/kisa-video-kurgu/` is an Agent Skill that assembles vertical short videos locally. Tools: `scripts/montaj.py` and `scripts/sessizlik_kes.py` (Python 3.8+, standard library only), plus `scripts/sahne_algila.py` plus `ffmpeg` and `ffprobe` built with libass.

## Use it
- `python montaj.py --background bg.mp4 --voice voice.wav --script script.txt --hook "Headline" --out out/video.mp4`
- `--size 720x1280` or `--preset shorts-720p` for 720p; default is 1080x1920. `--corrections file.json` fixes caption spellings.
- Exit codes: 0 ok, 1 error, 3 rendered but the output QA gate failed. `montaj.py qa video.mp4 --duration SECONDS` re-runs the gate.
- `sessizlik_kes.py voice.wav voice.cut.wav` removes long silences before assembly.
- `--fit blur` (landscape source), `--focus-x/--focus-y` (crop position), `--highlight yellow` (tint the spoken word), `--words-json words.json` (real Whisper/flat word timing), `--music music.mp3 --duck` (sidechain ducking), `--cover` (thumbnail jpg).
- `montaj.py batch jobs.json [--workers N]` renders many videos (default 1 worker); `sahne_algila.py clip.mp4` lists scene cuts of a background. `sessizlik_kes.py` passes its graph via a file, so hundreds of cuts work.
- ffmpeg/ffprobe come from PATH, or from the `FFMPEG` / `FFPROBE` environment variables.
- Never upload or post a video without explicit approval. Use only footage, voice and music you have rights to.

## Install the skill
`python kur.py --hedef claude|codex|gemini|opencode|cursor|copilot|antigravity|agents [--proje DIR] [--kuru] [--overwrite]`

## Develop
- Tests: `python -X utf8 -m unittest discover -s tests` (ffmpeg tests skip when it is missing; no pytest, no new dependencies).
- Keep scripts standard-library only; keep personal paths, names and credentials out of the repo.
