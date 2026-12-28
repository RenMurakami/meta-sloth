"""The quick check on GitHub, which comes before the build of a push."""

import contextlib
import importlib
import io
import unittest
from unittest import mock

from fake_github import TestCaseGithub
from sloth_pipeline.common.stop_with_error import StopWithError
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step1_checkout import wait_for_quick_check

# The file, not the function of the same name that the step's __init__.py gives.
WAIT = importlib.import_module("sloth_pipeline.steps.step1_checkout.wait_for_quick_check")


class TestWaitForQuickCheck(TestCaseGithub):
    def wait(self, *then):
        """Wait; each pause gives the fake GitHub the next one of `then`."""
        steps = list(then)

        def mock_pause(_):
            for name, value in steps.pop(0).items():
                setattr(self.fake_api, name, value)

        with mock.patch("time.sleep", mock_pause), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            passed = wait_for_quick_check(Settings(), self.head(self.ws))
        self.assertEqual(steps, [])
        self.text = out.getvalue()
        return passed

    def test_result(self):
        self.assertIs(self.wait(), True)
        self.fake_api.checks = ["failure"]
        self.assertIs(self.wait(), False)
        self.assertIn("nothing is built", self.text)

    def test_waits_for_the_end(self):
        self.fake_api.checks = []  # a moment after the push
        self.assertIs(self.wait({"checks": [None]}, {"checks": ["success"]}), True)

    def test_commit_on_two_branches(self):
        """The check runs once for each push; all of them count."""
        self.fake_api.checks = ["success", None]
        self.assertIs(self.wait({"checks": ["success", "failure"]}), False)

    def test_github_is_away_for_a_moment(self):
        self.fake_api.problem = 0
        self.assertIs(self.wait({"problem": 502}, {"problem": None}), True)

    def test_no_result_in_time(self):
        for change, reason in (({"checks": []}, "no result of"), ({"problem": 403}, "HTTP 403")):
            for name, value in change.items():
                setattr(self.fake_api, name, value)
            with mock.patch.object(WAIT, "_TIMEOUT", 0.3), mock.patch("time.sleep"), \
                    contextlib.redirect_stdout(io.StringIO()), \
                    self.assertRaises(StopWithError) as caught:
                wait_for_quick_check(Settings(), self.head(self.ws))
            self.assertIn(reason, caught.exception.msg)


if __name__ == "__main__":
    unittest.main()
