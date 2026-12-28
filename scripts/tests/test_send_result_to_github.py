"""Sending a report: what GitHub gets, and what happens if it does not take it."""

import base64
import contextlib
import getpass
import gzip
import io
import random
import unittest

from fake_github import TestCaseGithub
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step8_report import make_report, send_result_to_github
from sloth_pipeline.steps.step8_report._pack_report_files import pack_report_files


class TestSendResultToGithub(TestCaseGithub):
    def send(self, log="fine\n"):
        return send_result_to_github(Settings(), make_report("ci", "ID", "c0ffee",
                                                             {"build": (True, log)}))

    def test_github_refuses_it(self):
        """The program goes on, and says why nothing was sent."""
        self.fake_api.problem = 404
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertFalse(self.send())
        self.assertIn("was not sent to GitHub.  GitHub refused actions/workflows/show-ci-result.yml", out.getvalue())

    def test_long_log_loses_its_start(self):
        """Random text, because gzip makes a log much smaller."""
        fake_log = "".join(f"{random.getrandbits(256):x}\n" for _ in range(9000))
        self.assertTrue(self.send(fake_log + "ERROR: the last line\n"))
        text = self.sent("build.txt")
        self.assertTrue(text.startswith("(The start is left out here."))
        self.assertTrue(text.endswith("\nERROR: the last line\n"))
        self.assertIn(text.splitlines()[1] + "\n", fake_log)  # a whole line
        self.assertGreater(len(text), 30_000)

    def test_other_files_that_are_too_long(self):
        """That cannot happen now.  GitHub would refuse it, but the program must go on."""
        (self.tmp / "report").mkdir()
        (self.tmp / "report/build.txt").write_text("one line\n")
        (self.tmp / "report/summary.md").write_text(f"{random.getrandbits(999_999):x}")
        self.assertGreater(len(pack_report_files(self.tmp / "report")), 65_535)

    def test_user_of_the_pc_is_not_in_the_archive(self):
        (self.tmp / "report").mkdir()
        (self.tmp / "report/build.txt").write_text("fine\n")
        fake_archive = gzip.decompress(base64.b64decode(pack_report_files(self.tmp / "report")))
        self.assertIn(b"build.txt", fake_archive)
        self.assertNotIn(getpass.getuser().encode(), fake_archive)


if __name__ == "__main__":
    unittest.main()
