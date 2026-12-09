import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "skills/kisa-video-kurgu/scripts"
sys.path.insert(0, str(SCRIPTS))
from montaj import (ass_text, ass_time, chunk_script, escape_filter_path, find_tool, has_filter,  # noqa: E402
                    parse_duration, parse_srt, qa_gate, timings)

BS = chr(92)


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


class PortabilityTest(unittest.TestCase):
    def test_escape_windows(self):
        self.assertEqual(escape_filter_path("C:" + BS + "Users" + BS + "Ali Veli" + BS + "x.ass", "win32"),
                         "C" + BS * 2 + ":/Users/Ali Veli/x.ass")
        self.assertEqual(escape_filter_path("D:/a,b/[c];'d.ass", "win32"),
                         "D" + BS * 2 + ":/a" + BS + ",b/" + BS + "[c" + BS + "]" + BS + ";" + BS * 3 + "'d.ass")

    def test_escape_posix_keeps_backslash_as_a_filename_character(self):
        for platform in ("linux", "darwin"):
            self.assertEqual(escape_filter_path("/tmp/a b/çay:1.ass", platform), "/tmp/a b/çay" + BS * 2 + ":1.ass")
            self.assertEqual(escape_filter_path("/x/a" + BS + "b.ass", platform), "/x/a" + BS * 4 + "b.ass")
            self.assertEqual(escape_filter_path("/x/it's [1], 2; ok.ass", platform),
                             "/x/it" + BS * 3 + "'s " + BS + "[1" + BS + "]" + BS + ", 2" + BS + "; ok.ass")

    def test_find_tool(self):
        fake = {"nope": None, "ffmpeg": "/usr/bin/ffmpeg"}.get
        self.assertEqual(find_tool("ffmpeg", {}, fake), "/usr/bin/ffmpeg")
        with self.assertRaises(RuntimeError) as caught:
            find_tool("ffprobe", {}, fake)
        self.assertIn("FFPROBE", str(caught.exception))
        self.assertEqual(find_tool("ffprobe", {"FFPROBE": "/opt/ffprobe"}, lambda name: name), "/opt/ffprobe")
        with self.assertRaises(RuntimeError):
            find_tool("ffprobe", {"FFPROBE": "/no/such/file"}, lambda name: None)

    def test_has_filter_and_duration(self):
        listing = chr(10).join([" T.. ass               V->V       Render ASS subtitles", " ... scale  V->V  Scale", ""])
        self.assertTrue(has_filter(listing, "ass"))
        self.assertFalse(has_filter(listing, "subtitles"))
        for bad in ("N/A", "", "0", "-1", "inf"):
            with self.assertRaises(ValueError):
                parse_duration(bad)
        self.assertEqual(parse_duration("3.5" + chr(10)), 3.5)

    def test_qa_gate_flags_each_problem(self):
        good = {"streams": [{"codec_type": "video", "codec_name": "h264", "pix_fmt": "yuv420p", "width": 720,
                             "height": 1280, "duration": "3.0"},
                            {"codec_type": "audio", "codec_name": "aac", "channels": 2, "duration": "3.0"}],
                "format": {"duration": "3.0"}}
        self.assertTrue(all(ok for ok, _, _ in qa_gate(good, "720x1280", 3.0, 4)))
        def failing(info, size="720x1280", duration=3.0, captions=4):
            return {label for ok, label, _ in qa_gate(info, size, duration, captions) if not ok}
        self.assertEqual(failing(good, size="1080x1920"), {"resolution"})
        self.assertEqual(failing(good, duration=5.0), {"duration"})
        self.assertEqual(failing(good, captions=0), {"captions burned in"})
        mute = {**good, "streams": good["streams"][:1]}
        self.assertEqual(failing(mute), {"audio stream"})
        drift = {**good, "streams": [good["streams"][0], {**good["streams"][1], "duration": "2.0"}]}
        self.assertEqual(failing(drift), {"audio/video length"})
        self.assertIn("resolution", failing({"streams": [], "format": {}}))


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

    def test_special_characters_in_path_and_720p_and_qa_gate(self):
        name = "ugc çay [x],y;'z" if sys.platform == "win32" else "ugc çay [x],y;'z:q"
        with tempfile.TemporaryDirectory(prefix=name) as tmp:
            d = Path(tmp)
            for filename, source in (("bg.png", ["color=c=teal:s=640x360", "-frames:v", "1"]),
                                     ("voice.wav", ["sine=f=300:d=2"])):
                subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", *source, str(d / filename)],
                               check=True)
            (d / "s.txt").write_text("Türkçe karakterler: ğüşiöçİ.", encoding="utf-8")
            base = [sys.executable, str(SCRIPTS / "montaj.py"), "--background", str(d / "bg.png"),
                    "--voice", str(d / "voice.wav"), "--script", str(d / "s.txt"), "--size", "720x1280"]
            result = subprocess.run([*base, "--out", str(d / "o.mp4")], capture_output=True, text=True,
                                    encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            info = json.loads((d / "o.json").read_text(encoding="utf-8"))
            self.assertEqual(info["size"], "720x1280")
            self.assertTrue(all(item["ok"] for item in info["qa_gate"]))
            gate = [sys.executable, str(SCRIPTS / "montaj.py"), "qa", str(d / "o.mp4"), "--duration", "2"]
            self.assertEqual(subprocess.run([*gate, "--size", "720x1280"], capture_output=True).returncode, 0)
            self.assertEqual(subprocess.run(gate, capture_output=True).returncode, 3)  # wrong size fails the gate
            bad_env = {**__import__("os").environ, "FFMPEG": str(d / "missing")}
            self.assertEqual(subprocess.run([*base, "--out", str(d / "p.mp4")], capture_output=True,
                                            env=bad_env).returncode, 1)


if __name__ == "__main__":
    unittest.main()
