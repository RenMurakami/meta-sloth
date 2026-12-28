"""The files that go to GitHub: what is sent holds no private values."""

import tempfile
import unittest
from pathlib import Path

from shared import fake_swu  # also makes sloth_pipeline importable
from sloth_pipeline.steps.step8_report.content.make_report import make_report
from sloth_pipeline.steps.step8_report.upload.write_report_files import write_report_files

FAKE_VALUES = [(fake_swu.PWHASH, "<password-hash>"), ("alice", "<user>")]


class TestWriteReportFiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name)

    def write(self, **parts):
        write_report_files(self.dest, make_report("ci", "ID", "c0ffee", parts), FAKE_VALUES)

    def test_summary_shows_which_part_failed(self):
        self.write(build=(True, "built\n"), **{"gate1-prod": (False, "FAIL  slots\n")})
        summary = (self.dest / "summary.md").read_text()
        self.assertIn("| Build | ✅ |\n| Gate 1: sloth-image | ❌ |", summary)

    def test_private_values_are_in_no_file(self):
        log = f"ERROR: usermod -p '{fake_swu.PWHASH}' in /home/alice\n"
        self.write(build=(False, log), **{"gate1-prod": (True, log)})
        for path in self.dest.rglob("*"):
            if path.is_file():
                self.assertNotIn(fake_swu.PWHASH, path.read_text(), path.name)
                self.assertNotIn("alice", path.read_text(), path.name)
        self.assertIn("<password-hash>", (self.dest / "summary.md").read_text())

    def test_log_with_leftovers_is_not_sent(self):
        fake_values = [("secret-name", "<pc-name>")]
        # Glued to other letters, so mask_private_values() does not see a whole word.
        parts = {"build": (False, "a\nxsecret-namex\n")}
        write_report_files(self.dest, make_report("ci", "ID", "c0ffee", parts), fake_values)
        text = (self.dest / "build.txt").read_text()
        self.assertIn("This log is not shown", text)
        self.assertIn("pc-name", text)
        for path in self.dest.rglob("*.*"):
            if path.is_file():
                self.assertNotIn("secret-name", path.read_text())
        self.assertEqual((self.dest / "build.status").read_text(), "1\n")

    def test_the_state_goes_with_the_result(self):
        good, bad = {"delivery": (True, "")}, {"delivery": (False, "")}
        for parts, finished, state in ((good, True, "success"), (good, False, "pending"),
                                       (bad, True, "failure"), (bad, False, "failure")):
            self.assertEqual(make_report("cd", "ID", "c0ffee", parts, finished).state, state)
