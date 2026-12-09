import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
import kur  # noqa: E402


class InstallerTest(unittest.TestCase):
    def test_folders_per_tool(self):
        home, project = Path("/h"), Path("/p")
        expected = {"claude": ".claude/skills", "codex": ".agents/skills", "gemini": ".gemini/skills",
                    "opencode": ".config/opencode/skills", "cursor": ".cursor/skills", "copilot": ".copilot/skills",
                    "antigravity": ".gemini/config/skills", "agents": ".agents/skills"}
        for name, relative in expected.items():
            self.assertEqual(kur.target_dir(name, home), home / relative)
        self.assertEqual(kur.target_dir("copilot", home, project), project / ".github/skills")
        self.assertEqual(kur.target_dir("opencode", home, project), project / ".opencode/skills")
        self.assertEqual(kur.target_dir("codex", home, project), project / ".agents/skills")
        with self.assertRaises(ValueError):
            kur.target_dir("emacs", home)

    def test_install_copy_skip_overwrite_backup(self):
        with tempfile.TemporaryDirectory(prefix="kur test ") as tmp:
            home = Path(tmp)
            self.assertEqual(kur.main(["--hedef", "codex,agents,claude"], home=str(home)), 0)
            skills = [p.name for p in kur.find_skills(ROOT)]
            self.assertTrue(skills)
            for name in skills:
                self.assertTrue((home / ".agents/skills" / name / "SKILL.md").is_file())
                self.assertTrue((home / ".claude/skills" / name / "SKILL.md").is_file())
            marker = home / ".claude/skills" / skills[0] / "SKILL.md"
            marker.write_text("local edit", encoding="utf-8")
            kur.main(["--hedef", "claude"], home=str(home))
            self.assertEqual(marker.read_text(encoding="utf-8"), "local edit")  # not replaced
            kur.main(["--hedef", "claude", "--overwrite"], home=str(home))
            self.assertNotEqual(marker.read_text(encoding="utf-8"), "local edit")
            self.assertEqual((home / ".claude/skills-yedek" / skills[0] / "SKILL.md")
                             .read_text(encoding="utf-8"), "local edit")  # old copy kept
            self.assertFalse((home / ".claude/skills" / (skills[0] + ".bak")).exists())

    def test_dry_run_project_scope_and_bad_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(kur.main(["--hedef", "all", "--proje", tmp, "--kuru"], home=tmp), 0)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            self.assertEqual(kur.main(["--hedef", "all", "--proje", tmp], home=tmp), 0)
            self.assertTrue((Path(tmp) / ".github/skills").is_dir())
            self.assertEqual(kur.main(["--hedef", "vim"], home=tmp), 2)


if __name__ == "__main__":
    unittest.main()
