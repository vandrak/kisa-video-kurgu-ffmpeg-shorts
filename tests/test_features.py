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
from montaj import build_ass, ffmpeg_command, load_words, parse_words, words_to_captions  # noqa: E402
from sessizlik_kes import build_graph, keep_ranges, parse_silences  # noqa: E402


class WordsJsonTest(unittest.TestCase):
    WHISPER = {"segments": [
        {"words": [{"word": " Merhaba", "start": 0.1, "end": 0.6}, {"word": " dünya", "start": 0.7, "end": 1.2}]},
        {"words": [{"word": " burada", "start": 1.3, "end": 1.5}, {"word": " bitti.", "start": 1.6, "end": 2.0}]},
    ]}
    FLAT = [{"word": "Merhaba", "start": 0.1, "end": 0.6}, {"word": "dünya", "start": 0.7, "end": 1.2},
            {"word": "burada", "start": 1.3, "end": 1.5}, {"word": "bitti.", "start": 1.6, "end": 2.0}]

    def test_both_schemas_normalise_to_the_same_words(self):
        expected = [("Merhaba", 0.1, 0.6), ("dünya", 0.7, 1.2), ("burada", 1.3, 1.5), ("bitti.", 1.6, 2.0)]
        self.assertEqual(parse_words(self.WHISPER), expected)
        self.assertEqual(parse_words(self.FLAT), expected)
        with tempfile.TemporaryDirectory() as tmp:
            for name, data in (("w.json", self.WHISPER), ("f.json", self.FLAT)):
                path = Path(tmp, name)
                path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8-sig")
                self.assertEqual(load_words(path), expected)
            bad = Path(tmp, "bad.json")
            bad.write_text("{not json", encoding="utf-8")
            with self.assertRaises(ValueError):
                load_words(bad)

    def test_invalid_word_data_raises(self):
        for bad in ([], {}, {"segments": "x"}, {"segments": [{"words": []}]}, {"segments": [{"words": [1]}]},
                    [{"word": "a", "start": 2, "end": 1}], [{"word": "", "start": 0, "end": 1}],
                    [{"word": "a", "start": "0", "end": 1}], [{"word": "a", "start": 0, "end": None}],
                    [{"word": "a", "start": True, "end": 1}], "text"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                parse_words(bad)

    def test_captions_group_by_max_words_punctuation_and_clip(self):
        words = parse_words(self.WHISPER)
        cues = words_to_captions(words, max_words=3, duration=3.0)
        self.assertEqual([(c[0], c[1], c[2]) for c in cues],
                         [(0.1, 1.5, "Merhaba dünya burada"), (1.6, 2.0, "bitti.")])
        self.assertEqual(cues[0][3], [(0.1, 0.6, "Merhaba"), (0.7, 1.2, "dünya"), (1.3, 1.5, "burada")])
        self.assertEqual(cues[1][3], [(1.6, 2.0, "bitti.")])
        clipped = words_to_captions(words, max_words=4, duration=1.0)
        self.assertEqual([(c[0], c[1], c[2]) for c in clipped], [(0.1, 1.0, "Merhaba dünya")])
        self.assertEqual([(s[0], s[1]) for s in clipped[0][3]], [(0.1, 0.6), (0.7, 1.0)])
        self.assertEqual(words_to_captions(words, max_words=4, duration=0.05), [])

    def test_build_ass_uses_real_word_times(self):
        cues = words_to_captions(parse_words(self.WHISPER), max_words=4, duration=3.0)
        doc = build_ass(cues, "", 3.0, "Arial", "yellow")
        lines = [x for x in doc.splitlines() if x.startswith("Dialogue")]
        self.assertEqual(len(lines), 4)
        self.assertIn(",0:00:00.10,0:00:00.60,", lines[0])
        self.assertIn(",0:00:00.70,0:00:01.20,", lines[1])
        self.assertIn(",0:00:01.30,0:00:01.50,", lines[2])
        self.assertIn("{\\c&H00D4FF&}dünya{\\c}", lines[1])
        self.assertTrue(lines[3].endswith("bitti.{\\c}"))
        self.assertIn(",0:00:01.60,0:00:02.00,", lines[3])
        static = build_ass(cues, "", 3.0, "Arial")
        still = [x for x in static.splitlines() if x.startswith("Dialogue")]
        self.assertEqual(len(still), 1)
        self.assertTrue(still[0].endswith(",Merhaba dünya burada bitti."))
        self.assertIn(",0:00:00.10,0:00:02.00,", still[0])

    def test_duck_command_uses_sidechaincompress_only_when_asked(self):
        args = (Path("bg.png"), Path("v.wav"), Path("m.wav"), Path("out.mp4"), 3.0, -22, Path("c.ass"))
        ducked = ffmpeg_command(*args, duck=True)
        graph = ducked[ducked.index("-filter_complex") + 1]
        self.assertIn("sidechaincompress=threshold=0.03:ratio=6:attack=25:release=350", graph)
        self.assertIn("asplit=2", graph)
        self.assertIn("sidechaincompress", graph)
        plain = ffmpeg_command(*args)
        plain_graph = plain[plain.index("-filter_complex") + 1]
        self.assertNotIn("sidechaincompress", plain_graph)
        self.assertIn("amix=inputs=2", plain_graph)
        self.assertEqual(len(ducked), len(plain))


class CorrectionsTest(unittest.TestCase):
    def test_whole_phrase_longest_first_case_blind(self):
        fixes = {"ay": "iPhone", "ay fon": "iPhone 15", "yeni yıl": "Yeni Yıl"}
        self.assertEqual(apply_corrections("Ay Fon ve ay, yeni yıl! Aylar kalır.", fixes),
                         "iPhone 15 ve iPhone, Yeni Yıl! Aylar kalır.")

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
            (d / "s.srt").write_text(chr(10).join(["1", "00:00:00,000 --> 00:00:01,500", "ay fon burada", ""]),
                                     encoding="utf-8")
            (d / "c.json").write_text('{"replace": {"ay fon": "iPhone 15"}}', encoding="utf-8")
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


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "ffmpeg not installed")
class WordsAndDuckEndToEndTest(unittest.TestCase):
    def make(self, directory):
        d = Path(directory)
        for name, source in (("bg.png", ["color=c=teal:s=640x360", "-frames:v", "1"]),
                             ("voice.wav", ["sine=f=300:d=2"]), ("music.wav", ["sine=f=500:d=1"])):
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", *source, str(d / name)], check=True)
        (d / "whisper.json").write_text(json.dumps(WordsJsonTest.WHISPER, ensure_ascii=False), encoding="utf-8")
        (d / "flat.json").write_text(json.dumps(WordsJsonTest.FLAT, ensure_ascii=False), encoding="utf-8-sig")
        return d

    def run_montaj(self, d, *extra):
        return subprocess.run([sys.executable, str(SCRIPTS / "montaj.py"), "--background", str(d / "bg.png"),
                               "--voice", str(d / "voice.wav"), "--preset", "shorts-720p", *extra],
                              capture_output=True, text=True, encoding="utf-8")

    def test_whisper_words_with_duck_passes_qa(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(tmp)
            done = self.run_montaj(d, "--words-json", str(d / "whisper.json"), "--music", str(d / "music.wav"),
                                   "--duck", "--highlight", "yellow", "--out", str(d / "a.mp4"))
            self.assertEqual(done.returncode, 0, done.stderr)
            info = json.loads((d / "a.json").read_text(encoding="utf-8"))
            self.assertEqual((info["timing"], info["duck"], info["captions"]), ("words_json", True, 1))
            self.assertTrue(all(item["ok"] for item in info["qa_gate"]), info["qa_gate"])

    def test_flat_words_and_bad_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(tmp)
            done = self.run_montaj(d, "--words-json", str(d / "flat.json"), "--out", str(d / "b.mp4"))
            self.assertEqual(done.returncode, 0, done.stderr)
            info = json.loads((d / "b.json").read_text(encoding="utf-8"))
            self.assertEqual((info["timing"], info["duck"]), ("words_json", False))
            self.assertTrue(all(item["ok"] for item in info["qa_gate"]))
            (d / "bad.json").write_text('{"segments": [{"words": [{"word": "x", "start": 2, "end": 1}]}]}',
                                        encoding="utf-8")
            bad = self.run_montaj(d, "--words-json", str(d / "bad.json"), "--out", str(d / "c.mp4"))
            self.assertEqual(bad.returncode, 1, bad.stderr)
            (d / "s.txt").write_text("merhaba", encoding="utf-8")
            clash = self.run_montaj(d, "--words-json", str(d / "flat.json"), "--script", str(d / "s.txt"),
                                    "--out", str(d / "d.mp4"))
            self.assertEqual(clash.returncode, 2)


if __name__ == "__main__":
    unittest.main()
