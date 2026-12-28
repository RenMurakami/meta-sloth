"""cd, first half: the build that passed CI goes to hawkBit, and each way it can go wrong."""

import json
import os
import shutil
import threading
import unittest
from unittest import mock

from fake_github import git
from fake_hawkbit import FAKE_LOGIN
from mock_board import fake_state
from test_case_cd import TestCaseCd
from test_support import run_cli
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.tools.hawkbit.call_hawkbit import HawkbitUnreachable, call_hawkbit
from sloth_pipeline.tools.hawkbit.read_hawkbit_login import HawkbitServer


class TestCdDelivery(TestCaseCd):
    def change_build(self, **changes):
        path = self.tmp / "archive/build-1/build.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **changes}))

    def assert_fails(self, message, *args):
        """cd fails, says why here and on GitHub, and the board gets nothing."""
        self.assertEqual(self.cd(*args), 1, self.text)
        reasons = [line for line in self.text.splitlines()
                   if line.startswith("sloth-pipeline: ") and message in line]
        self.assertEqual(len(reasons), 1, self.text)
        self.assertEqual(self.sent("state", "cd"), "failure\n")
        self.assertIn(message, self.sent("delivery.txt", "cd"))
        self.assertEqual((self.fake_hawkbit.assigned, self.calls), ([], []))
        return self.text

    def test_delivers_the_build_of_ci(self):
        self.assertEqual(self.cd(), 0, self.text)
        self.assertEqual([(m["name"], m["version"], m["type"]) for m in self.fake_hawkbit.modules],
                         [("sloth-image", "build-1", "os")])
        self.assertEqual(self.fake_hawkbit.sets[0]["modules"], [{"id": 1}])
        self.assertEqual(self.fake_hawkbit.files[1][0]["providedFilename"], "prod.swu")
        self.assertEqual(self.fake_hawkbit.assigned, [[1, [{"id": "sloth-01", "type": "forced"}]]])
        self.assertNotIn(mock.call(30), self.mock_sleep.call_args_list)  # it worked at once

    def test_again_does_nothing_twice(self):
        self.cd()
        self.assertEqual(self.cd(), 0, self.text)
        self.assertIn("assigned to the board before", self.text)
        fake_hawkbit = self.fake_hawkbit
        self.assertEqual((fake_hawkbit.uploads, len(fake_hawkbit.modules), len(fake_hawkbit.sets),
                          len(fake_hawkbit.assigned)), (1, 1, 1, 1))

    def test_waits_for_a_ci_run_that_begins_later(self):
        """Right after a push, or behind another CI run."""
        shutil.rmtree(self.tmp / "archive/build-1")

        def fake_sleep(_):
            self.mock_sleep.side_effect = None
            run_cli("ci")
        self.mock_sleep.side_effect = fake_sleep
        self.assertEqual(self.cd(), 0, self.text)
        self.assertEqual(self.mock_sleep.call_args_list[0], mock.call(10))
        self.assertIn("Build: build-1 passed CI", self.text)

    def test_waits_for_a_ci_run(self):
        fake_ci_run = allow_only_one_run(Settings().ci_lock)
        end = threading.Timer(0.5, fake_ci_run.close)
        end.start()
        self.assertEqual(self.cd(), 0, self.text)
        self.assertIn("waiting for the CI run to finish", self.text)
        self.assertTrue(end.finished.is_set())

    def test_lost_connection(self):
        self.fake_hawkbit.problems = [0, 503]
        self.assertEqual(self.cd(), 0, self.text)
        self.assertIn("try 2 of 3: hawkBit has a problem: HTTP 503; again in 30 seconds",
                      self.text)
        self.assertEqual(self.mock_sleep.call_args_list.count(mock.call(30)), 2)
        self.assertEqual(len(self.fake_hawkbit.assigned), 1)

    def test_no_connection(self):
        self.fake_hawkbit.problems = [0] * 9
        self.assert_fails("hawkBit does not answer")
        self.assertEqual(len(self.fake_hawkbit.problems), 6)
        self.assertEqual(self.mock_sleep.call_count, 2)

    def test_error_without_a_text(self):
        server = HawkbitServer(self.fake_hawkbit.url, *FAKE_LOGIN)
        with mock.patch("http.client.HTTPConnection.request", side_effect=ConnectionResetError()), \
             self.assertRaisesRegex(HawkbitUnreachable, "does not answer: ConnectionResetError"):
            call_hawkbit(server, "GET", "targets/sloth-01")

    def test_wrong_login(self):
        self.fake_login.write_text("HAWKBIT_USER=sloth\nHAWKBIT_PASSWORD=wrong-one\n")
        self.assertNotIn("wrong-one", self.assert_fails("hawkBit does not accept the login"))
        self.mock_sleep.assert_not_called()
        self.fake_login.write_text("HAWKBIT_USER=sloth\n")
        self.assert_fails("HAWKBIT_PASSWORD is missing")
        self.fake_login.unlink()
        self.assert_fails("SLOTH_HAWKBIT_LOGIN")

    def test_hawkbit_does_not_know_the_board(self):
        with mock.patch.dict(os.environ, {"SLOTH_HAWKBIT_TARGET": "sloth-02"}):
            self.assertNotIn("a secret", self.assert_fails("refused GET targets/sloth-02"))

    def test_other_file_under_the_same_id(self):
        (self.tmp / "archive/build-1/prod.swu").write_bytes(b"damaged")
        self.assert_fails("wrong checksum")
        self.fake_hawkbit.files[1] = [{"hashes": {"sha256": "another"}}]
        self.assert_fails("hawkBit has another file as sloth-image build-1")

    def test_only_a_build_that_passed_ci(self):
        self.change_build(status="failed")
        self.assert_fails("build-1 did not pass CI")
        self.change_build(status="checked", images={"prod": {"status": "rejected"}})
        self.assert_fails("build-1 failed on the board before")
        self.change_build(kas_config="another")  # not built by CI
        self.assert_fails("CI has not built workspace")

    def test_merge_commit_gets_the_build_of_its_files(self):
        git(self.ws, "checkout", "-q", "--orphan", "main")
        git(self.ws, "commit", "-q", "-m", "merge")
        git(self.ws, "push", "-q", "-u", "origin", "main")
        self.assertEqual(self.cd("main"), 0, self.text)
        self.assertEqual(self.sent("commit", "cd").strip(), self.head(self.ws))
        (self.ws / "new").write_text("new")
        git(self.ws, "add", "new")
        git(self.ws, "commit", "-q", "-m", "other files")
        git(self.ws, "push", "-q")
        self.fake_hawkbit.assigned.clear()
        self.assert_fails("CI has not built workspace", "main")


class TestCdAfterPush(TestCaseCd):
    """What the Git hook starts: the quick check, CI and the delivery, in this order.

    build-1 is there already, a good build of the same files.
    """

    def cd_after_push(self):
        new = fake_state("build-2", 2)
        return self.cd("dev", "--after-push", states=(new, new, fake_state("build-2", 4)))

    def push_pipeline(self, status):
        """From now on the build ends like this; see FAKE_PIPELINE."""
        self.write_pipeline(self.ws / "meta-sloth", status)
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws / "meta-sloth", "push", "-q", "origin", "HEAD:main")
        git(self.ws, "push", "-q")

    def assert_nothing_delivered(self):
        self.assertIn("nothing is delivered", self.text)
        self.assertIsNone(self.sent("state", "cd"))
        self.assertEqual((self.fake_hawkbit.assigned, self.calls), ([], []))

    def test_everything_in_order(self):
        self.assertEqual(self.cd_after_push(), 0, self.text)
        self.assertRegex(self.text, "(?s)Quick check.*the build ran.*Build: build-2 passed CI"
                                    ".*Delivery: .*Start: .*Gate 2 PASS.*Gate 4 PASS")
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


if __name__ == "__main__":
    unittest.main()
