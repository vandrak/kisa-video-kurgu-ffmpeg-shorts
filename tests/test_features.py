import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "skills/kisa-video-kurgu/scripts"
sys.path.insert(0, str(SCRIPTS))
from montaj import apply_corrections, load_corrections, load_preset  # noqa: E402
from sessizlik_kes import build_graph, keep_ranges, parse_silences  # noqa: E402


class CorrectionsTest(unittest.TestCase):
    def test_whole_phrase_longest_first_case_blind(self):
        fixes = {"cloud": "Claude", "cloud code": "Claude Code", "iyi gün": "İyi Gün"}
        self.assertEqual(apply_corrections("Cloud Code ve cloud, iyi gün! Clouds kalır.", fixes),
                         "Claude Code ve Claude, İyi Gün! Clouds kalır.")

    def test_replacement_is_literal(self):
        self.assertEqual(apply_corrections("a b", {"a": r"\1 $1 \g<0>"}), r"\1 $1 \g<0> b")

    def test_load_rejects_bad_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "c.json")
            for text in ("[]", '{"replace": []}', '{"replace": {"a": 1}}', '{"replace": {" ": "x"}}'):
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_corrections(path)
            path.write_text('{"replace": {"a": "b"}}', encoding="utf-8-sig")
            self.assertEqual(load_corrections(path), {"a": "b"})

    def test_bundled_presets_load(self):
        self.assertEqual(load_preset("shorts-720p")["size"], "720x1280")
        self.assertEqual(load_preset("shorts-1080p")["size"], "1080x1920")
        with self.assertRaises(ValueError):
            load_preset("no-such-preset")


class SilencePlanTest(unittest.TestCase):
    LOG = ("[silencedetect @ 0x1] silence_start: 1.0\n[silencedetect @ 0x1] silence_end: 3.0 | silence_duration: 2\n"
           "[silencedetect @ 0x1] silence_start: 5.5\n")

    def test_parse_open_ended_silence(self):
        self.assertEqual(parse_silences(self.LOG), [(1.0, 3.0), (5.5, None)])

    def test_keep_ranges_pad_and_merge(self):
        keeps = keep_ranges(parse_silences(self.LOG), 6.0, pad=0.1)
        self.assertEqual([(round(a, 2), round(b, 2)) for a, b in keeps], [(0.0, 1.1), (2.9, 5.6)])
        self.assertEqual(keep_ranges([(1.0, 1.5)], 3.0, pad=0.6), [(0.0, 3.0)])  # pads overlap -> one part
        self.assertEqual(keep_ranges([(0.0, None)], 3.0), [])  # all silence

    def test_graph(self):
        graph = build_graph([(0.0, 1.0), (2.0, 3.0)])
        self.assertTrue(graph.endswith("[a0][a1]concat=n=2:v=0:a=1[a]"))


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
class SilenceCutTest(unittest.TestCase):
    def test_cuts_a_real_gap(self):
        with tempfile.TemporaryDirectory(prefix="sessiz kes ") as tmp:
            d = Path(tmp)
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "sine=f=400:d=1", "-f", "lavfi",
                            "-i", "anullsrc=r=44100:cl=mono:d=2", "-f", "lavfi", "-i", "sine=f=400:d=1",
                            "-filter_complex", "[0][1][2]concat=n=3:v=0:a=1", str(d / "in.wav")], check=True)
            command = [sys.executable, str(SCRIPTS / "sessizlik_kes.py"), str(d / "in.wav"), str(d / "out.wav")]
            result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            seconds = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                            "csv=p=0", str(d / "out.wav")], capture_output=True, text=True).stdout)
            self.assertTrue(1.8 < seconds < 2.7, seconds)
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)  # no silent overwrite
            (d / "bad.wav").write_bytes(b"not audio")
            bad = [*command[:2], str(d / "bad.wav"), str(d / "bad.out.wav")]
            self.assertEqual(subprocess.run(bad, capture_output=True).returncode, 1)

    def test_montaj_preset_and_corrections(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            for name, source in (("bg.png", ["color=c=teal:s=320x180", "-frames:v", "1"]), ("v.wav", ["sine=f=300:d=2"])):
                subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", *source, str(d / name)], check=True)
            (d / "s.srt").write_text(chr(10).join(["1", "00:00:00,000 --> 00:00:01,500", "cloud code burada", ""]),
                                     encoding="utf-8")
            (d / "c.json").write_text('{"replace": {"cloud code": "Claude Code"}}', encoding="utf-8")
            base = [sys.executable, str(SCRIPTS / "montaj.py"), "--background", str(d / "bg.png"), "--voice",
                    str(d / "v.wav"), "--srt", str(d / "s.srt"), "--corrections", str(d / "c.json")]
            result = subprocess.run([*base, "--preset", "shorts-720p", "--out", str(d / "a.mp4")],
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads((d / "a.json").read_text(encoding="utf-8"))["size"], "720x1280")
            result = subprocess.run([*base, "--preset", "shorts-720p", "--size", "1080x1920", "--out", str(d / "b.mp4")],
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(json.loads((d / "b.json").read_text(encoding="utf-8"))["size"], "1080x1920")
            self.assertEqual(subprocess.run([*base, "--preset", "nope", "--out", str(d / "c.mp4")],
                                            capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
