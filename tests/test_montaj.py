import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "skills/kisa-video-kurgu/scripts"
sys.path.insert(0, str(SCRIPTS))
from montaj import ass_text, ass_time, chunk_script, parse_srt, timings  # noqa: E402


class UnitTest(unittest.TestCase):
    def test_chunks_respect_limit_and_punctuation(self):
        chunks = chunk_script("Bunu biliyor muydun? Kediler günün çoğunu uyuyarak geçirir, sessizce.")
        self.assertTrue(all(len(c.split()) <= 4 for c in chunks))
        self.assertEqual(chunks[0], "Bunu biliyor muydun?")
        self.assertEqual(chunks[-1], "sessizce.")

    def test_timings_cover_duration(self):
        result = timings(["a", "bbb"], 8.0)
        self.assertEqual([(r[0], r[1]) for r in result], [(0.0, 2.0), (2.0, 8.0)])

    def test_srt_is_parsed_and_clipped(self):
        srt = ("1\r\n00:00:00,500 --> 00:00:02,000\r\n<i>İlk</i> satır\r\ndevamı\r\n\r\n"
               "2\r\n00:00:02.000 --> 00:00:09.000\r\nSon\r\n\r\n3\r\n00:00:09,000 --> 00:00:10,000\r\nDışarıda\r\n")
        self.assertEqual(parse_srt(srt, 4.0), [(0.5, 2.0, "İlk satır devamı"), (2.0, 4.0, "Son")])
        for bad in ("düz metin", "00:00:02,000 --> 00:00:01,000\nters"):
            with self.assertRaises(ValueError):
                parse_srt(bad, 4.0)

    def test_ass_helpers(self):
        self.assertEqual(ass_time(3661.5), "1:01:01.50")
        self.assertNotIn("{", ass_text("{\\b1}x"))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
class RenderTest(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory(prefix="ugc test ") as tmp:
            d = Path(tmp)
            sources = (("bg.png", ["color=c=teal:s=640x360", "-frames:v", "1"]),
                       ("voice.wav", ["sine=f=300:d=3"]), ("music.wav", ["sine=f=500:d=1"]))
            for name, source in sources:
                subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", *source, str(d / name)],
                               check=True)
            (d / "script.txt").write_text("Kısa bir deneme cümlesi. İkinci cümle burada.", encoding="utf-8")
            command = [sys.executable, str(SCRIPTS / "montaj.py"), "--background", str(d / "bg.png"),
                       "--voice", str(d / "voice.wav"), "--music", str(d / "music.wav"),
                       "--script", str(d / "script.txt"), "--hook", "Deneme: şğüİ", "--out", str(d / "out.mp4")]
            result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            info = json.loads((d / "out.json").read_text(encoding="utf-8"))
            self.assertAlmostEqual(info["duration_s"], 3.0, delta=0.2)
            self.assertEqual(len(list(d.glob("out.qa*.jpg"))), 3)
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)  # no silent overwrite
            (d / "new.json").write_text("keep me", encoding="utf-8")
            other = [*command[:-1], str(d / "new.mp4")]
            self.assertEqual(subprocess.run(other, capture_output=True).returncode, 1)  # sidecar is protected
            self.assertEqual((d / "new.json").read_text(encoding="utf-8"), "keep me")
            percent = [*command[:-1], str(d / "100%d.mp4")]
            self.assertEqual(subprocess.run(percent, capture_output=True).returncode, 0)
            self.assertTrue((d / "100%d.qa2.jpg").exists())
            (d / "voice.srt").write_text("1\n00:00:00,000 --> 00:00:02,500\nTek altyazı\n", encoding="utf-8")
            at = command.index("--script")
            command[at:at + 2] = ["--srt", str(d / "voice.srt")]
            result = subprocess.run([*command, "--overwrite"], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            info = json.loads((d / "out.json").read_text(encoding="utf-8"))
            self.assertEqual((info["captions"], info["timing"]), (1, "srt"))


if __name__ == "__main__":
    unittest.main()
