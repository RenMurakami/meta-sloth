"""deploy with a fake board: a good update, and each way it can go wrong."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401 - makes sloth_pipeline importable
from sloth_pipeline import board, cli
from sloth_pipeline.commands import deploy

NEW, OLD = "20261226-1000-bbbbbbb", "20261225-1732-aaaaaaa"
GATE2_PASS = "PASS  swupdate runs: active\n=== summary: 0 FAIL\n"
GATE2_FAIL = "FAIL  no failed units\n=== summary: 1 FAIL\n"


def state(build, boot, health="ok", image="sloth-image", machine="m"):
    return (f"BOOT_ID = {boot}\nSLOT = {boot % 2}\nHEALTH = {health}\n"
            f"SLOTH_BUILD_ID = {build}\nIMAGE_BASENAME = {image}\nMACHINE = {machine}\n")


class DeployTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / NEW
        self.dir.mkdir()
        (self.dir / "x.swu").write_bytes(b"swu")
        self.write_build("checked")
        for p in (mock.patch.dict(os.environ, {"SLOTH_ARCHIVE": tmp.name,
                                               "SLOTH_BOARD": "root@board"}),
                  mock.patch.object(board.time, "sleep"),
                  mock.patch.object(deploy, "BOOT_TIMEOUT", 0.2)):
            p.start()
            self.addCleanup(p.stop)

    def write_build(self, status):
        (self.dir / "build.json").write_text(json.dumps(
            {"id": NEW, "machine": "m", "status": "checked",
             "images": {"prod": {"status": status, "files": {"swu": "x.swu"}}}}))

    def image(self):
        return json.loads((self.dir / "build.json").read_text())["images"]["prod"]

    def deploy(self, states, gate2=GATE2_PASS, installed=True, build=NEW):
        """Run deploy; states are what the board answers, in order (the last repeats)."""
        self.calls, states = [], list(states)

        def try_run(address, command, stdin=b"", timeout=60):
            if command == board.STATE_COMMAND:
                now = states.pop(0) if len(states) > 1 else states[0]
                if now is None:
                    raise board.Unreachable("down")
                return 0, now
            self.calls.append("reboot" if "reboot" in command else "gate2")
            return 0, gate2

        def install(address, swu):
            self.calls.append("install")
            return installed, "SWUpdate *failed* !\n"

        with mock.patch.object(board, "try_run", try_run), \
                mock.patch.object(board, "install", install), \
                contextlib.redirect_stderr(io.StringIO()) as err, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            out.reconfigure = lambda **kw: None
            try:
                status = cli.main(["deploy", build])
            except SystemExit as e:
                status = e.code
        self.text = out.getvalue() + err.getvalue()
        return status

    def test_good_build(self):
        booting = state(NEW, 2, health="no")
        self.assertEqual(self.deploy([state(OLD, 1), state(OLD, 1), None, booting,
                                      state(NEW, 2)]), 0)
        self.assertEqual(self.calls, ["install", "reboot", "gate2"])
        self.assertEqual(self.image()["status"], "verified")

    def test_gate2_failure(self):
        self.assertEqual(self.deploy([state(OLD, 1), state(NEW, 2)], gate2=GATE2_FAIL), 1)
        self.assertEqual(self.image()["status"], "rejected")

    def test_refused_file_does_not_reboot(self):
        self.assertEqual(self.deploy([state(OLD, 1)], installed=False), 1)
        self.assertEqual(self.calls, ["install"])
        self.assertIn("NOT installed", self.text)
        self.assertEqual(self.image()["status"], "checked")

    def test_board_goes_back_to_the_old_build(self):
        failing = state(NEW, 2, health="no")
        self.assertEqual(self.deploy([state(OLD, 1), None, failing, None, state(OLD, 5)]), 1)
        self.assertEqual(self.calls, ["install", "reboot"])
        self.assertEqual(self.image()["status"], "rejected")
        self.assertIn(OLD, self.image()["gate2"]["failed"][0])

    def test_board_never_comes_back(self):
        self.assertEqual(self.deploy([state(OLD, 1), None]), 1)
        self.assertEqual(self.image()["status"], "rejected")
        self.assertIn("no healthy boot", self.text)

    def test_stops_before_touching_the_board(self):
        for name, now in (("already runs", state(NEW, 1)),
                          ("health gate", state(OLD, 1, health="no")),
                          ("the build is for", state(OLD, 1, machine="other"))):
            with self.subTest(name):
                self.assertEqual(self.deploy([now]), 2)
                self.assertEqual(self.calls, [])
                self.assertIn(name, self.text)

    def test_unusable_builds(self):
        self.assertEqual(self.deploy([state(OLD, 1)], build="20260101-0000-0000000"), 2)
        self.write_build("failed")
        self.assertEqual(self.deploy([state(OLD, 1)]), 2)
        self.assertIn("failed Gate 1", self.text)
        self.assertEqual(self.calls, [])


class InstallTest(unittest.TestCase):
    """board.install() with a local shell in place of ssh."""

    def install(self, script, size=9 << 20):
        with tempfile.NamedTemporaryFile() as f, \
                mock.patch.object(board, "SSH", ("sh", "-c", script)), \
                contextlib.redirect_stdout(io.StringIO()):
            f.write(b"x" * size)
            f.flush()
            return board.install("root@board", Path(f.name))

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
