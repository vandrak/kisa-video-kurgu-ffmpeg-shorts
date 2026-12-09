<img src="docs/img/logo.svg" width="96" alt="kisa-video-kurgu logo">

# kisa-video-kurgu: ffmpeg ile dikey kısa video (Shorts, Reels) kurgulayan ajan skill'i

[English](README.en.md) · Türkçe

kisa-video-kurgu, bir arka plan görüntüsü, bir ses kaydı ve metinden 9:16 oranında kısa video (YouTube Shorts, Instagram Reels, TikTok) kurgulayan bir ajan skill'i ve Python komut satırı aracıdır. Ekran kartı gerekmez; her şey yerelde ffmpeg ile çalışır. Çıktıda güvenli alanda altyazı, ilk 3 saniyede başlık, isteğe bağlı müzik, -14 LUFS ses seviyesi ve 3 kontrol karesi bulunur. Ses ya da görsel üretmez, yalnızca sizin verdiğiniz dosyaları birleştirir.

![Arka plan + ses + metin → montaj.py → 9:16 video + QA](docs/img/overview.svg)

## Hangi ajanlarla çalışır?

`SKILL.md` açık Agent Skills biçimindedir; `kur.py` skill'i şu araçların klasörüne kopyalar: Claude Code, Codex CLI, Gemini CLI, OpenCode, Cursor, GitHub Copilot CLI, Antigravity ve ortak `~/.agents/skills` yolu. Skill okumayan ajanlar için `AGENTS.md` aynı kuralları özetler. Betikler araçtan bağımsız komut satırı programlarıdır, ajansız da çalışır.

## Nasıl kurulur?

Gereken: Python 3.8+ ve PATH'te libass içeren `ffmpeg` ile `ffprobe`.

```bash
git clone https://github.com/vandrak/kisa-video-kurgu-ffmpeg-shorts kisa-video-kurgu
cd kisa-video-kurgu
python kur.py --hedef claude,codex      # kullanıcı klasörüne
```

`--hedef` değerleri: `claude`, `codex`, `gemini`, `opencode`, `cursor`, `copilot`, `antigravity`, `agents`, `all`. Projeye kurmak için `--proje .`, yalnız planı görmek için `--kuru` ekleyin. Var olan skill `--overwrite` verilmedikçe değişmez; verilirse eski kopya `skills-yedek` klasörüne taşınır.

Elle kurmak isterseniz `skills/kisa-video-kurgu` klasörünü aracınızın skill klasörüne kopyalamanız yeterlidir (ör. `~/.claude/skills/`). Kurulumdan sonra ajanınıza "bu ses ve görselden kısa video kurgula" deyin.

### ffmpeg kurulumu (libass gerekir)

| Sistem | Komut |
|---|---|
| Windows | `winget install Gyan.FFmpeg` |
| Debian/Ubuntu | `sudo apt install ffmpeg` (libass ile gelir; yoksa `libass9`) |
| macOS | `brew install ffmpeg` |

Araçlar PATH'te yoksa `FFMPEG` ve `FFPROBE` ortam değişkenine dosya yolunu verin. `ffmpeg -filters | grep ass` bir satır döndürmelidir.

## Nasıl kullanılır?

```bash
python skills/kisa-video-kurgu/scripts/montaj.py \
  --background arka.mp4 --voice ses.wav --script metin.txt \
  --hook "Kısa başlık" --music muzik.mp3 --out cikti/video.mp4
```

Çıktının yanına `.json` özeti, `.qa.md` kontrol listesi ve 3 JPEG kare yazılır. `--script` yerine `--srt ses.srt` verilirse zamanlama dosyadan alınır (ör. Whisper çıktısı).

Başlıca seçenekler:

- `--size 720x1280` (varsayılan `1080x1920`) ve `--preset shorts-720p|shorts-1080p|dosya.json`: açık bayrak ön ayardan, ön ayar varsayılandan üstündür.
- `--corrections corrections.json`: altyazı ve başlıktaki yanlış yazımları düzeltir (örnek: `corrections.example.json`).
- `--music-db` (varsayılan -22), `--font` (Arial), `--max-words` (4), `--overwrite`.
- `scripts/sessizlik_kes.py ses.wav ses.cut.wav`: sesteki uzun sessizlikleri keser.

## Nasıl çalışır?

1. `montaj.py` arka planı 9:16 çerçeveye oturtur, sesi ve isteğe bağlı müziği karıştırıp -14 LUFS'a getirir.
2. Altyazıyı libass ile yakar: alt kenarda %20, sağda %15 boşluk bırakılır, başlık üstte durur. `--script` kullanılırsa zamanlama metin uzunluğundan tahmin edilir.
3. ffprobe ile çıktı kapısı çalışır: çözünürlük, h264/yuv420p, ses akışı, süre ve ses/video süre farkı denetlenir. Biri tutmazsa çıkış kodu **3** olur. Kapıyı sonradan çalıştırmak için: `montaj.py qa video.mp4 --duration 12.5 --size 720x1280`.

## Sınırlar

- `--script` ile altyazı zamanlaması metin uzunluğundan tahmin edilir, sesten ölçülmez.
- Tek arka plan kullanır, sahne geçişi yapmaz.
- Yazı tipi sistemde yoksa libass başka bir tip seçer.
- Paylaşım veya yükleme yapmaz.
- Görsel, ses ve müzik hakları sizin sorumluluğunuzdadır.
- Windows üzerinde Python 3.14 ile denendi; macOS ve Linux'ta denenmedi.

## Sık sorulan sorular

### GPU olmadan kısa video kurgulanabilir mi?
Evet. İşlem CPU üzerinde ffmpeg ile yapılır. Gereken tek şey libass destekli ffmpeg ve Python 3.8+ sürümüdür.

### Altyazı zamanlaması nasıl belirlenir?
`--script` verirseniz süre metin uzunluğundan tahmin edilir. Daha doğru zamanlama için sesi bir transkripsiyon aracıyla SRT'ye çevirip `--srt` ile verin.

### Hangi yapay zekâ ajanlarıyla kullanılır?
Claude Code, Codex CLI, Gemini CLI, OpenCode, Cursor, GitHub Copilot CLI ve Antigravity için `kur.py` hazır klasör eşlemesi içerir. Diğer araçlarda skill klasörünü elle belirtebilir ya da `AGENTS.md` dosyasını kullanabilirsiniz.

### Video 720p olarak üretilebilir mi?
Evet: `--size 720x1280` ya da `--preset shorts-720p` verin. Varsayılan boyut 1080x1920'dir.

### Video kendiliğinden yüklenir mi?
Hayır. Araç hiçbir yere yükleme yapmaz; paylaşım kararı ve içeriğin hakları sizdedir.

## Test

```bash
python -m unittest discover -s tests
```

ffmpeg bulunamazsa ffmpeg gerektiren testler atlanır.

## Atıf

Sessizlik kesme, düzeltme sözlüğü ve ön ayar fikirleri MIT lisanslı [avenoxskills](https://github.com/avenox-studio/avenoxskills) deposundan uyarlanmıştır; kod yeniden yazıldı (ayrıntı: `NOTICE.md`).

## Lisans

MIT, bkz. `LICENSE`.
