---
name: kisa-video-kurgu
description: "Produces 9:16 short videos locally: hook, short script, captions in a safe zone, background music and QA frames, assembled with ffmpeg on CPU. Triggers: make a short video, edit a UGC clip, vertical video with captions, kısa video hazırla, dikey video kurgula, reels veya shorts montajı."
metadata:
  version: "1.1.0"
---

# Short-video assembly

Answer in the user's language. Needs `ffmpeg` and `ffprobe` (built with libass) and Python 3.8+. They are found on PATH, or through the `FFMPEG` / `FFPROBE` environment variables. Install: Windows `winget install Gyan.FFmpeg`, Debian/Ubuntu `apt install ffmpeg`, macOS `brew install ffmpeg`.

## 1. Script

- Hook: one concrete sentence, understandable in 2 seconds, no promise the video does not keep.
- Sentences of at most 14 words. Spoken register.
- Check every factual claim, or remove it.

## 2. Assets

- Background: vertical video or still, no watermark, no burned-in text.
- Voice: the user's own recording or any TTS the user has. Use a cloned voice only with that person's consent.
- Music: optional, license must allow the intended use.

## 3. Assemble

`scripts/montaj.py` inside this skill's folder:

```bash
python montaj.py --background bg.mp4 --voice voice.wav --script script.txt \
  --hook "Short headline" --music music.mp3 --out out/video.mp4
```

It writes the `.mp4`, a `.json` summary, three QA frames and a `.qa.md` checklist. Loudness target is -14 LUFS.
Size: 1080x1920 by default; `--size 720x1280` (or `--preset shorts-720p`) for a lighter file. An explicit flag beats the preset.
Framing: `--fit cover` (default) fills the frame and crops; `--focus-x 0..1` / `--focus-y 0..1` choose which part of a wide or tall source survives (0.5 = centre). `--fit blur` keeps the whole picture over a blurred copy of itself, the safe choice for landscape clips with the subject off-centre.
Captions: `--highlight yellow` (or `green|cyan|orange|pink|#RRGGBB`) tints the word being spoken. With `--words-json words.json` (Whisper `segments[].words[]` or a flat `[{"word","start","end"}]` list) each word is highlighted at its real start/end time and the summary says `"timing": "words_json"`. Without it, word timing is estimated inside each caption, so it follows the voice only as well as the caption timing does (best with `--srt`).
Music ducking: add `--duck` with `--music` and ffmpeg's `sidechaincompress` lowers the music under the voice automatically.
Thumbnail: `--cover` also writes `<out>.cover.jpg`, a frame taken while the hook is on screen.
Spelling: `--corrections corrections.json` (see `corrections.example.json`) fixes brand names and speech-to-text slips in captions and hook.
Long pauses in the voice: run `scripts/sessizlik_kes.py voice.wav voice.cut.wav` first, then use the trimmed file (and transcribe the trimmed file if you use `--srt`). The filtergraph goes through a temporary file, so even hundreds of cuts do not hit command-line length limits.
Many videos: `python montaj.py batch jobs.json [--workers 2]` renders every job in a JSON file (`{"defaults": {...}, "jobs": [{...}]}`, option names with underscores, relative paths relative to the JSON file). `--workers N` renders N videos in parallel (default 1). A failed job does not stop the rest; the exit code is 1 if any job failed.
Choosing a background: `scripts/sahne_algila.py clip.mp4` lists scene cuts and the longest single shot. montaj loops a short background, so prefer one long shot over a clip that cuts every second.
Safe zone (built in): captions keep 20% free at the bottom and 15% at the right for platform buttons; the hook sits at the top. Do not move text outside it.
With `--script`, caption timing is estimated from text length. If a transcription tool is available, make an SRT, fix its words against the script and pass `--srt voice.srt` instead of `--script`.

## 4. QA

The script runs an automatic gate with ffprobe (resolution, h264/yuv420p, an audio stream, length against the voice, audio/video length difference, captions present). A failed gate means exit code 3: fix the cause, do not publish. `python montaj.py qa video.mp4 --duration SECONDS --size 720x1280` repeats it on any file.

1. Look at all three frames.
2. Compare captions with the voice. If an ASR tool is available, transcribe the output and compare with the script.
3. Fix and render again with `--overwrite`.

## 5. Publishing

Never upload or post without explicit approval. Never read credential files. Disclose AI-generated voice or imagery where the platform requires it.

## 6. When something fails

If an error memory is installed (a solution network or handoff error memory), search it with the error text first. Do not repeat a fix the record marks as failed. Save a lasting fix with its signature (example: `ffmpeg|libass missing|subtitles filter`); without a memory, summarize the fix for the user.
