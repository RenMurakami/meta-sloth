"""deploy with a mock board: a good update, and each way it can go wrong."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from mock_board import FAKE_GATE2_FAIL, FAKE_GATE2_PASS, FAKE_LOG, fake_state, mock_board
from test_support import run_cli  # also makes sloth_pipeline importable
from sloth_pipeline.steps.step5_gate2 import _run_checks_on_board
from sloth_pipeline.tools.board import ssh
from sloth_pipeline.tools.board.send_swu import send_swu

BOARD = "sloth_pipeline.tools.board"

NEW, OLD = "20261226-1000-bbbbbbb", "20261225-1732-aaaaaaa"


class TestDeploy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / NEW
        self.dir.mkdir()
        (self.dir / "x.swu").write_bytes(b"swu")
        self.write_build("checked")
        for p in (mock.patch.dict(os.environ, {"SLOTH_ARCHIVE": tmp.name,
                                               "SLOTH_BOARD": "root@board"}),
                  mock.patch("time.sleep"),
                  mock.patch(f"{BOARD}.wait_for_board._BOOT_TIMEOUT", 0.2),
                  mock.patch.object(_run_checks_on_board, "_RECONNECT_TIMEOUT", 0.2)):
            p.start()
            self.addCleanup(p.stop)

    def write_build(self, status):
        (self.dir / "build.json").write_text(json.dumps(
            {"id": NEW, "machine": "m", "status": "checked",
             "images": {"prod": {"status": status, "files": {"swu": "x.swu"}}}}))

    def image(self):
        return json.loads((self.dir / "build.json").read_text())["images"]["prod"]

    def deploy(self, states, build=NEW, **kw):
        return self.pipeline(["deploy", build], states, **kw)

    def pipeline(self, argv, states, **kw):
        """Run a command on a mock board; self.calls is what the board was told to do."""
        with mock_board(states, **kw) as self.calls:
            status, self.text = run_cli(*argv)
        return status

    def test_good_build(self):
        booting = fake_state(NEW, 2, health="no")
        self.assertEqual(self.deploy([fake_state(OLD, 1), fake_state(OLD, 1), None, booting,
                                      fake_state(NEW, 2), fake_state(NEW, 4)]), 0)
        self.assertEqual(self.calls, ["install", "reboot", "check", "reboot", "check"])
        self.assertEqual(self.image()["gate4"]["verdict"], "pass")
        self.assertTrue((self.dir / "gate4-prod.txt").is_file())
        self.assertEqual(self.image()["status"], "verified")

    def test_gate2_failure_goes_back(self):
        # Boot 1 is slot 1, boot 2 slot 0 and boot 3 slot 1 again.
        states = [fake_state(OLD, 1), fake_state(NEW, 2), None, fake_state(OLD, 3)]
        self.assertEqual(self.deploy(states, checks=[FAKE_GATE2_FAIL]), 1)
        self.assertEqual(self.calls, ["install", "reboot", "check", "log", "switch 1", "reboot"])
        self.assertEqual(self.image()["status"], "rejected")
        self.assertEqual((self.dir / "board-log-prod.txt").read_text(), FAKE_LOG)
        self.assertIn("rollback done: slot 1 runs sloth-image " + OLD, self.text)

    def test_gate4_failure_goes_back(self):
        states = [fake_state(OLD, 1), fake_state(NEW, 2), fake_state(NEW, 4), fake_state(OLD, 5)]
        self.assertEqual(self.deploy(states, checks=[FAKE_GATE2_PASS, FAKE_GATE2_FAIL]), 1)
        self.assertEqual(self.calls, ["install", "reboot", "check", "reboot", "check",
                                      "log", "switch 1", "reboot"])
        self.assertEqual(self.image()["gate2"]["verdict"], "pass")
        self.assertEqual(self.image()["gate4"]["verdict"], "fail")
        self.assertEqual(self.image()["status"], "rejected")

    def test_board_goes_back_by_itself_in_gate4(self):
        states = [fake_state(OLD, 1), fake_state(NEW, 2), None, fake_state(OLD, 5)]
        self.assertEqual(self.deploy(states), 1)
        self.assertEqual(self.calls, ["install", "reboot", "check", "reboot"])
        self.assertEqual(self.image()["status"], "rejected")
        self.assertIn(OLD, self.image()["gate4"]["failed"][0])

    def test_lost_connection_starts_over(self):
        new = fake_state(NEW, 2)
        self.assertEqual(self.pipeline(["gate2"], [new, None, new],
                                       checks=[None, FAKE_GATE2_PASS]), 0)
        self.assertEqual(self.calls, ["check", "check"])
        self.assertIn("starting over", self.text)
        self.assertEqual(self.image()["status"], "verified")

    def test_reboot_during_the_checks_fails(self):
        self.assertEqual(self.pipeline(["gate2"], [fake_state(NEW, 2), None, fake_state(NEW, 4)],
                                       checks=[None, FAKE_GATE2_PASS]), 1)
        self.assertEqual(self.image()["gate2"]["failed"],
                         ["the board rebooted during the checks"])

    def test_connection_lost_again_and_again(self):
        self.assertEqual(self.pipeline(["gate2"], [fake_state(NEW, 2)], checks=[None]), 1)
        self.assertEqual(self.calls, ["check"] * _run_checks_on_board._ATTEMPTS)

    def test_connection_lost_for_good(self):
        # Nothing can be rolled back, but the result and the reason are kept.
        self.assertEqual(self.deploy([fake_state(OLD, 1), fake_state(NEW, 2), None], checks=[None],
                                     log=None), 1)
        self.assertEqual(self.calls, ["install", "reboot", "check", "log"])
        self.assertEqual(self.image()["gate2"]["failed"],
                         ["the board cannot be reached any more"])
        self.assertIn("rollback FAIL: cannot reach the board", self.text)

    def test_gate4_command(self):
        states = [fake_state(NEW, 2), None, fake_state(NEW, 4)]
        self.assertEqual(self.pipeline(["gate4"], states), 0)
        self.assertEqual(self.calls, ["reboot", "check"])
        self.assertEqual(self.pipeline(["gate4"], [fake_state(NEW, 2), fake_state(NEW, 4)],
                                       checks=[FAKE_GATE2_FAIL]), 1)
        self.assertEqual(self.calls, ["reboot", "check"])
        self.assertEqual(self.pipeline(["gate4"], [fake_state(NEW, 2, health="no")]), 2)
        self.assertEqual(self.calls, [])

    def test_same_build_in_the_other_slot_fails_gate4(self):
        self.assertEqual(self.pipeline(["gate4"], [fake_state(NEW, 2), fake_state(NEW, 3)]), 1)
        self.assertIn("changed to slot 1", self.text)

    def test_rollback_command(self):
        states = [fake_state(NEW, 2), None, fake_state(OLD, 3)]
        self.assertEqual(self.pipeline(["rollback"], states), 0)
        self.assertEqual(self.calls, ["log", "switch 1", "reboot"])
        self.assertEqual(self.image()["status"], "checked")

    def test_rollback_needs_a_bootable_slot(self):
        self.assertEqual(self.pipeline(["rollback"], [fake_state(NEW, 2)], can_switch=False), 1)
        self.assertEqual(self.calls, ["log", "switch 1"])
        self.assertIn("still runs", self.text)

    def test_rollback_ends_in_the_same_slot(self):
        self.assertEqual(self.pipeline(["rollback"], [fake_state(NEW, 2), fake_state(NEW, 4)]), 1)
        self.assertIn("rollback FAIL: it runs slot 0", self.text)

    def test_rollback_board_never_comes_back(self):
        self.assertEqual(self.pipeline(["rollback"], [fake_state(NEW, 2), None]), 1)
        self.assertIn("no healthy boot", self.text)

    def test_refused_file_does_not_reboot(self):
        self.assertEqual(self.deploy([fake_state(OLD, 1)], installed=False), 1)
        self.assertEqual(self.calls, ["install"])
        self.assertIn("NOT installed", self.text)
        self.assertEqual(self.image()["status"], "checked")

    def test_board_goes_back_to_the_old_build(self):
        failing = fake_state(NEW, 2, health="no")
        states = [fake_state(OLD, 1), None, failing, None, fake_state(OLD, 5)]
        self.assertEqual(self.deploy(states), 1)
        self.assertEqual(self.calls, ["install", "reboot"])
        self.assertEqual(self.image()["status"], "rejected")
        self.assertIn(OLD, self.image()["gate2"]["failed"][0])

    def test_board_never_comes_back(self):
        self.assertEqual(self.deploy([fake_state(OLD, 1), None]), 1)
        self.assertEqual(self.image()["status"], "rejected")
        self.assertIn("no healthy boot", self.text)

    def test_stops_before_touching_the_board(self):
        for name, now in (("already runs", fake_state(NEW, 1)),
                          ("health gate", fake_state(OLD, 1, health="no")),
                          ("the build is for", fake_state(OLD, 1, machine="other"))):
            with self.subTest(name):
                self.assertEqual(self.deploy([now]), 2)
                self.assertEqual(self.calls, [])
                self.assertIn(name, self.text)

    def test_unusable_builds(self):
        self.assertEqual(self.deploy([fake_state(OLD, 1)], build="20260101-0000-0000000"), 2)
        self.write_build("failed")
        self.assertEqual(self.deploy([fake_state(OLD, 1)]), 2)
        self.assertIn("failed Gate 1", self.text)
        self.assertEqual(self.calls, [])


class TestSendSwu(unittest.TestCase):
    """send_swu() with a local shell in place of ssh."""

    def install(self, script, size=9 << 20):
        with tempfile.NamedTemporaryFile() as f, \
                mock.patch.object(ssh, "SSH", ("sh", "-c", script)), \
                contextlib.redirect_stdout(io.StringIO()):
            f.write(b"x" * size)
            f.flush()
            return send_swu("root@board", Path(f.name))

    def test_everything_is_sent(self):
        ok, out = self.install("wc -c")
        self.assertTrue(ok)
        self.assertEqual(out.strip(), str(9 << 20))

    def test_refusal_in_the_middle(self):
        ok, out = self.install("head -c 100 >/dev/null; echo '*failed*'; exit 1")
        self.assertFalse(ok)
        self.assertIn("*failed*", out)

    def test_much_output_does_not_block(self):
        ok, out = self.install("yes | head -c 1000000; cat >/dev/null")
        self.assertTrue(ok)
        self.assertEqual(len(out), 1000000)


if __name__ == "__main__":
    unittest.main()
