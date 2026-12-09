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

### ffmpeg kurulumu (libass gerekir)

| Sistem | Komut |
|---|---|
| Windows | `winget install Gyan.FFmpeg` |
| Debian/Ubuntu | `sudo apt install ffmpeg` (libass ile gelir; yoksa `libass9`) |
| macOS | `brew install ffmpeg` |

Araçlar PATH'te yoksa `FFMPEG` ve `FFPROBE` ortam değişkenine dosya yolunu verin. `ffmpeg -filters | grep ass` bir satır döndürmelidir.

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

## Ek özellikler

- `--size 720x1280` (varsayılan `1080x1920`) ve `--preset shorts-720p|shorts-1080p|dosya.json`: açık bayrak ön ayardan, ön ayar varsayılandan üstündür.
- `--corrections corrections.json`: altyazı ve başlıktaki yanlış yazımları düzeltir (`corrections.example.json`).
- `scripts/sessizlik_kes.py voice.wav voice.cut.wav`: sesteki uzun sessizlikleri keser.
- Çıktı kapısı: ffprobe ile çözünürlük, codec, ses akışı, süre ve ses/video süre farkı denetlenir; biri tutmazsa çıkış kodu **3**. Sonradan çalıştırmak için: `montaj.py qa video.mp4 --duration 12.5 --size 720x1280`.

Sessizlik kesme, düzeltme sözlüğü ve ön ayar fikirleri MIT lisanslı [avenoxskills](https://github.com/avenox-studio/avenoxskills) deposundan uyarlanmıştır; kod yeniden yazıldı (ayrıntı: `NOTICE.md`).

## Araç uyumu

Betikler araçtan bağımsız komut satırı programlarıdır; SKILL.md açık Agent Skills biçimindedir (yalnız `name` + `description`). `kur.py` skill'i aracın klasörüne kopyalar (resmî belgelerden doğrulandı, Aralık 2026):

| Araç | `--hedef` | Kullanıcı klasörü | Proje klasörü (`--proje`) |
|---|---|---|---|
| Claude Code | `claude` | `~/.claude/skills` | `.claude/skills` |
| Codex CLI | `codex` | `~/.agents/skills` | `.agents/skills` |
| Gemini CLI | `gemini` | `~/.gemini/skills` (`~/.agents/skills` da okunur) | `.gemini/skills` |
| OpenCode | `opencode` | `~/.config/opencode/skills` | `.opencode/skills` |
| Cursor | `cursor` | `~/.cursor/skills` | `.cursor/skills` |
| GitHub Copilot CLI | `copilot` | `~/.copilot/skills` | `.github/skills` |
| Antigravity | `antigravity` | `~/.gemini/config/skills` | `.agents/skills` |
| Ortak yol | `agents` | `~/.agents/skills` | `.agents/skills` |

```bash
python kur.py --hedef claude,codex        # kullanıcı klasörüne
python kur.py --hedef all --proje . --kuru  # projeye, yalnız plan
```

Var olan skill `--overwrite` verilmedikçe değişmez; verilirse eski kopya `skills-yedek` klasörüne taşınır. `AGENTS.md` aracı olmayan ya da skill okumayan ajanlar için aynı kuralları özetler.

## Test

```bash
python -m unittest discover -s tests
```

Windows üzerinde Python 3.14 ile çalıştırıldı. macOS ve Linux'ta denenmedi; `python` yoksa `python3` kullanın.

## Lisans

MIT
