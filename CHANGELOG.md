# Changelog

Biçim [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) ile uyumludur. · Format follows Keep a Changelog.

## [1.1.0] - 2026-12-25

### Eklendi · Added
- `montaj.py --words-json ses.json`: Whisper (`segments[].words[]`) ya da düz `[{"word","start","end"}]` kelime zamanlamasını okur; `--highlight` gerçek kelime başlangıç/bitişleriyle yazılır ve özet `"timing": "words_json"` olur. · Reads Whisper or flat word timestamps for exact highlight timing.
- `montaj.py --duck`: müzik varken `sidechaincompress=threshold=0.03:ratio=6:attack=25:release=350` ile konuşma sırasında müziği otomatik kısar; özet `"duck"` alanı. · Sidechain music ducking.
- `montaj.py batch --workers N`: `ThreadPoolExecutor` ile N videoyu paralel render eder (varsayılan 1); `ffmpeg -filters` çıktısı süreç içinde önbelleklenir. · Parallel batch rendering and cached filter listing.
- `sessizlik_kes.py`: filtre grafı geçici dosyaya yazılıp ffmpeg'e `-/filter_complex` (FFmpeg 7+) ya da eski sürümlerde `-filter_complex_script` ile verilir; 20K/32K komut satırı sınırı kalkar. · Filtergraph passed in a file, removing the command-line length limit.

### Değişti · Changed
- `batch` iş durum satırları işler bittikten sonra sırayla basılır; hata kodu davranışı aynıdır.

## [1.0.0] - 2026-12-10

İlk açık sürüm. · First public release.

### Eklendi · Added
- `montaj.py --highlight`: konuşulan kelimeyi renklendirir (isim ya da `#RRGGBB`); zamanlama her altyazı içinde kelime uzunluğuna göre tahmin edilir. · Tints the word being spoken; timing is estimated per caption.
- `montaj.py --fit cover|blur`, `--focus-x`, `--focus-y`: yatay kaynaklar için kadraj. `blur` görüntünün tamamını bulanık bir kopyanın üstüne koyar. · Framing for landscape sources.
- `montaj.py --cover`: başlığın göründüğü anda `<çıktı>.cover.jpg` kapak karesi. · Thumbnail frame.
- `montaj.py batch jobs.json`: bir JSON dosyasından çok sayıda video; hatalı iş diğerlerini durdurmaz. · Batch rendering.
- `scripts/sahne_algila.py`: sahne kesimlerini ve en uzun planı listeler. · Scene-cut listing.
- `--version` ve özet `.json` dosyasında `fit`, `highlight`, `cover` alanları. · Version flag and extra summary fields.

### Mevcut özellikler · Already in this release
- `montaj.py`: 9:16 kurgu, güvenli alanda altyazı, 3 sn başlık, müzik, -14 LUFS, 3 kontrol karesi, ffprobe çıktı kapısı (çıkış kodu 3), 720p/1080p ön ayarları, düzeltme sözlüğü.
- `sessizlik_kes.py`: uzun sessizlikleri keser.
- `kur.py`: skill'i Claude Code, Codex CLI, Gemini CLI, OpenCode, Cursor, Copilot CLI, Antigravity ve ortak `.agents/skills` klasörüne kurar.
