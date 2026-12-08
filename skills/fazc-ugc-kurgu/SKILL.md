---
name: fazc-ugc-kurgu
description: 3 kanalli (derin, puki, yetiskin-rehberi) UGC senaryo, hook, referans gorsel ve 0-VRAM montaj akisi (machinas-ugc-studio + ReelCue + Piper + Whisper/tstt).
---

# Faz C UGC & Montaj Akisi

1. **Teardown & Hook:** Ilk 2 saniyede merak uyandiran somut hook cumlesi sec; `turkce_dogallik.py` ile AI kalibi ve anlam kaymasini ele.
2. **Gorsel Istemi (0-VRAM / sd-vk):** Filigransiz temiz dikey arka plan (`z_image_turbo` 9:16) uret; metin/filigran iceren stok klip kullanma.
3. **Senaryo (2B->4B):** `kindi-bonsai-2b` taslak -> `repair_loop` -> `kindi-bonsai-4b` redaksiyon (`<=14` kelime/cumle).
4. **Ses & Montaj:** `Piper tr_TR-dfki-medium` + `loudnorm=-14 LUFS` + `ReelCue` 3-4 kelimelik Safe-Zone `.ass` (alt %20, sag %15 bos) + `.mp4 -> .json -> .qa.md` sirasi. Opsiyonel 0-VRAM arka plan muzigi icin `walzer`, 3D sahne/arka plan deneyi icin `threejs-cinematic`, TR ses/altyazi dogrulamasi icin `speech.cpp` (`qwen3-asr-0.6b`) kullan.
5. **Tasarruf & Guvenlik:** QA kareleri hafif JPEG (`-q:v 6`) + `bg_hash` icerik-hash dogrulamali uretilir. Onaysiz `--gercek` yasak; `~/.config/yayin-hatti/` okunmaz.
