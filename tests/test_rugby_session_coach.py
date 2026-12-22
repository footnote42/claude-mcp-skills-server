"""Tests for the text of skills/rugby-session-coach. Temp folders only, no network.

    python -m unittest discover -s tests
"""
import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "rugby-session-coach"
sys.path.insert(0, str(ROOT / "scripts"))
import build_skill_zip as bsz  # noqa: E402

CUE = "**This week you're trying:** "
OFFER = "Reflect on it with the coach (Rugby door), or save a quick record?"
QUESTION = "Any open rugby experiment? Paste its line and I'll put it at the top"


def read(rel):
    return (SKILL / rel).read_text(encoding="utf-8")


def section(text, heading):
    """The text under a ## heading, up to the next one."""
    return re.split(r"^## ", text.split(f"\n## {heading}\n", 1)[1], flags=re.M)[0]


class RugbySkillTest(unittest.TestCase):
    def setUp(self):
        self.skill = read("SKILL.md")
        self.cue = section(self.skill, "The planning cue")
        self.after = section(self.skill, "After a plan or a debrief")

    def example(self, label):
        """The lines of the fenced example that follows a label in the cue section."""
        found = re.search(rf"^{re.escape(label)}:\n\n```\n(.*?)\n```$", self.cue, re.M | re.S)
        self.assertIsNotNone(found, label)
        return found.group(1).splitlines()

    # No retro mode or save path

    def test_no_reflection_mode(self):
        frontmatter = self.skill.split("---")[1]
        self.assertIn('argument-hint: "[plan|capture|periodize] [context]"', frontmatter)
        self.assertNotRegex(frontmatter, r"(?i)retro|reflect|how did the festival go|review training")
        modes = re.findall(r"^- \*\*`(\w+)`\*\*", section(self.skill, "Entry points"), re.M)
        self.assertEqual(modes, ["plan", "capture", "periodize"])

    def test_no_reflection_file_in_the_folder_or_the_zip(self):
        self.assertFalse((SKILL / "references/reflection.md").exists())
        with tempfile.TemporaryDirectory() as tmp:
            patched = mock.patch.multiple(bsz, ROOT=Path(tmp), DIST_DIR=Path(tmp))
            with patched, contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bsz.main(["rugby-session-coach"]), 0)
            with zipfile.ZipFile(Path(tmp) / "rugby-session-coach.zip") as zf:
                self.assertEqual(
                    zf.namelist(),
                    ["rugby-session-coach/SKILL.md", "rugby-session-coach/references/templates.md"],
                )

    def test_nothing_names_the_removed_file(self):
        for path in (*SKILL.rglob("*.md"), *SKILL.rglob("*.json"), ROOT / "README.md"):
            self.assertNotIn("reflection.md", path.read_text(encoding="utf-8"), path.name)

    def test_no_retro_save_path(self):
        filing = section(self.skill, "Filing (`capture`)")
        self.assertNotRegex(filing, r"(?i)retro|reflect")
        self.assertIn("\ntype: playbook\n", filing)
        self.assertNotRegex(read("references/templates.md"), r"(?i)retro|reflection")
        self.assertIn("This skill never writes a retro", self.after)

    def test_reflecting_is_pointed_to_the_reflection_coach(self):
        self.assertIn("Answer in one line", self.after)
        self.assertIn("take the Rugby door", self.after)

    def test_offer_is_made_once(self):
        self.assertEqual(self.skill.count(OFFER), 1)
        self.assertIn("offer once", self.after)
        self.assertIn(OFFER, self.after)
        self.assertIn("A no, or no answer, ends it.", self.after)

    # The planning cue

    def test_cue_with_one_open_experiment(self):
        lines = self.example("One open experiment")
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith(CUE))
        self.assertGreater(len(lines[0]), len(CUE))

    def test_cue_with_three_tries(self):
        first, *tries = self.example("One open experiment with three tries")
        self.assertTrue(first.startswith(CUE))
        self.assertEqual([t[:3] for t in tries], ["1. ", "2. ", "3. "])
        for line in tries:
            self.assertRegex(line, r"^\d\. If .+, I will .+\.$")

    def test_cue_with_none_open(self):
        self.assertIn("\nNone open: show nothing.", self.cue)
        self.assertEqual(self.cue.count(CUE), 2)  # only the two examples with an experiment

    def test_cue_follows_the_open_set_rule(self):
        for text in (
            "`Areas/Personal Development/Reflections/`",
            "Read only",
            "`open_after`",
            "opened since that review",
            "With no review yet",
            "`door: rugby`",
            "`Door: Rugby`",
            "`migrated: true`",
        ):
            self.assertIn(text, self.cue)

    def test_cue_without_the_vault_is_one_optional_question(self):
        self.assertEqual(self.skill.count(QUESTION), 1)
        self.assertIn("one optional question to the first set of planning questions", self.cue)
        self.assertIn("If they skip it, show nothing", self.cue)

    def test_cue_is_at_the_top_of_the_plan_only(self):
        plan, whatsapp = read("references/templates.md").split("## Template 2")
        self.assertLess(plan.index("This week you're trying"), plan.index("# [AGE GROUP] SESSION PLAN"))
        self.assertNotIn("This week you're trying", whatsapp)

    def test_evals_are_valid_json_with_unique_ids(self):
        ids = [e["id"] for e in json.loads(read("evals/evals.json"))["evals"]]
        self.assertEqual(ids, list(range(1, len(ids) + 1)))


if __name__ == "__main__":
    unittest.main()
