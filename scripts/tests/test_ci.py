"""ci: the pushed commit is built in its own directory and the result is sent."""

import json
import os
import unittest
from unittest import mock

from fake_github import SECRETS, TestCaseGithub, git
from test_support import run_cli


class TestCi(TestCaseGithub):
    def test_builds_the_pushed_commit(self):
        pushed = self.head(self.ws)
        (self.ws / "meta-sloth/scripts/sloth-pipeline").write_text("not committed")
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "not pushed")
        status, out = run_cli("ci", "dev")
        self.assertEqual(status, 0, out)
        self.assertEqual(self.head(self.ci), pushed)
        call = json.loads((self.tmp / "archive/call.json").read_text())
        self.assertEqual(call["args"], ["build"])
        self.assertEqual(call["env"]["SLOTH_WORKSPACE"], str(self.ci))
        self.assertIn("sloth-orin-nano-fetch.yml", call["env"]["SLOTH_KAS_CONFIG"])
        self.assertNotIn("SLOTH_MACHINE", call["env"])
        for name in SECRETS:
            self.assertEqual((self.ci / name).read_text(), (self.ws / name).read_text())
            self.assertEqual((self.ci / name).stat().st_mode & 0o777, 0o600)

    def test_next_commit_and_failure(self):
        self.assertEqual(run_cli("ci")[0], 0)
        self.write_pipeline(self.ws / "meta-sloth", 1)
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws / "meta-sloth", "push", "-q", "origin", "HEAD:main")
        git(self.ws, "push", "-q")
        (self.ws / SECRETS[1]).write_text("new hash")
        self.assertEqual(run_cli("ci")[0], 1)
        self.assertEqual(self.head(self.ci / "meta-sloth"), self.head(self.ws / "meta-sloth"))
        self.assertEqual((self.ci / SECRETS[1]).read_text(), "new hash")

    def test_commit_by_hash(self):
        first = self.head(self.ws)
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "two")
        git(self.ws, "push", "-q")
        self.assertEqual(run_cli("ci", first)[0], 0)
        self.assertEqual(self.head(self.ci), first)

    def test_work_that_is_not_pushed(self):
        (self.ws / "meta-sloth/scripts/sloth-pipeline").write_text("not committed")
        status, out = run_cli("ci")
        self.assertEqual(status, 2)
        self.assertIn("changes in meta-sloth (not committed)", out)
        git(self.ws / "meta-sloth", "checkout", "-q", ".")
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "not pushed")
        status, out = run_cli("ci")
        self.assertEqual(status, 2)
        self.assertIn("1 commit(s) (not pushed)", out)
        self.assertFalse(self.ci.exists())

    def test_result_is_sent(self):
        status, out = run_cli("ci")
        self.assertEqual(status, 0, out)
        self.assertIn("the build ran", out)
        self.assertIn("result on GitHub: https://github.com/o/ws/actions/runs/1\n", out)
        self.assertEqual(self.sent("commit").strip(), self.head(self.ws))
        self.assertEqual(self.sent("state"), "success\n")
        self.assertEqual(self.sent("build.txt"), "built at <ip>\n::error::only text\n")
        self.assertIn("prod: pass", self.sent("gate1-prod.txt"))
        self.assertEqual(self.sent_titles(), ["build-1: PASS"])

    def test_failed_result(self):
        run_cli("ci")
        self.write_pipeline(self.ws / "meta-sloth", 1)
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws / "meta-sloth", "push", "-q", "origin", "HEAD:main")
        git(self.ws, "push", "-q")
        self.assertEqual(run_cli("ci")[0], 1)
        self.assertEqual(self.sent("state"), "failure\n")
        self.assertEqual([self.sent(f"{part}.status") for part in
                          ("build", "gate1-prod", "gate1-dev")], ["0\n", "0\n", "1\n"])
        self.assertEqual(self.sent_titles(), ["build-1: PASS", "build-2: FAIL"])

    def test_build_that_did_not_start(self):
        self.write_pipeline(self.ws / "meta-sloth", 2)
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws / "meta-sloth", "push", "-q", "origin", "HEAD:main")
        git(self.ws, "push", "-q")
        self.assertEqual(run_cli("ci")[0], 1)  # sys.exit("text") is status 1
        self.assertEqual(self.sent("build.txt"), "kas file not found\n")
        self.assertEqual(self.sent("build.status"), "1\n")
        self.assertIsNone(self.sent("gate1-prod.txt"))
        self.assertIn("kas file not found", self.sent("summary.md"))

    def test_stopped_build_does_not_get_the_result_before(self):
        run_cli("ci")
        with mock.patch("sloth_pipeline.commands._run_ci.run_build_of_commit",
                        return_value=(1, "no container\n")):
            self.assertEqual(run_cli("ci")[0], 1)
        self.assertEqual(self.sent("state"), "failure\n")
        self.assertEqual(self.sent("build.txt"), "no container\n")

    def test_not_on_github(self):
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "not pushed")
        status, out = run_cli("ci", self.head(self.ws))
        self.assertEqual(status, 2)
        self.assertIn("is not on GitHub", out)

    def test_meta_sloth_not_pushed(self):
        self.write_pipeline(self.ws / "meta-sloth", 3)  # committed, not pushed
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws, "push", "-q")
        status, out = run_cli("ci")
        self.assertEqual(status, 2)
        self.assertIn("Is the meta-sloth commit it records pushed?", out)
        # Nobody watches a run in the background, so GitHub shows the reason.
        self.assertEqual(self.sent("state"), "failure\n")
        self.assertIn("Is the meta-sloth commit it records pushed?", self.sent("summary.md"))

    def test_by_hand_it_always_builds(self):
        """Also a commit that was built before; and it waits for no check."""
        for _ in range(2):
            self.assertIn("the build ran", run_cli("ci")[1])
        self.assertEqual(self.sent_titles(), ["build-1: PASS", "build-2: PASS"])
        self.assertEqual(self.fake_api.asked, 0)

    def test_missing_secret(self):
        (self.ws / SECRETS[0]).unlink()
        status, out = run_cli("ci")
        self.assertEqual(status, 2)
        self.assertIn("Secrets for a build", out)

    def test_directory_inside_the_workspace(self):
        with mock.patch.dict(os.environ, {"SLOTH_CI_DIR": str(self.ws / "ci")}):
            self.assertEqual(run_cli("ci")[0], 2)


if __name__ == "__main__":
    unittest.main()
