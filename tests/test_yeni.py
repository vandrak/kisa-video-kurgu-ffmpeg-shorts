import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).parents[1] / "skills/kisa-video-kurgu/scripts"
sys.path.insert(0, str(SCRIPTS))
from montaj import ass_color, build_ass, frame_filter, job_to_argv, word_spans  # noqa: E402
from sahne_algila import parse_cuts, shots  # noqa: E402

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


class HighlightTest(unittest.TestCase):
    def test_colour_names_hex_and_bgr_order(self):
        self.assertEqual(ass_color("#FF0000"), "&H0000FF&")  # red in BGR
        self.assertEqual(ass_color("yellow"), "&H00D4FF&")
        with self.assertRaises(ValueError):
            ass_color("not-a-colour")

    def test_word_spans_cover_the_cue_in_order(self):
        spans = word_spans(2.0, 4.0, "bir iki üçüncü")
        self.assertEqual([w for _a, _b, w in spans], ["bir", "iki", "üçüncü"])
        self.assertAlmostEqual(spans[0][0], 2.0)
        self.assertAlmostEqual(spans[-1][1], 4.0)
        self.assertTrue(all(a[1] == b[0] or abs(a[1] - b[0]) < 1e-9 for a, b in zip(spans, spans[1:])))
        self.assertEqual(word_spans(0, 1, "   "), [])

    def test_build_ass_one_event_per_word_with_one_tinted(self):
        doc = build_ass([(0.0, 2.0, "iki kelime")], "", 2.0, "Arial", "#00FF00")
        lines = [x for x in doc.splitlines() if x.startswith("Dialogue")]
        self.assertEqual(len(lines), 2)
        self.assertIn("{\\c&H00FF00&}iki{\\c} kelime", lines[0])
        self.assertIn("iki {\\c&H00FF00&}kelime{\\c}", lines[1])
        self.assertIn(",0:00:02.00,", lines[1])  # last word lasts to the end of the cue

    def test_without_highlight_output_is_unchanged(self):
        doc = build_ass([(0.0, 2.0, "iki kelime")], "Başlık", 5.0, "Arial")
        lines = [x for x in doc.splitlines() if x.startswith("Dialogue")]
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].endswith(",Caption,,0,0,0,,iki kelime"))


class FrameTest(unittest.TestCase):
    def test_default_crop_is_centred_and_unchanged(self):
        self.assertEqual(frame_filter(1080, 1920),
                         "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[base];")

    def test_focus_moves_the_crop_window(self):
        self.assertIn("crop=720:1280:(iw-720)*0.000:(ih-1280)*0.500", frame_filter(720, 1280, "cover", (0.0, 0.5)))

    def test_blur_fit_overlays_a_whole_picture_on_a_blurred_copy(self):
        graph = frame_filter(720, 1280, "blur")
        self.assertIn("boxblur", graph)
        self.assertIn("force_original_aspect_ratio=decrease", graph)
        self.assertTrue(graph.endswith("[base];"))


class JobTest(unittest.TestCase):
    def test_job_to_argv_resolves_paths_and_flags(self):
        argv = job_to_argv({"background": "bg.mp4", "voice": os.path.abspath("v.wav"), "out": "o/a.mp4", "music_db": -20,
                            "cover": True, "hook": "Merhaba", "highlight": None, "preset": "shorts-720p"},
                           "/work", {"fit": "blur"}, overwrite=True)
        self.assertEqual(argv[argv.index("--background") + 1], str(Path("/work") / "bg.mp4"))
        self.assertEqual(argv[argv.index("--voice") + 1], os.path.abspath("v.wav"))
        self.assertEqual(argv[argv.index("--music-db") + 1], "-20")
        self.assertEqual(argv[argv.index("--preset") + 1], "shorts-720p")  # a bundled preset name stays a name
        self.assertEqual(argv[argv.index("--fit") + 1], "blur")
        self.assertIn("--cover", argv)
        self.assertIn("--overwrite", argv)
        self.assertNotIn("--highlight", argv)
        with self.assertRaises(ValueError):
            job_to_argv({"--evil": "x"}, "/work")


class SceneTest(unittest.TestCase):
    def test_parse_cuts_and_shots(self):
        log = "[Parsed_showinfo_1] n: 0 pts: 60 pts_time:2.0 ...\n[Parsed_showinfo_1] n: 1 pts_time:2.0\nx pts_time:5.5 y"
        self.assertEqual(parse_cuts(log), [2.0, 5.5])
        self.assertEqual(shots([2.0, 5.5], 8.0), [(0.0, 2.0), (2.0, 5.5), (5.5, 8.0)])
        self.assertEqual(shots([], 3.0), [(0.0, 3.0)])


@unittest.skipUnless(HAS_FFMPEG, "ffmpeg not installed")
class EndToEndTest(unittest.TestCase):
    def make(self, directory):
        d = Path(directory)
        run = lambda *a: subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *a], check=True)  # noqa: E731
        run("-f", "lavfi", "-i", "color=c=red:s=320x180:d=1:r=30", "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=1:r=30",
            "-filter_complex", "[0][1]concat=n=2:v=1:a=0", str(d / "wide.mp4"))
        run("-f", "lavfi", "-i", "sine=f=300:d=2", str(d / "v.wav"))
        (d / "s.txt").write_text("bu bir deneme metni olsun", encoding="utf-8")
        return d

    def test_scene_detection_finds_the_colour_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(tmp)
            done = subprocess.run([sys.executable, str(SCRIPTS / "sahne_algila.py"), str(d / "wide.mp4"), "--json"],
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, 0, done.stderr)
            report = json.loads(done.stdout)
            self.assertEqual(len(report["cuts_s"]), 1)
            self.assertAlmostEqual(report["cuts_s"][0], 1.0, delta=0.1)
            bad = subprocess.run([sys.executable, str(SCRIPTS / "sahne_algila.py"), str(d / "nope.mp4")],
                                 capture_output=True)
            self.assertEqual(bad.returncode, 1)

    def test_blur_highlight_focus_and_cover(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(tmp)
            base = [sys.executable, str(SCRIPTS / "montaj.py"), "--background", str(d / "wide.mp4"), "--voice",
                    str(d / "v.wav"), "--script", str(d / "s.txt"), "--preset", "shorts-720p", "--hook", "Merhaba"]
            result = subprocess.run([*base, "--fit", "blur", "--highlight", "yellow", "--cover", "--out",
                                     str(d / "a.mp4")], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            info = json.loads((d / "a.json").read_text(encoding="utf-8"))
            self.assertEqual((info["fit"], info["highlight"], info["cover"]), ("blur", "yellow", "a.cover.jpg"))
            self.assertTrue(all(c["ok"] for c in info["qa_gate"]))
            self.assertEqual((d / "a.cover.jpg").read_bytes()[:3], b"\xff\xd8\xff")
            result = subprocess.run([*base, "--focus-x", "0", "--out", str(d / "b.mp4")],
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            for flags in (["--focus-x", "2"], ["--highlight", "nope"], ["--fit", "zoom"]):
                bad = subprocess.run([*base, *flags, "--out", str(d / "c.mp4")], capture_output=True)
                self.assertEqual(bad.returncode, 2, flags)

    def test_batch_runs_every_job_and_reports_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self.make(tmp)
            jobs = {"defaults": {"background": "wide.mp4", "voice": "v.wav", "script": "s.txt", "preset": "shorts-720p"},
                    "jobs": [{"out": "out/one.mp4", "hook": "Bir"},
                             {"out": "out/two.mp4", "fit": "blur"},
                             {"out": "out/bad.mp4", "voice": "missing.wav"}]}
            (d / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
            done = subprocess.run([sys.executable, str(SCRIPTS / "montaj.py"), "batch", str(d / "jobs.json")],
                                  capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
            self.assertIn("2 of 3 videos rendered cleanly", done.stdout)
            self.assertTrue((d / "out/one.mp4").is_file() and (d / "out/two.mp4").is_file())
            self.assertFalse((d / "out/bad.mp4").exists())
            (d / "empty.json").write_text("[]", encoding="utf-8")
            empty = subprocess.run([sys.executable, str(SCRIPTS / "montaj.py"), "batch", str(d / "empty.json")],
                                   capture_output=True)
            self.assertEqual(empty.returncode, 1)


if __name__ == "__main__":
    unittest.main()
