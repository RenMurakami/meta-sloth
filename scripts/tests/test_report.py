"""report: sending the result of a build again, and looking at it first."""

import json
import unittest

from fake_github import TestCaseGithub, git
from test_support import run_cli


class TestReport(TestCaseGithub):
    def test_github_refuses_the_result(self):
        hook = self.tmp / "ws.git/hooks/pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        status, out = run_cli("ci")
        self.assertEqual(status, 0)  # the build is still good
        self.assertIn("Send it later:  sloth-pipeline report build-1", out)
        hook.unlink()
        self.assertEqual(run_cli("report", "build-1")[0], 0)
        self.assertEqual(self.sent("title"), "build-1: PASS\n")

    def test_report_preview(self):
        run_cli("ci")
        git(self.tmp / "ws.git", "branch", "-D", "ci-log")
        status, out = run_cli("report", "build-1", "--preview", f"{self.tmp}/preview")
        self.assertEqual(status, 0, out)
        self.assertIn("<ip>", (self.tmp / "preview/build.txt").read_text())
        self.assertIsNone(self.sent("commit"))
        self.assertEqual(run_cli("report", "build-1", "--preview", str(self.tmp))[0], 2)

    def test_report_of_a_dirty_build(self):
        run_cli("ci")
        path = self.tmp / "archive/build-1/build.json"
        record = json.loads(path.read_text())
        record["repos"]["workspace"]["dirty"] = True
        path.write_text(json.dumps(record))
        status, out = run_cli("report", "build-1")
        self.assertEqual(status, 2)
        self.assertIn("uncommitted changes in workspace", out)


if __name__ == "__main__":
    unittest.main()
