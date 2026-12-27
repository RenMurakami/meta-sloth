"""cd, second half: the board starts the build, Gates 2 and 4 run, a bad build goes back."""

import json
import sys
import unittest
from unittest import mock

import support
from fake_board import GATE2_FAIL, GATE2_PASS, LOG, state
from fake_cd import NEW, OLD, WAIT, CdTestCase
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step4_install import wait_for_start
from sloth_pipeline.steps.step5_gate2 import run_checks_on_board
from sloth_pipeline.tools.hawkbit.read_update_state import AFTER_RESTART

# The module: commands.cd_command is the function in it.
CD_COMMAND = sys.modules["sloth_pipeline.commands.cd_command"]


class OnBoardTest(CdTestCase):
    def result(self):
        """What GitHub shows: the state, and {part: passed}."""
        names = ("delivery", "start", "gate2", "gate4", "rollback")
        found = {name: self.sent(f"{name}.status", "cd-log") for name in names}
        return (self.sent("state", "cd-log").strip(),
                {name: status == "0\n" for name, status in found.items() if status})

    def build_status(self):
        path = self.tmp / "archive" / NEW / "build.json"
        return json.loads(path.read_text())["images"]["prod"]["status"]

    def test_good_build(self):
        self.assertEqual(self.cd(), 0, self.text)
        self.assertEqual(self.calls, ["check", "reboot", "check"])
        self.assertEqual(self.result(), ("success", {"delivery": True, "start": True,
                                                     "gate2": True, "gate4": True}))
        self.assertEqual(self.sent("title", "cd-log"), "build-1: PASS\n")
        self.assertEqual(self.sent("commit", "cd-log").strip(), self.head(self.ws))
        self.assertIn("swupdate runs", self.sent("gate4.txt", "cd-log"))
        self.assertIn("branches: [cd-log]", self.sent(".github/workflows/cd-log.yml", "cd-log"))
        self.assertEqual(self.sent("state"), "success\n")  # that of CI stays
        self.assertEqual(self.build_status(), "verified")

    def test_says_when_to_switch_the_board_off(self):
        self.hawkbit.board = [("running", "")] + [("retrieved", "")] * 5 + [("finished", "")]
        self.assertEqual(self.cd(written=[False, False, True, None, True]), 0, self.text)
        self.assertEqual([line for line in self.text.splitlines() if "board" in line][2:7],
                         ["  waiting for the board to fetch it",
                          "  the board is writing it; leave it switched on",
                          "  written; now switch the board off and on once",
                          "  the board does not answer: it is off, or it is starting",
                          "  the board has started it"])

    def test_board_is_not_switched_on(self):
        """The yellow dot stays, and a later cd goes on."""
        self.hawkbit.board = []
        with mock.patch(f"{WAIT}.TIMEOUT", 0.1):
            self.assertEqual(self.cd(), 0, self.text)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.result(), ("pending", {"delivery": True}))
        self.assertEqual(self.sent("title", "cd-log"),
                         "build-1: delivered, waiting for the board\n")
        self.assertIn("To go on later:  sloth-pipeline cd dev", self.text)
        self.hawkbit.board = [("finished", "")]
        self.assertEqual(self.cd(), 0, self.text)
        self.assertEqual(self.result()[0], "success")

    def test_ctrl_c_while_waiting(self):
        self.hawkbit.board = []
        self.sleep.side_effect = KeyboardInterrupt
        self.assertEqual(self.cd(), 0, self.text)
        self.assertEqual(self.result()[0], "pending")

    def test_gate2_failure_goes_back(self):
        self.assertEqual(self.cd(states=[state(NEW, 2), state(OLD, 3)], checks=[GATE2_FAIL]), 1)
        self.assertEqual(self.calls, ["check", "log", "switch 1", "reboot"])
        self.assertEqual(self.result(), ("failure", {"delivery": True, "start": True,
                                                     "gate2": False, "rollback": True}))
        self.assertEqual(self.build_status(), "rejected")
        # The log of the board can hold private values, so it stays on this PC.
        self.assertEqual((self.tmp / "archive" / NEW / "board-log-prod.txt").read_text(), LOG)
        self.assertNotIn(LOG.strip(), self.sent("rollback.txt", "cd-log"))
        self.assertEqual(self.cd(), 1)  # a rejected build is not delivered again
        self.assertEqual(self.calls, [])

    def test_gate4_failure_goes_back(self):
        states = [state(NEW, 2), state(NEW, 4), state(OLD, 5)]
        self.assertEqual(self.cd(states=states, checks=[GATE2_PASS, GATE2_FAIL]), 1)
        self.assertEqual(self.calls, ["check", "reboot", "check", "log", "switch 1", "reboot"])
        self.assertEqual(self.result()[1], {"delivery": True, "start": True, "gate2": True,
                                            "gate4": False, "rollback": True})

    def test_board_could_not_start_it(self):
        self.hawkbit.board = [("retrieved", ""), ("error", AFTER_RESTART)]
        self.assertEqual(self.cd(), 1)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.result(), ("failure", {"delivery": True, "start": False}))
        self.assertIn("went back to the old build by itself", self.sent("start.txt", "cd-log"))
        self.assertEqual(self.build_status(), "rejected")

    def test_board_could_not_install_it(self):
        """For example a connection that broke: the build is not to blame, so cd can try again."""
        self.hawkbit.board = [("error", "Image invalid or corrupted")]
        self.assertEqual(self.cd(), 1)
        self.assertIn("Image invalid", self.sent("start.txt", "cd-log"))
        self.assertEqual(self.build_status(), "checked")
        self.hawkbit.board = [("running", ""), ("finished", "")]
        self.assertEqual(self.cd(), 0, self.text)
        self.assertEqual((len(self.hawkbit.assigned), self.hawkbit.uploads), (2, 1))

    def test_newer_build_takes_over(self):
        self.sleep.side_effect = lambda _: self.hawkbit.assign(99, [])
        self.assertEqual(self.cd(), 1)
        self.assertEqual(self.calls, [])
        self.assertIn("another build was assigned", self.sent("start.txt", "cd-log"))
        self.assertEqual(self.build_status(), "checked")

    def test_newer_build_takes_over_just_after_the_start(self):
        self.hawkbit.board = [("finished", "")]
        lock = allow_only_one_run

        def lock_later(path, message):
            if path == Settings().cd_lock and self.hawkbit.assigned:
                self.hawkbit.assign(99, [])
            return lock(path, message)
        with mock.patch.object(CD_COMMAND, "allow_only_one_run", lock_later):
            self.assertEqual(self.cd(), 1)
        self.assertEqual(self.calls, [])
        self.assertIn("another build was assigned", self.text)

    def test_board_cannot_be_reached(self):
        self.assertEqual(self.cd(states=[None]), 1)
        self.assertEqual(self.sleep.call_args_list.count(mock.call(30)), 2)
        self.assertEqual(self.result()[1], {"delivery": True, "start": False})
        self.assertEqual(self.build_status(), "checked")  # nothing is known about it
        self.assertEqual(self.cd(states=[None, state(NEW, 2), state(NEW, 2), state(NEW, 4)]), 0)

    def test_board_runs_another_build(self):
        """Somebody went back by hand: that build is not checked and not rolled back."""
        self.assertEqual(self.cd(states=[state(OLD, 3)]), 1)
        self.assertEqual(self.calls, [])
        self.assertIn(f"the board runs {OLD}", self.sent("start.txt", "cd-log"))

    def test_the_board_sends_the_note_that_is_expected(self):
        script = support.SCRIPTS.parent / "recipes-core/sloth-ota/files/sloth-hawkbit"
        self.assertIn(f'"details\\":[\\"{AFTER_RESTART}\\"]', script.read_text())


class WaitTest(unittest.TestCase):
    def test_waits_one_hour(self):
        self.assertEqual((wait_for_start.TIMEOUT, wait_for_start.POLL), (3600, 15))

    def test_a_stall_of_tailscale_fails_no_build(self):
        self.assertGreater(run_checks_on_board.RECONNECT_TIMEOUT, 8 * 60)


if __name__ == "__main__":
    unittest.main()
