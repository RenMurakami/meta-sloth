"""Starting a workflow on GitHub: the login, and what is said if GitHub refuses."""

import os
import unittest
from unittest import mock

from fake_github import TestCaseGithub, git
from fake_github_api import FAKE_PASSWORD
from sloth_pipeline.tools.github.call_github import GithubError
from sloth_pipeline.tools.github.repository import (
    find_github_repository, make_workflow_page_url)
from sloth_pipeline.tools.github.start_workflow import start_workflow


class TestStartWorkflow(TestCaseGithub):
    def start(self):
        return start_workflow(self.fake_api.url, self.ws, "x.yml", {"title": "T"})

    def refusal(self):
        with self.assertRaises(GithubError) as caught:
            self.start()
        self.assertNotIn(FAKE_PASSWORD, str(caught.exception))
        return str(caught.exception)

    def test_returns_the_address_of_the_run(self):
        self.assertEqual(self.start(), "https://github.com/o/ws/actions/runs/1")
        self.assertEqual(self.fake_api.runs, [("x.yml", {"title": "T"})])

    def test_what_is_wrong_is_said(self):
        for status, reason in ((401, "expired"), (403, "may not start"), (404, "not on main"),
                               (422, "HTTP 422"), (500, "HTTP 500"), (0, "does not answer")):
            self.fake_api.problem = status
            self.assertIn(reason, self.refusal())
        self.fake_api.stop()
        self.assertIn("does not answer", self.refusal())

    def test_error_without_a_text(self):
        with mock.patch("urllib.request.urlopen", side_effect=ConnectionResetError()):
            self.assertIn("does not answer: ConnectionResetError", self.refusal())

    def test_login_is_that_of_git(self):
        fake_passwords = self.tmp / "passwords"
        fake_passwords.write_text("https://t:another@github.com\n")
        self.assertIn("HTTP 401", self.refusal())
        fake_passwords.write_text("https://t:another@example.com\n")
        self.assertIn("git has no password", self.refusal())
        self.assertEqual(self.fake_api.runs, [])

    def test_nobody_is_asked_for_the_login(self):
        """An editor sets GIT_ASKPASS to a program that opens a window."""
        (self.tmp / "passwords").unlink()
        fake_window = self.tmp / "window"
        fake_window.write_text(f"#!/bin/sh\necho {FAKE_PASSWORD}\n")
        fake_window.chmod(0o755)
        for name in ("GIT_ASKPASS", "SSH_ASKPASS"):
            with mock.patch.dict(os.environ, {name: str(fake_window)}):
                self.assertIn("git has no password", self.refusal())


class TestHelpers(TestCaseGithub):
    def test_repository_and_its_page(self):
        page = "https://github.com/o/r/actions/workflows/x.yml"
        for url in ("https://github.com/o/r.git", "https://github.com/o/r",
                    "git@github.com:o/r.git"):
            git(self.ws, "config", "remote.origin.url", url)
            self.assertEqual(make_workflow_page_url(self.ws, "x.yml"), page)
        git(self.ws, "config", "remote.origin.url", "/tmp/r.git")
        self.assertIsNone(find_github_repository(self.ws))
        self.assertIn("not on GitHub", make_workflow_page_url(self.ws, "x.yml"))
        with self.assertRaisesRegex(GithubError, "origin"):
            start_workflow(self.fake_api.url, self.ws, "x.yml", {})


if __name__ == "__main__":
    unittest.main()
