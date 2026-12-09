---
name: kisa-video-kurgu
description: "Produces 9:16 short videos locally: hook, short script, captions in a safe zone, background music and QA frames, assembled with ffmpeg on CPU. Triggers: make a short video, edit a UGC clip, vertical video with captions, kısa video hazırla, dikey video kurgula, reels veya shorts montajı."
---

# Short-video assembly

Answer in the user's language. Needs `ffmpeg` and `ffprobe` on PATH (built with libass) and Python.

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
With `--script`, caption timing is estimated from text length. If a transcription tool is available, make an SRT, fix its words against the script and pass `--srt voice.srt` instead of `--script`.

## 4. QA

1. Look at all three frames.
2. Compare captions with the voice. If an ASR tool is available, transcribe the output and compare with the script.
3. Fix and render again with `--overwrite`.

## 5. Publishing

Never upload or post without explicit approval. Never read credential files. Disclose AI-generated voice or imagery where the platform requires it.

## 6. When something fails

If an error memory is installed (a solution network or handoff error memory), search it with the error text first. Do not repeat a fix the record marks as failed. Save a lasting fix with its signature (example: `ffmpeg|libass missing|subtitles filter`); without a memory, summarize the fix for the user.
