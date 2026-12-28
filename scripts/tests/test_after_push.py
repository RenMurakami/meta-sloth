"""ci and cd as the Git hook starts them: the order, and which builds count."""

import unittest
from unittest import mock

from fake_github import TestCaseGithub, git
from mock_board import fake_state
from test_case_cd import TestCaseCd
from test_support import run_cli
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run


def fake_wait(work):
    """Somebody else has the lock of CI and does this work until it is free."""
    todo = [work]

    def fake_allow_only_one_run(path, message=None):
        if todo:
            todo.pop()()
        return allow_only_one_run(path, message)
    return mock.patch("sloth_pipeline.commands._run_ci.allow_only_one_run",
                      fake_allow_only_one_run)


def push_new_commit(ws):
    git(ws, "commit", "-q", "--allow-empty", "-m", "next")
    git(ws, "push", "-q")


class TestCiAfterPush(TestCaseGithub):
    def ci_after_push(self, commit=None):
        return run_cli("ci", "dev", "--after-push", commit or self.head(self.ws))

    def test_the_quick_check_comes_first(self):
        self.fake_api.checks = [None]

        def mock_pause(_):
            self.assertFalse((self.tmp / "archive/call.json").exists())  # nothing built yet
            self.fake_api.checks = ["success"]

        with mock.patch("time.sleep", mock_pause):
            status, out = self.ci_after_push()
        self.assertEqual(status, 0, out)
        self.assertLess(out.index("Quick check"), out.index("the build ran"))
        self.assertEqual(self.sent_titles(), ["build-1: PASS"])

    def test_failed_check(self):
        self.fake_api.checks = ["failure"]
        self.assertEqual(self.ci_after_push()[0], 1)
        self.assertFalse((self.tmp / "archive/call.json").exists())
        self.assertEqual(self.sent_titles(), [])

    def test_a_build_from_the_past_does_not_count(self):
        for _ in range(2):
            self.assertIn("the build ran", self.ci_after_push()[1])
        self.assertEqual(self.sent_titles(), ["build-1: PASS", "build-2: PASS"])

    def test_a_build_of_other_files_does_not_count(self):
        """It ended while this run waited, but it is a build of the commit before."""
        first = self.head(self.ws)
        (self.ws / "new").write_text("new")
        git(self.ws, "add", "new")
        push_new_commit(self.ws)
        with fake_wait(lambda: run_cli("ci", first)):
            self.assertIn("the build ran", self.ci_after_push()[1])
        self.assertEqual(self.sent_titles(), ["build-1: PASS", "build-2: PASS"])

    def test_only_the_newest_commit_is_built(self):
        """Another push came while this run waited.  It has a run of its own."""
        first = self.head(self.ws)
        with fake_wait(lambda: push_new_commit(self.ws)):
            status, out = self.ci_after_push(first)
        self.assertEqual(status, 0, out)
        self.assertIn(f"so {first[:7]} is not built", out)
        self.assertFalse((self.tmp / "archive/call.json").exists())
        self.assertEqual(self.sent_titles(), [])


class TestCdAfterPush(TestCaseCd):
    """The quick check, CI and the delivery.  build-1, a good build of the same files, is old."""

    def cd_after_push(self, wanted="dev"):
        new = fake_state("build-2", 2)
        return self.cd(wanted, "--after-push", self.head(self.ws),
                       states=(new, new, fake_state("build-2", 4)))

    def push_pipeline(self, status):
        """From now on the build ends like this; see FAKE_PIPELINE."""
        self.write_pipeline(self.ws / "meta-sloth", status)
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws / "meta-sloth", "push", "-q", "origin", "HEAD:main")
        git(self.ws, "push", "-q")

    def push_merge_to_main(self):
        """A commit of its own with the files of dev."""
        git(self.ws, "checkout", "-q", "-b", "main")
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "merge")
        git(self.ws, "push", "-q", "-u", "origin", "main")

    def assert_nothing_delivered(self):
        self.assertIn("nothing is delivered", self.text)
        self.assertIsNone(self.sent("state", "cd"))
        self.assertEqual((self.fake_hawkbit.assigned, self.calls), ([], []))

    def test_everything_in_order(self):
        self.assertEqual(self.cd_after_push(), 0, self.text)
        self.assertRegex(self.text, "(?s)Quick check.*the build ran.*Delivery: sloth-image build-2"
                                    ".*Start: .*Gate 2 PASS.*Gate 4 PASS")
        self.assertEqual(self.sent_titles()[1:],
                         ["build-2: PASS", "build-2: delivered, waiting for the board",
                          "build-2: PASS"])

    def test_failed_check(self):
        self.fake_api.checks = ["failure"]
        self.assertEqual(self.cd_after_push(), 1)
        self.assertNotIn("the build ran", self.text)
        self.assert_nothing_delivered()

    def test_failed_ci(self):
        """Neither with a build that failed, nor with one that stopped before it had an ID."""
        for status in (1, 2):
            self.push_pipeline(status)
            self.assertEqual(self.cd_after_push(), 1)
            self.assertEqual(self.sent("state"), "failure\n")
            self.assert_nothing_delivered()

    def test_takes_the_build_of_dev_that_is_at_work(self):
        """Pushed while CI builds the same files for dev: one build, a result for both."""
        self.push_merge_to_main()
        with fake_wait(lambda: run_cli("ci", "dev")):
            self.assertEqual(self.cd_after_push("main"), 0, self.text)
        self.assertNotIn("the build ran", self.text)
        self.assertRegex(self.text, "(?s)Quick check.*build-2 has just been built from the same "
                                    "files.*Delivery: sloth-image build-2.*Gate 4 PASS")
        self.assertEqual(self.sent_titles()[1:],
                         ["build-2: PASS", "build-2: PASS",  # for dev, for main
                          "build-2: delivered, waiting for the board", "build-2: PASS"])
        self.assertEqual(self.sent("commit").strip(), self.head(self.ws))

    def test_that_build_of_dev_failed(self):
        self.push_pipeline(1)
        self.push_merge_to_main()
        with fake_wait(lambda: run_cli("ci", "dev")):
            self.assertEqual(self.cd_after_push("main"), 1)
        self.assertNotIn("the build ran", self.text)
        self.assertEqual(self.sent_titles()[1:], ["build-2: FAIL"] * 2)
        self.assertEqual(self.sent("commit").strip(), self.head(self.ws))
        self.assert_nothing_delivered()

    def test_that_build_of_dev_was_stopped(self):
        """It left no build, so main needs one of its own."""
        self.push_merge_to_main()
        with fake_wait(lambda: None):
            self.assertEqual(self.cd_after_push("main"), 0, self.text)
        self.assertIn("the build ran", self.text)

    def test_a_newer_commit_is_there(self):
        with fake_wait(lambda: push_new_commit(self.ws)):
            self.assertEqual(self.cd_after_push(), 0)
        self.assertNotIn("the build ran", self.text)
        self.assert_nothing_delivered()


if __name__ == "__main__":
    unittest.main()
