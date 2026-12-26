"""Everything `cd` works with: a build that passed CI, "GitHub", hawkBit and a board."""

import os
from unittest import mock

from fake_board import fake_board, state
from fake_github import GithubTestCase
from fake_hawkbit import LOGIN, FakeHawkbit
from support import run_cli

NEW, OLD = "build-1", "the-build-before"
WAIT = "sloth_pipeline.steps.step4_install.wait_for_start"


class CdTestCase(GithubTestCase):
    """cd() runs the command.  Unless a test changes it, the board starts the build."""

    def setUp(self):
        super().setUp()
        self.hawkbit = FakeHawkbit()
        self.addCleanup(self.hawkbit.stop)
        self.hawkbit.board = [("running", ""), ("retrieved", ""), ("finished", "")]
        self.login = self.tmp / "login"
        self.login.write_text("HAWKBIT_USER={}\nHAWKBIT_PASSWORD={}\n".format(*LOGIN))
        for patch in (
                mock.patch.dict(os.environ, {"SLOTH_HAWKBIT_URL": self.hawkbit.url,
                                             "SLOTH_HAWKBIT_LOGIN": str(self.login),
                                             "SLOTH_BOARD": "root@board.example"}),
                mock.patch("sloth_pipeline.tools.board.wait_for_healthy_boot.BOOT_TIMEOUT", 0.2),
                mock.patch(f"{WAIT}.TIMEOUT", 5)):
            patch.start()
            self.addCleanup(patch.stop)
        sleep = mock.patch("time.sleep")
        self.sleep = sleep.start()
        self.addCleanup(sleep.stop)
        run_cli("ci")

    def cd(self, *args, states=(state(NEW, 2), state(NEW, 2), state(NEW, 4)), **kw):
        """Run cd; self.calls is what the board was told to do."""
        with fake_board(states, **kw) as self.calls:
            status, self.text = run_cli("cd", *args)
        return status
