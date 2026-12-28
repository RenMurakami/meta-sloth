"""hook: which pushes start CI or CD, and which files it leaves alone."""

import contextlib
import io
import os
import re
import subprocess
import time
import unittest
from unittest import mock

from fake_github import TestCaseGithub, git
from fake_hawkbit import FAKE_LOGIN, FakeHawkbit
from test_support import run_cli
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step8_report import print_run_info
from sloth_pipeline.tools.process.background_run import find_background_run


class TestHook(TestCaseGithub):
    def push(self, *args):
        """git push as an editor does it: without the settings of the shell.  Its output."""
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLOTH_")}
        r = subprocess.run(["git", "-C", str(self.ws), "push", *args], env=env, timeout=20,
                           capture_output=True, text=True)
        return r.stdout + r.stderr

    def wait_for_result(self, name, title=""):
        """The log of a run in the background, once it has sent its result."""
        return self.wait_for_text(name, f"(?s){title}.*result on GitHub")

    def wait_for_text(self, name, pattern):
        """The log of a run in the background, once it has this text or after 40 seconds."""
        for _ in range(400):
            log = (self.tmp / name).read_text() if (self.tmp / name).exists() else ""
            if re.search(pattern, log):
                break
            time.sleep(0.1)
        return log

    def wait_for_end(self, kind, branch, name):
        """Until the run in the background for the newest commit is no process any more."""
        arguments = [kind, branch, "--after-push", self.head(self.ws)]
        for _ in range(100):
            if not find_background_run(arguments, self.tmp / name):
                break
            time.sleep(0.1)

    def test_push_starts_ci(self):
        self.assertIn("starts nothing", run_cli("hook")[1])
        self.assertIn("to dev or feature/x starts CI",
                      run_cli("hook", "dev", "feature/x")[1])
        self.commit()
        out = self.push()
        self.assertIn("CI of dev runs in the background", out)
        log = self.wait_for_result("ci.log")
        self.assertLess(log.index("Quick check"), log.index("the build ran"))
        self.assertEqual((self.sent("commit") or "").strip(), self.head(self.ws), log)
        self.assertIn("the build ran", log)

    def count_builds(self):
        return len(list((self.tmp / "archive").glob("build-*")))

    def test_push_without_news(self):
        """Git calls the hook, but the same run is not started a second time next to itself."""
        run_cli("hook", "dev")
        self.commit()
        with allow_only_one_run(Settings().ci_lock):  # so that the run is still at work
            self.assertIn("CI of dev runs in the background", self.push())
            out = self.push()
            self.assertIn("Everything up-to-date", out)
            self.assertIn(f"CI of dev already runs for {self.head(self.ws)[:7]}", out)
        self.wait_for_result("ci.log")
        self.wait_for_end("ci", "dev", "ci.log")
        self.assertEqual(self.count_builds(), 1)
        # It has ended.  Now the same commit is built again.
        self.assertIn("CI of dev runs in the background", self.push())
        self.wait_for_result("ci.log", "build-2")
        self.assertEqual(self.count_builds(), 2)

    def test_a_new_commit_has_a_run_of_its_own(self):
        """The first one is still at work."""
        run_cli("hook", "dev")
        self.commit()
        with allow_only_one_run(Settings().ci_lock):
            self.push()
            self.commit()
            self.assertIn("CI of dev runs in the background", self.push())
        self.wait_for_result("ci.log")
        self.assertEqual((self.sent("commit") or "").strip(), self.head(self.ws))
        self.assertEqual(self.count_builds(), 1)

    def test_by_hand_after_a_merge_on_github(self):
        """origin/dev on this PC does not know it yet."""
        subprocess.run(["git", "clone", "-q", "-b", "dev", f"{self.tmp}/ws.git",
                        f"{self.tmp}/else"], check=True, capture_output=True)
        git(self.tmp / "else", "commit", "-q", "--allow-empty", "-m", "merge")
        git(self.tmp / "else", "push", "-q")
        self.assertIn("runs in the background", run_cli("ci", "dev", "--background")[1])
        self.wait_for_result("ci.log")
        self.assertEqual((self.sent("commit") or "").strip(), self.head(self.tmp / "else"))
        self.assertEqual(run_cli("ci", "nothing", "--background")[0], 2)

    def test_push_of_main_starts_cd(self):
        """Also in the same push as dev: one of them builds, the other one takes the build."""
        fake_hawkbit = FakeHawkbit()
        self.addCleanup(fake_hawkbit.stop)
        fake_hawkbit.board = [("error", "Image invalid")]  # the shortest way to an end
        fake_login = self.tmp / "login"
        fake_login.write_text("HAWKBIT_USER={}\nHAWKBIT_PASSWORD={}\n".format(*FAKE_LOGIN))
        self.assertEqual(run_cli("hook", "dev", "--cd", "main")[0], 2)  # no SLOTH_BOARD
        with mock.patch.dict(os.environ, {"SLOTH_BOARD": "root@board.example",
                                          "SLOTH_HAWKBIT_URL": fake_hawkbit.url,
                                          "SLOTH_HAWKBIT_LOGIN": str(fake_login)}):
            out = run_cli("hook", "dev", "--cd", "main")[1]
        self.assertIn("to dev starts CI\n", out)
        self.assertIn("to main starts CI, then CD\n", out)
        self.assertEqual(run_cli("hook")[1], out)
        self.commit()
        git(self.ws, "branch", "main")
        (self.tmp / "sloth-cd.log").write_text("the run before\n")
        with allow_only_one_run(Settings().ci_lock):
            out = self.push("origin", "main", "dev")
            for name in ("ci.log", "sloth-cd.log"):  # both are there before one builds
                self.wait_for_text(name, "waiting for another CI run")
        self.assertIn("CI of dev runs in the background", out)
        self.assertIn("CD of main runs in the background", out)
        log = self.wait_for_result("sloth-cd.log", ": FAIL")
        self.assertRegex(log, r"(?s)Quick check.*(the build ran|build-1 has just been built)"
                              r".*Delivery: sloth-image build-1 to")
        self.assertNotIn("the run before", log)
        self.wait_for_result("ci.log")
        self.assertEqual(self.count_builds(), 1)
        self.assertEqual(self.sent_titles().count("build-1: PASS"), 2)
        self.assertEqual(len(fake_hawkbit.assigned), 1)
        self.assertEqual(self.sent("commit", "cd").strip(), self.head(self.ws))

    def test_says_how_to_follow_a_run(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            print_run_info(self.ws, "CD of main runs", "/x/sloth-cd.log", 4711)
        self.assertEqual([line.split(maxsplit=1)[1] for line in out.getvalue().splitlines()],
                         ["CD of main runs",
                          "https://github.com/o/ws/actions/workflows/pipeline.yml",
                          "tail -f /x/sloth-cd.log", "kill -INT -- -4711"])

    def test_what_does_not_start_ci(self):
        run_cli("hook", "dev")
        self.commit()
        git(self.ws, "branch", "other")
        self.assertNotIn("background", self.push("origin", "other"))
        hook = self.tmp / "ws.git/hooks/pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assertIn("rejected", self.push())
        hook.unlink()
        # Somebody else pushes; we fetch it.
        subprocess.run(["git", "clone", "-q", "-b", "dev", f"{self.tmp}/ws.git",
                        f"{self.tmp}/else"], check=True, capture_output=True)
        git(self.tmp / "else", "commit", "-q", "--allow-empty", "-m", "theirs")
        git(self.tmp / "else", "push", "-q")
        git(self.ws, "fetch", "-q")
        self.assertFalse((self.tmp / "ci.log").exists())
        run_cli("hook", "--remove")
        git(self.ws, "reset", "-q", "--hard", "origin/dev")
        self.commit()
        self.assertNotIn("background", self.push())

    def test_hook_of_somebody_else_stays(self):
        path = self.ws / ".git/hooks/reference-transaction"
        path.parent.mkdir(exist_ok=True)
        path.write_text("#!/bin/sh\n")
        self.assertEqual(run_cli("hook", "dev")[0], 2)
        self.assertEqual(run_cli("hook", "--remove")[0], 2)
        self.assertEqual(path.read_text(), "#!/bin/sh\n")

    def test_hook_with_a_bad_branch_name(self):
        for name in ("a b", "$(id)", "a;b", "..", "a)b"):
            self.assertEqual(run_cli("hook", name)[0], 2, name)
        with mock.patch.dict(os.environ, {"SLOTH_BOARD": "root@board.example"}):
            self.assertEqual(run_cli("hook", "--cd", "$(id)")[0], 2)
            self.assertEqual(run_cli("hook", "dev", "--cd", "dev")[0], 2)

    def test_hook_from_before_cd(self):
        """Its first line has only the branches of CI."""
        run_cli("hook", "dev", "feature/x")
        path = self.ws / ".git/hooks/reference-transaction"
        self.assertIn('Made by "sloth-pipeline hook dev feature/x"; run', path.read_text())
        self.assertIn("to dev or feature/x starts CI", run_cli("hook")[1])
        self.assertNotIn("CD", run_cli("hook")[1])


if __name__ == "__main__":
    unittest.main()
