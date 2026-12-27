"""The files that go to GitHub: what is sent holds no private values, and show.sh prints it."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import fake_swu  # also makes sloth_pipeline importable
from sloth_pipeline.steps.step8_report.make_report import TITLES, make_report
from sloth_pipeline.steps.step8_report.write_report_files import _WORKFLOWS, write_report_files
from sloth_pipeline.tools.github.make_actions_page_url import make_actions_page_url

FAKE_VALUES = [(fake_swu.PWHASH, "<password-hash>"), ("alice", "<user>")]


class TestWriteReportFiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name)

    def write(self, **parts):
        write_report_files(self.dest, make_report("ci", "ID", "c0ffee", parts), FAKE_VALUES)

    def show(self, part):
        return subprocess.run(["bash", "show.sh", part], cwd=self.dest, capture_output=True,
                              text=True)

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
        self.assertEqual(self.show("build").returncode, 1)

    def test_show(self):
        self.write(build=(True, "one\n::error::two\n"), **{"gate1-dev": (False, "bad\n")})
        good, bad = self.show("build"), self.show("gate1-dev")
        self.assertEqual((good.returncode, bad.returncode), (0, 1))
        first, *log, last = good.stdout.splitlines()
        self.assertEqual(log, ["one", "::error::two"])
        self.assertEqual(first, "::stop-commands::" + last.strip(":"))

    def test_every_part_has_a_step(self):
        workflows = "".join(path.read_text() for path in sorted(_WORKFLOWS.glob("*.yml")))
        for part, title in TITLES.items():
            self.assertIn(f"run: bash show.sh {part}\n", workflows)
            self.assertIn(title, workflows)

    def test_the_state_goes_with_the_result(self):
        good, bad = {"delivery": (True, "")}, {"delivery": (False, "")}
        for parts, finished, state in ((good, True, "success"), (good, False, "pending"),
                                       (bad, True, "failure"), (bad, False, "failure")):
            self.assertEqual(make_report("cd", "ID", "c0ffee", parts, finished).state, state)

    def test_actions_page(self):
        page = "https://github.com/o/r/actions?query=branch%3Aci-log"
        for url in ("https://github.com/o/r.git", "https://github.com/o/r",
                    "git@github.com:o/r.git"):
            self.assertEqual(make_actions_page_url(url, "ci-log"), page)
        self.assertEqual(make_actions_page_url("/tmp/r.git", "ci-log"), "branch ci-log")


if __name__ == "__main__":
    unittest.main()
