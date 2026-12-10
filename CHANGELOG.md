# Changelog

Biçim [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) ile uyumludur. · Format follows Keep a Changelog.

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
