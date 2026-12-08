<img src="docs/img/logo.svg" width="96" alt="kisa-video-kurgu logo">

# kisa-video-kurgu

**Ekran kartı gerektirmeden dikey kısa video kurgulayan skill ve Python CLI.**

[English](README.en.md)

Bir arka plan, bir ses kaydı ve metinden 1080x1920 video üretir: güvenli alanda altyazı, ilk 3 saniyede başlık, isteğe bağlı müzik, -14 LUFS ses, 3 kontrol karesi. Her şey yerelde ffmpeg ile çalışır. Ses veya görsel üretmez.

![Arka plan + ses + metin → montaj.py → 9:16 video + QA](docs/img/overview.svg)

## Kurulum

`skills/kisa-video-kurgu` klasörünü aracınızın skill klasörüne kopyalayın:

```bash
git clone https://github.com/vandrak/kisa-video-kurgu
mkdir -p ~/.claude/skills ~/.agents/skills
cp -r kisa-video-kurgu/skills/kisa-video-kurgu ~/.claude/skills/    # Claude Code
cp -r kisa-video-kurgu/skills/kisa-video-kurgu ~/.agents/skills/    # ~/.agents/skills okuyan araçlar (ör. Codex)
```

Windows PowerShell:

```powershell
git clone https://github.com/vandrak/kisa-video-kurgu
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse kisa-video-kurgu\skills\kisa-video-kurgu "$HOME\.claude\skills\"
```

Sonra "bu ses ve görselden kısa video kurgula" deyin.

Gereken: Python 3.8+, PATH'te libass içeren `ffmpeg` ve `ffprobe`.

## Komut satırı

```bash
python skills/kisa-video-kurgu/scripts/montaj.py \
  --background arka.mp4 --voice ses.wav --script metin.txt \
  --hook "Kısa başlık" --music muzik.mp3 --out cikti/video.mp4
```

`--script` yerine `--srt ses.srt` verilirse zamanlama dosyadan alınır (ör. Whisper çıktısı).

Seçenekler: `--music-db` (varsayılan -22), `--font` (Arial), `--max-words` (4), `--overwrite`. Çıktının yanına `.json`, `.qa.md` ve 3 JPEG yazılır.

## Sınırlar

- `--script` ile altyazı zamanlaması metin uzunluğundan tahmin edilir, sesten ölçülmez.
- Tek arka plan kullanır, sahne geçişi yapmaz.
- Yazı tipi sistemde yoksa libass başka bir tip seçer.
- Paylaşım veya yükleme yapmaz.
- Görsel, ses ve müzik hakları sizin sorumluluğunuzdadır.

## Test

```bash
python -m unittest discover -s tests
```

Windows üzerinde Python 3.14 ile çalıştırıldı. macOS ve Linux'ta denenmedi; `python` yoksa `python3` kullanın.

## Lisans

MIT
