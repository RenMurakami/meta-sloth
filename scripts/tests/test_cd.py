"""cd: the build that passed CI goes to hawkBit, and each way it can go wrong."""

import json
import os
import threading
import unittest
from unittest import mock

from fake_github import GithubTestCase, git
from fake_hawkbit import LOGIN, FakeHawkbit
from support import run_cli
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.config.settings import Settings


class CdTest(GithubTestCase):
    def setUp(self):
        super().setUp()
        self.hawkbit = FakeHawkbit()
        self.addCleanup(self.hawkbit.stop)
        self.login = self.tmp / "login"
        self.login.write_text("HAWKBIT_USER={}\nHAWKBIT_PASSWORD={}\n".format(*LOGIN))
        env = mock.patch.dict(os.environ, {"SLOTH_HAWKBIT_URL": self.hawkbit.url,
                                           "SLOTH_HAWKBIT_LOGIN": str(self.login)})
        env.start()
        self.addCleanup(env.stop)
        sleep = mock.patch("time.sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)
        run_cli("ci")

    def change_build(self, **changes):
        path = self.tmp / "archive/build-1/build.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), **changes}))

    def assert_fails(self, message, *args):
        """cd fails, says why here and on GitHub, and the board gets nothing."""
        status, out = run_cli("cd", *args)
        self.assertEqual(status, 1, out)
        self.assertIn(message, out)
        self.assertEqual(self.sent("state", "cd-log"), "failure\n")
        self.assertIn(message, self.sent("delivery.txt", "cd-log"))
        self.assertEqual(self.hawkbit.assigned, [])
        return out

    def test_delivers_the_build_of_ci(self):
        status, out = run_cli("cd")
        self.assertEqual(status, 0, out)
        self.assertEqual([(m["name"], m["version"], m["type"]) for m in self.hawkbit.modules],
                         [("sloth-image", "build-1", "os")])
        self.assertEqual(self.hawkbit.sets[0]["modules"], [{"id": 1}])
        self.assertEqual(self.hawkbit.files[1][0]["providedFilename"], "prod.swu")
        self.assertEqual(self.hawkbit.assigned, [[1, [{"id": "sloth-01", "type": "forced"}]]])
        self.sleep.assert_not_called()

    def test_result_waits_for_the_board(self):
        run_cli("cd")
        self.assertEqual(self.sent("state", "cd-log"), "pending\n")
        self.assertEqual(self.sent("title", "cd-log"),
                         "build-1: delivered, waiting for the board\n")
        self.assertEqual(self.sent("commit", "cd-log").strip(), self.head(self.ws))
        self.assertIn("branches: [cd-log]", self.sent(".github/workflows/cd-log.yml", "cd-log"))
        self.assertEqual(self.sent("state"), "success\n")  # that of CI stays

    def test_again_does_nothing_twice(self):
        run_cli("cd")
        status, out = run_cli("cd")
        self.assertEqual(status, 0, out)
        self.assertIn("assigned to the board before", out)
        self.assertEqual((self.hawkbit.uploads, len(self.hawkbit.modules),
                          len(self.hawkbit.sets), len(self.hawkbit.assigned)), (1, 1, 1, 1))

    def test_waits_for_a_ci_run(self):
        ci_run = allow_only_one_run(Settings().ci_lock)
        end = threading.Timer(0.5, ci_run.close)
        end.start()
        status, out = run_cli("cd")
        self.assertEqual(status, 0, out)
        self.assertIn("waiting for the CI run to finish", out)
        self.assertTrue(end.finished.is_set())

    def test_lost_connection(self):
        self.hawkbit.problems = [0, 503]
        status, out = run_cli("cd")
        self.assertEqual(status, 0, out)
        self.assertIn("try 2 of 3: hawkBit has a problem: HTTP 503; again in 30 seconds", out)
        self.assertEqual(self.sleep.call_args_list, [mock.call(30)] * 2)
        self.assertEqual(len(self.hawkbit.assigned), 1)

    def test_no_connection(self):
        self.hawkbit.problems = [0] * 9
        self.assert_fails("hawkBit does not answer")
        self.assertEqual(len(self.hawkbit.problems), 6)
        self.assertEqual(self.sleep.call_count, 2)

    def test_wrong_login(self):
        self.login.write_text("HAWKBIT_USER=sloth\nHAWKBIT_PASSWORD=wrong-one\n")
        self.assertNotIn("wrong-one", self.assert_fails("hawkBit does not accept the login"))
        self.sleep.assert_not_called()
        self.login.write_text("HAWKBIT_USER=sloth\n")
        self.assert_fails("HAWKBIT_PASSWORD is missing")
        self.login.unlink()
        self.assert_fails("SLOTH_HAWKBIT_LOGIN")

    def test_hawkbit_does_not_know_the_board(self):
        with mock.patch.dict(os.environ, {"SLOTH_HAWKBIT_TARGET": "sloth-02"}):
            self.assertNotIn("a secret", self.assert_fails("refused GET targets/sloth-02"))

    def test_other_file_under_the_same_id(self):
        (self.tmp / "archive/build-1/prod.swu").write_bytes(b"damaged")
        self.assert_fails("wrong checksum")
        self.hawkbit.files[1] = [{"hashes": {"sha256": "another"}}]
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
        status, out = run_cli("cd", "main")
        self.assertEqual(status, 0, out)
        self.assertEqual(self.sent("commit", "cd-log").strip(), self.head(self.ws))
        (self.ws / "new").write_text("new")
        git(self.ws, "add", "new")
        git(self.ws, "commit", "-q", "-m", "other files")
        git(self.ws, "push", "-q")
        self.hawkbit.assigned.clear()
        self.assert_fails("CI has not built workspace", "main")


if __name__ == "__main__":
    unittest.main()
