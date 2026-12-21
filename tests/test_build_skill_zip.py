"""Tests for scripts/build_skill_zip.py. Temp folders only, no network.

    python -m unittest discover -s tests
"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import build_skill_zip as bsz  # noqa: E402


class PublishTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "repo"
        self.target = self.root.parent / "installed"
        patcher = mock.patch.multiple(
            bsz, ROOT=self.root, SKILLS_DIR=self.root / "skills", DIST_DIR=self.root / "dist"
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        self.add_skill("alpha", "name: alpha\ndescription: First\npersona: true\n")
        self.add_skill("beta", "name: beta\ndescription: Second\n")
        self.write("alpha/references/notes.md", "notes")
        self.write("alpha/evals/evals.json", "{}")

    def write(self, rel, text):
        path = self.root / "skills" / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def add_skill(self, folder, frontmatter):
        self.write(f"{folder}/SKILL.md", f"---\n{frontmatter}---\n\n# Body\n")

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = bsz.main([str(a) for a in args])
        return code, out.getvalue()

    def snapshot(self, folder):
        return {
            p.relative_to(folder).as_posix(): p.read_bytes() if p.is_file() else None
            for p in folder.rglob("*")
        }

    def symlink(self, link, to):
        try:
            os.symlink(to, link, target_is_directory=True)
        except OSError as err:  # Windows without developer mode
            self.skipTest(f"cannot create symlinks: {err}")

    # --all

    def test_all_builds_every_skill_in_the_upload_layout(self):
        code, _ = self.run_main("--all")
        self.assertEqual(code, 0)
        dist = self.root / "dist"
        self.assertEqual(sorted(p.name for p in dist.iterdir()), ["alpha.zip", "beta.zip"])
        with zipfile.ZipFile(dist / "alpha.zip") as zf:
            self.assertEqual(zf.namelist(), ["alpha/SKILL.md", "alpha/references/notes.md"])
            self.assertNotIn(b"persona", zf.read("alpha/SKILL.md"))

    def test_same_input_gives_identical_zips(self):
        self.run_main("--all")
        first = self.snapshot(self.root / "dist")
        for path in (self.root / "skills").rglob("*"):
            os.utime(path, (1_000_000_000, 1_000_000_000))
        self.run_main("--all")
        self.assertEqual(self.snapshot(self.root / "dist"), first)

    def test_bad_skills_are_refused_and_good_ones_still_built(self):
        self.add_skill("no-name", "description: x\n")
        self.add_skill("no-description", "name: no-description\n")
        self.add_skill("empty-description", "name: empty-description\ndescription:\n")
        self.add_skill("wrong-folder", "name: other\ndescription: x\n")
        self.write("no-frontmatter/SKILL.md", "# Body\n")
        code, out = self.run_main("--all")
        self.assertEqual(code, 1)
        self.assertEqual(sorted(p.name for p in (self.root / "dist").iterdir()), ["alpha.zip", "beta.zip"])
        self.assertIn("Refused no-name: SKILL.md frontmatter has no 'name'", out)
        self.assertIn("Refused no-description: SKILL.md frontmatter has no 'description'", out)
        self.assertIn("Refused empty-description: SKILL.md frontmatter has no 'description'", out)
        self.assertIn("Refused wrong-folder: SKILL.md name 'other' differs", out)
        self.assertIn("Refused no-frontmatter: SKILL.md has no frontmatter", out)

    def test_one_skill_can_still_be_built_alone(self):
        code, _ = self.run_main("beta")
        self.assertEqual(code, 0)
        self.assertEqual([p.name for p in (self.root / "dist").iterdir()], ["beta.zip"])

    # --install

    def test_install_new_then_same(self):
        code, out = self.run_main("--install", self.target)
        self.assertEqual(code, 0)
        self.assertIn("new      alpha", out)
        self.assertEqual(sorted(p.name for p in self.target.iterdir()), ["alpha", "beta"])
        self.assertFalse((self.target / "alpha/evals").exists())
        self.assertEqual(
            (self.target / "alpha/SKILL.md").read_bytes(),
            (self.root / "skills/alpha/SKILL.md").read_bytes(),
        )
        code, out = self.run_main("--install", self.target)
        self.assertEqual(code, 0)
        self.assertEqual(out, "same     alpha\nsame     beta\n")

    def test_pycache_in_an_installed_copy_is_not_a_difference(self):
        self.run_main("--install", self.target)
        (self.target / "alpha/__pycache__").mkdir()
        (self.target / "alpha/__pycache__/x.pyc").write_text("x")
        self.assertEqual(self.run_main("--install", self.target, "--check")[0], 0)

    def test_differing_copy_is_left_alone_without_force(self):
        self.run_main("--install", self.target)
        (self.target / "alpha/SKILL.md").write_text("edited")
        before = self.snapshot(self.target)
        code, out = self.run_main("--install", self.target)
        self.assertEqual(code, 1)
        self.assertIn("differs  alpha", out)
        self.assertEqual(self.snapshot(self.target), before)

    def test_extra_file_counts_as_differs(self):
        self.run_main("--install", self.target)
        (self.target / "beta/extra.md").write_text("mine")
        self.assertIn("differs  beta", self.run_main("--install", self.target)[1])

    def test_force_keeps_the_old_copy(self):
        self.run_main("--install", self.target)
        (self.target / "alpha/SKILL.md").write_text("edited")
        (self.target / "alpha/extra.md").write_text("mine")
        code, _ = self.run_main("--install", self.target, "--force")
        self.assertEqual(code, 0)
        (replaced,) = self.target.glob(".replaced-*")
        self.assertEqual([p.name for p in replaced.iterdir()], ["alpha"])
        self.assertEqual((replaced / "alpha/SKILL.md").read_text(), "edited")
        self.assertEqual((replaced / "alpha/extra.md").read_text(), "mine")
        self.assertEqual(self.run_main("--install", self.target, "--check")[0], 0)
        self.assertEqual(list(self.target.glob(".installing-*")), [])

    def test_two_forced_installs_in_one_second_keep_both_old_copies(self):
        self.run_main("--install", self.target)
        with mock.patch.object(bsz, "datetime") as clock:
            clock.now.return_value = datetime(2026, 1, 2, 3, 4, 5)
            for text in ("one", "two"):
                (self.target / "alpha/SKILL.md").write_text(text)
                self.run_main("--install", self.target, "--force")
        kept = sorted(p.read_text() for p in self.target.glob(".replaced-*/alpha/SKILL.md"))
        self.assertEqual(kept, ["one", "two"])

    def test_check_changes_nothing(self):
        code, out = self.run_main("--install", self.target, "--check")
        self.assertEqual(code, 1)
        self.assertEqual(out, "new      alpha\nnew      beta\n")
        self.assertFalse(self.target.exists())

        self.run_main("--install", self.target)
        (self.target / "alpha/SKILL.md").write_text("edited")
        before = self.snapshot(self.target)
        code, out = self.run_main("--install", self.target, "--check")
        self.assertEqual((code, out), (1, "differs  alpha\nsame     beta\n"))
        self.assertEqual(self.snapshot(self.target), before)

    def test_other_skills_are_never_touched(self):
        other = self.target / "not-ours"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_text("theirs")
        before = self.snapshot(other)
        _, out = self.run_main("--install", self.target, "--force")
        self.assertEqual(self.snapshot(other), before)
        self.assertNotIn("not-ours", out)

    def test_bad_skill_is_not_installed(self):
        self.add_skill("wrong-folder", "name: other\ndescription: x\n")
        code, out = self.run_main("--install", self.target)
        self.assertEqual(code, 1)
        self.assertIn("refused  wrong-folder", out)
        self.assertEqual(sorted(p.name for p in self.target.iterdir()), ["alpha", "beta"])

    def test_symlinked_skill_is_refused_even_with_force(self):
        elsewhere = self.root.parent / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / "SKILL.md").write_text("theirs")
        self.target.mkdir()
        self.symlink(self.target / "alpha", elsewhere)
        self.symlink(self.target / "beta", self.root.parent / "missing")  # dangling
        code, out = self.run_main("--install", self.target, "--force")
        self.assertEqual(code, 1)
        self.assertIn("refused  alpha", out)
        self.assertIn("refused  beta", out)
        self.assertEqual(self.snapshot(elsewhere), {"SKILL.md": b"theirs"})
        self.assertTrue((self.target / "alpha").is_symlink())
        self.assertFalse((self.root.parent / "missing").exists())

    def test_symlinked_target_or_parent_is_refused(self):
        real = self.root.parent / "real"
        real.mkdir()
        self.symlink(self.target, real)
        for target in (self.target, self.target / "skills"):
            code, out = self.run_main("--install", target, "--force")
            self.assertEqual(code, 1)
            self.assertIn("symlink", out)
        self.assertEqual(list(real.iterdir()), [])

    def test_symlink_inside_a_copy_is_not_written_through(self):
        self.run_main("--install", self.target)
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "notes.md").write_text("notes")
        refs = self.target / "alpha/references"
        (refs / "notes.md").unlink()
        refs.rmdir()
        self.symlink(refs, outside)
        self.write("alpha/references/notes.md", "new notes")
        code, _ = self.run_main("--install", self.target, "--force")
        self.assertEqual(code, 0)
        self.assertEqual((outside / "notes.md").read_text(), "notes")
        self.assertFalse(refs.is_symlink())
        self.assertEqual((refs / "notes.md").read_text(), "new notes")

    def test_own_skills_folder_is_refused(self):
        before = self.snapshot(self.root / "skills")
        code, _ = self.run_main("--install", self.root / "skills", "--force")
        self.assertEqual(code, 1)
        self.assertEqual(self.snapshot(self.root / "skills"), before)

    def test_check_and_force_need_install(self):
        for flag in ("--check", "--force"):
            with self.assertRaises(SystemExit):
                self.run_main("--all", flag)


if __name__ == "__main__":
    unittest.main()
