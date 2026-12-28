"""Everything `cd` works with: a build that passed CI, "GitHub", hawkBit and a board."""

import os
from unittest import mock

from shared.fake_github import TestCaseGithub
from shared.fake_hawkbit import FAKE_LOGIN, FakeHawkbit
from shared.mock_board import fake_state, mock_board
from shared.test_support import run_cli

NEW, OLD = "build-1", "the-build-before"
WAIT = "sloth_pipeline.steps.step4_install.delivery.start"


class TestCaseCd(TestCaseGithub):
    """cd() runs the command.  Unless a test changes it, the board starts the build."""

    def setUp(self):
        super().setUp()
        self.fake_hawkbit = FakeHawkbit()
        self.addCleanup(self.fake_hawkbit.stop)
        self.fake_hawkbit.board = [("running", ""), ("retrieved", ""), ("finished", "")]
        self.fake_login = self.tmp / "login"
        self.fake_login.write_text("HAWKBIT_USER={}\nHAWKBIT_PASSWORD={}\n".format(*FAKE_LOGIN))
        for patch in (
                mock.patch.dict(os.environ, {"SLOTH_HAWKBIT_URL": self.fake_hawkbit.url,
                                             "SLOTH_HAWKBIT_LOGIN": str(self.fake_login),
                                             "SLOTH_BOARD": "root@board.example"}),
                mock.patch("sloth_pipeline.tools.board.wait_for_board._BOOT_TIMEOUT", 0.2),
                mock.patch(f"{WAIT}._TIMEOUT", 5)):
            patch.start()
            self.addCleanup(patch.stop)
        patch = mock.patch("time.sleep")
        self.mock_sleep = patch.start()
        self.addCleanup(patch.stop)
        run_cli("ci")

    def cd(self, *args, states=(fake_state(NEW, 2), fake_state(NEW, 2), fake_state(NEW, 4)), **kw):
        """Run cd; self.calls is what the board was told to do."""
        with mock_board(states, **kw) as self.calls:
            status, self.text = run_cli("cd", *args)
        return status
