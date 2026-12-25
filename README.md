<img src="docs/img/logo.svg" width="96" alt="kisa-video-kurgu logo">
![Python stdlib](https://img.shields.io/badge/python-3.9%20%2B%20stdlib-3776AB) ![FFmpeg](https://img.shields.io/badge/ffmpeg-CPU%20only-007808) [![Release](https://img.shields.io/github/v/release/vandrak/kisa-video-kurgu-ffmpeg-shorts)](https://github.com/vandrak/kisa-video-kurgu-ffmpeg-shorts/releases) ![License](https://img.shields.io/badge/license-MIT-green)

# kisa-video-kurgu: ffmpeg ile dikey kısa video (Shorts, Reels) kurgulayan ajan skill'i

[English](README.en.md) · Türkçe

kisa-video-kurgu, bir arka plan görüntüsü, bir ses kaydı ve metinden 9:16 oranında kısa video (YouTube Shorts, Instagram Reels, TikTok) kurgulayan bir ajan skill'i ve Python komut satırı aracıdır. Ekran kartı gerekmez, her şey yerelde ffmpeg ile çalışır. Çıktıda güvenli alanda altyazı, ilk 3 saniyede başlık, isteğe bağlı müzik, -14 LUFS ses seviyesi ve 3 kontrol karesi bulunur. Ses ya da görsel üretmez, yalnızca sizin verdiğiniz dosyaları birleştirir.

![Girdi, hazırlık, montaj.py ve çıktı adımları](docs/img/overview.svg)

## Neler yapar?

- **Kadraj:** Yatay kaynağı ortadan kırpar (`--fit cover`), kırpma noktasını `--focus-x` ile kaydırır ya da görüntünün tamamını bulanık bir kopyanın üstünde gösterir (`--fit blur`).
- **Kelime vurgusu:** `--highlight yellow` konuşulan kelimeyi renklendirir. `--words-json ses.json` verilirse Whisper (`segments[].words[]`) ya da düz `[{"word","start","end"}]` zamanlamasıyla gerçek kelime başlangıç ve bitişleri kullanılır (`timing: "words_json"`); yoksa kelime zamanlaması her altyazı içinde harf sayısına göre tahmin edilir.
- **Müzik ducking:** `--duck` müzik varken ffmpeg `sidechaincompress` ile müziği konuşma anında otomatik kısar.
- **Kapak karesi:** `--cover` başlığın göründüğü bir kareyi `.cover.jpg` olarak kaydeder.
- **Toplu işleme:** `montaj.py batch jobs.json [--workers N]` işleri sırayla ya da N paralel işçiyle çalıştırır; `ffmpeg -filters` çıktısı süreç içinde önbelleklenir. Hatalı iş diğerlerini durdurmaz.
- **Sessizlik kesme:** `sessizlik_kes.py` sesteki uzun boşlukları atar; filtre grafı geçici dosyayla verilir, yüzlerce kesim komut satırı sınırına takılmaz.
- **Sahne kesimi listesi:** `sahne_algila.py` bir arka planın kesim noktalarını ve en uzun planını gösterir. Arka plan döngüye alındığı için uzun tek plan güvenlidir.
- **Çıktı kapısı:** ffprobe çözünürlüğü, codec'i, ses akışını ve süreyi denetler. Tutmazsa çıkış kodu 3 olur.
- **Düzeltme sözlüğü ve ön ayarlar:** Marka adları ve konuşmadan metne çeviri hataları için sözlük, 720p ve 1080p için hazır ayarlar.

![montaj.py terminal çıktısı](docs/img/demo.svg)

Yukarıdaki çıktı, kurgu bir yatay görüntü ve sinüs sesiyle alınmış gerçek bir çalıştırmadır.

## Hangi ajanlarla çalışır?

`SKILL.md` açık Agent Skills biçimindedir. `kur.py` skill'i aşağıdaki araçların klasörüne kopyalar. Klasör eşlemesi her aracın belgelerine göre yazıldı ve testlerle doğrulanıyor; skill'in araçların içinde çalıştırılması denenmedi.

| Araç | `--hedef` | Kullanıcı klasörü | Proje klasörü |
|---|---|---|---|
| Claude Code | `claude` | `~/.claude/skills` | `.claude/skills` |
| Codex CLI | `codex` | `~/.agents/skills` | `.agents/skills` |
| Gemini CLI | `gemini` | `~/.gemini/skills` | `.gemini/skills` |
| OpenCode | `opencode` | `~/.config/opencode/skills` | `.opencode/skills` |
| Cursor | `cursor` | `~/.cursor/skills` | `.cursor/skills` |
| GitHub Copilot CLI | `copilot` | `~/.copilot/skills` | `.github/skills` |
| Antigravity | `antigravity` | `~/.gemini/config/skills` | `.agents/skills` |
| Ortak klasör | `agents` | `~/.agents/skills` | `.agents/skills` |

Skill okumayan ajanlar için `AGENTS.md` aynı kuralları özetler. Betikler araçtan bağımsız komut satırı programlarıdır, ajansız da çalışır.

## Nasıl kurulur?

Gereken: Python 3.8+ ve PATH'te libass içeren `ffmpeg` ile `ffprobe`. Başka bağımlılık yok.

```bash
git clone https://github.com/vandrak/kisa-video-kurgu-ffmpeg-shorts kisa-video-kurgu
cd kisa-video-kurgu
python kur.py --hedef claude,codex      # kullanıcı klasörüne
```

Projeye kurmak için `--proje .`, yalnız planı görmek için `--kuru`, tüm araçlar için `--hedef all` verin. Var olan skill `--overwrite` verilmedikçe değişmez. Verilirse eski kopya yan klasördeki `skills-yedek` içine taşınır.

Elle kurmak isterseniz `skills/kisa-video-kurgu` klasörünü aracınızın skill klasörüne kopyalayın. Kurulumdan sonra ajanınıza "bu ses ve görselden kısa video kurgula" deyin.

### ffmpeg kurulumu (libass gerekir)

| Sistem | Komut |
|---|---|
| Windows | `winget install Gyan.FFmpeg` |
| Debian/Ubuntu | `sudo apt install ffmpeg` (libass ile gelir; yoksa `libass9`) |
| macOS | `brew install ffmpeg` |

Araçlar PATH'te yoksa `FFMPEG` ve `FFPROBE` ortam değişkenine dosya yolunu verin. `ffmpeg -filters | grep ass` bir satır döndürmelidir.

## Hızlı başlangıç

```bash
python skills/kisa-video-kurgu/scripts/montaj.py \
  --background arka.mp4 --voice ses.wav --script metin.txt \
  --hook "Kısa başlık" --music muzik.mp3 --out cikti/video.mp4
```

Çıktının yanına `.json` özeti, `.qa.md` kontrol listesi ve 3 JPEG kare yazılır. `--script` yerine `--srt ses.srt` verilirse zamanlama dosyadan alınır (ör. bir konuşma tanıma aracının çıktısı).

Yatay çekimi, kelime vurgusu ve kapak karesiyle 720p üretmek:

```bash
python montaj.py --background yatay.mp4 --voice ses.wav --script metin.txt --hook "Başlık" \
  --preset shorts-720p --fit blur --highlight yellow --cover --out cikti/video.mp4
```

Toplu işleme için `jobs.json`:

```json
{
  "defaults": {"voice": "ses.wav", "preset": "shorts-720p", "highlight": "yellow"},
  "jobs": [
    {"background": "a.mp4", "script": "a.txt", "hook": "Birinci", "out": "cikti/a.mp4"},
    {"background": "b.mp4", "script": "b.txt", "hook": "İkinci", "out": "cikti/b.mp4", "fit": "blur"}
  ]
}
```

```bash
python montaj.py batch jobs.json --workers 2
```

Seçenek adları uzun bayrakların alt çizgili hâlidir (`music_db`, `focus_x`). Göreli dosya adları JSON dosyasının klasörüne göre çözülür. `--workers` varsayılan 1'dir.

## Komut referansı

| Seçenek | Anlamı | Varsayılan |
|---|---|---|
| `--background`, `--voice` | Arka plan (video ya da görsel) ve ses; süreyi ses belirler | zorunlu |
| `--script` / `--srt` / `--words-json` | Metin (zamanlama tahmin edilir), SRT (zamanlama dosyadan) ya da Whisper/düz kelime zamanlamalı JSON | biri zorunlu |
| `--out` | Çıktı `.mp4` | zorunlu |
| `--hook` | İlk 3 saniyede üstte görünen başlık | yok |
| `--music`, `--music-db`, `--duck` | Döngüye alınan müzik, seviyesi ve konuşmada otomatik kısma | yok, -22 dB, kapalı |
| `--size`, `--preset` | `1080x1920` ya da `720x1280`; `shorts-1080p`, `shorts-720p` ya da JSON dosyası | 1080x1920 |
| `--fit`, `--focus-x`, `--focus-y` | `cover` ya da `blur`; kırpma konumu 0..1 | cover, 0.5, 0.5 |
| `--highlight` | `yellow`, `green`, `cyan`, `orange`, `pink` ya da `#RRGGBB` | kapalı |
| `--cover` | `<çıktı>.cover.jpg` yazar | kapalı |
| `--corrections` | Altyazı ve başlıktaki yazımları düzelten JSON (`corrections.example.json`) | yok |
| `--font`, `--max-words`, `--overwrite` | Yazı tipi, altyazı başına en çok kelime, var olanın üstüne yaz | Arial, 4 |
| `batch jobs.json [--workers N]` | Toplu işleme; N işçiyle paralel render (varsayılan 1) | |
| `qa video.mp4 --duration 12.5` | Çıktı kapısını var olan bir dosyada çalıştırır | |

Açık bayrak ön ayardan, ön ayar varsayılandan üstündür. Çıkış kodları: 0 başarılı, 1 hata, 2 geçersiz seçenek, 3 video üretildi ama çıktı kapısından geçemedi.

Yardımcı betikler:

- `sessizlik_kes.py ses.wav ses.kes.wav [--db -30] [--min 0.6] [--pad 0.12]`: sessizlikleri keser. SRT kullanıyorsanız kesilmiş dosyayı yazıya dökün.
- `sahne_algila.py klip.mp4 [--threshold 0.3] [--json]`: kesim zamanlarını ve en uzun planı yazar.

## Nasıl çalışır?

1. `montaj.py` arka planı 9:16 çerçeveye oturtur, sesi ve isteğe bağlı müziği karıştırıp -14 LUFS'a getirir.
2. Altyazıyı libass ile yakar. Alt kenarda %20, sağda %15 boşluk bırakılır, başlık üstte durur.
3. ffprobe ile çıktı kapısı çalışır: çözünürlük, h264/yuv420p, ses akışı, süre ve ses/video süre farkı. Biri tutmazsa çıkış kodu 3 olur.

## Sınırlar

- `--script` ile altyazı ve kelime vurgusu zamanlaması metin uzunluğundan tahmin edilir. Doğru zamanlama için sesi SRT'ye çevirip `--srt` verin; kelime vurgusu o durumda da altyazı içinde tahminle dağıtılır.
- Tek arka plan kullanır, sahne geçişi yapmaz. Konuşmacıyı otomatik izlemez; `--focus-x` elle ayarlanır.
- Yazı tipi sistemde yoksa libass başka bir tip seçer.
- Paylaşım veya yükleme yapmaz.
- Görsel, ses ve müzik hakları sizin sorumluluğunuzdadır.
- Windows üzerinde Python 3.14 ile denendi; macOS ve Linux'ta denemedi.

## Sık sorulan sorular

### GPU olmadan kısa video kurgulanabilir mi?
Evet. İşlem CPU üzerinde ffmpeg ile yapılır.

### Yatay videoyu dikey yapabilir mi?
`--fit cover` ortadan kırpar, `--focus-x 0.2` gibi bir değer kırpma penceresini kaydırır. `--fit blur` kırpmadan, görüntünün tamamını bulanık zemin üstünde gösterir.

### Altyazı zamanlaması nasıl belirlenir?
`--script` verirseniz süre metin uzunluğundan tahmin edilir. Daha doğru zamanlama için sesi bir transkripsiyon aracıyla SRT'ye çevirip `--srt` ile verin. Skill hiçbir transkripsiyon aracı gerektirmez.

### Video kendiliğinden yüklenir mi?
Hayır. Araç hiçbir yere yükleme yapmaz.

## Test

```bash
python -X utf8 -m unittest discover -s tests
```

ffmpeg bulunamazsa ffmpeg gerektiren testler atlanır. Sürüm geçmişi: [CHANGELOG.md](CHANGELOG.md).

## Diğer araçlar

Aynı geliştiricinin yapay zekâ kodlama ajanları için açık kaynak araçları:

- [turkcelint](https://github.com/vandrak/turkcelint): Yapay zekâ Türkçe metni yeniden yazarken sayı, tarih, olumsuzluk ya da zorunluluk kaydıysa yakalar.
- [turkce-tetik](https://github.com/vandrak/turkce-tetik): Türkçe istemi kurulu skill'lerle eşleştirip ajana uygun skill'i söyleyen bağımlılıksız kanca.
- [hata-hafizasi-agent-memory](https://github.com/vandrak/hata-hafizasi-agent-memory): Ajanlar için yerel hata hafızası: hata, kök neden ve çözümü kaydeder, aynı hata dönünce gösterir.
- [oturum-devir-agent-handoff](https://github.com/vandrak/oturum-devir-agent-handoff): Bir ajan oturumunun kaldığı yerden başka oturumun ya da aracın HANDOFF.md ile devam etmesi.
- [t3-orkestra-multi-agent](https://github.com/vandrak/t3-orkestra-multi-agent): Maliyet bilinçli çok ajanlı orkestrasyon: devir kuralları, yedek zincirleri, plan denetimi, worktree şeritleri.
- [skill-evrim-agent-skills](https://github.com/vandrak/skill-evrim-agent-skills): Kanıttan SKILL.md taslağı çıkarır; belirtim, sır ve bağlantı denetimi yapar, sürümlü paket üretir.
- [bayt-kanitli-re-reverse-engineering](https://github.com/vandrak/bayt-kanitli-re-reverse-engineering): Ajanların tersine mühendislik iddialarını (offset, struct, sağlama toplamı) dosya baytlarıyla doğrular.

## Geliştiren

[Süleyman Arif Gürü](https://www.sektorpostasi.com/yazarlar/suleyman-arif-guru/), dijital pazarlama ve SEO uzmanı. Yazılarını [Sektör Postası](https://www.sektorpostasi.com/)'nda yayımlıyor; diğer araçları için [github.com/vandrak](https://github.com/vandrak).

## Lisans

MIT, bkz. `LICENSE`.