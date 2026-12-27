"""Gate 2 with a mock board: what it decides and what it writes to the archive."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import run_cli  # also makes sloth_pipeline importable
from sloth_pipeline.steps.step5_gate2._parse_check_output import find_failures, shorten_report
from sloth_pipeline.steps.step5_gate2._run_checks_on_board import _SECTIONS, run_checks_on_board
from sloth_pipeline.tools.board import ssh

ID = "20261225-1732-5fd8ed6"
BUILDINFO = f"SLOTH_BUILD_ID = {ID}\nIMAGE_BASENAME = sloth-image\n"
GOOD = "=== OTA\nINFO  build    x\nPASS  swupdate runs: active\n=== summary: 0 FAIL\n"
BAD = ("=== errors\nFAIL  unexpected errors: 1\nINFO    the error line\n"
       "=== network\nINFO  noise\n=== summary: 1 FAIL\n")


class TestGate2(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.archive = Path(tmp.name)
        self.dir = self.archive / ID
        self.dir.mkdir()
        self.write_status("checked")
        env = mock.patch.dict(os.environ, {"SLOTH_ARCHIVE": tmp.name, "SLOTH_BOARD": "root@board"})
        env.start()
        self.addCleanup(env.stop)

    def write_status(self, status):
        (self.dir / "build.json").write_text(json.dumps(
            {"id": ID, "status": "checked", "images": {"prod": {"status": status}}}))

    def image(self):
        return json.loads((self.dir / "build.json").read_text())["images"]["prod"]

    def gate2(self, output, *args, buildinfo=BUILDINFO):
        def mock_run(address, command, stdin=b"", timeout=60):
            return 0, buildinfo if "buildinfo" in command else output
        with mock.patch.object(ssh, "try_to_run_on_board", mock_run):
            return run_cli("gate2", *args)

    def test_pass_is_recorded(self):
        self.assertEqual(self.gate2(GOOD, ID)[0], 0)
        self.assertEqual(self.image()["status"], "verified")
        self.assertEqual(self.image()["gate2"]["verdict"], "pass")
        self.assertEqual((self.dir / "gate2-prod.txt").read_text(), GOOD)

    def test_fail_is_recorded(self):
        self.assertEqual(self.gate2(BAD)[0], 1)
        self.assertEqual(self.image()["status"], "rejected")
        self.assertEqual(self.image()["gate2"]["failed"], ["unexpected errors: 1"])

    def test_failed_gate1_stays_failed(self):
        self.write_status("failed")
        self.gate2(GOOD)
        self.assertEqual(self.image()["status"], "failed")

    def test_other_build_on_the_board_fails(self):
        status, out = self.gate2(GOOD, "20260101-0000-0000000")
        self.assertEqual(status, 1)
        self.assertIn("the board runs", out)
        self.assertFalse((self.dir / "gate2-prod.txt").exists())

    def test_build_that_is_not_archived(self):
        status, out = self.gate2(GOOD, buildinfo=BUILDINFO.replace(ID, "local"))
        self.assertEqual(status, 0)
        self.assertIn("not saved", out)

    def test_board_address_is_required(self):
        del os.environ["SLOTH_BOARD"]
        status, out = self.gate2(GOOD)
        self.assertEqual(status, 2)
        self.assertIn("SLOTH_BOARD", out)

    def test_board_that_is_switched_off(self):
        with mock.patch.object(ssh, "SSH", ("sh", "-c", "echo no route to host; exit 255")):
            status, out = run_cli("gate2")
        self.assertEqual(status, 2)
        self.assertIn("cannot reach the board", out)
        self.assertIn("no route to host", out)


class TestHelpers(unittest.TestCase):
    def test_failures(self):
        self.assertEqual(find_failures(GOOD), [])
        self.assertEqual(find_failures(BAD), ["unexpected errors: 1"])

    def test_unfinished_script_fails(self):
        cut = GOOD.replace("=== summary: 0 FAIL\n", "")
        self.assertEqual(find_failures(cut), ["sloth-target-check.sh did not finish"])
        self.assertEqual(len(find_failures("")), 1)

    def test_short_report_keeps_only_the_info_of_a_fail(self):
        text = shorten_report(BAD)
        self.assertIn("the error line", text)
        self.assertNotIn("noise", text)

    def test_the_board_gets_one_script_in_the_right_order(self):
        with mock.patch.object(ssh, "try_to_run_on_board", return_value=(0, GOOD)) as run:
            run_checks_on_board("root@board", "boot-1")
        script = run.call_args.kwargs["stdin"].decode()
        heads = [path.read_text().splitlines()[1] for path in sorted(_SECTIONS.iterdir())]
        self.assertGreater(len(heads), 10)
        places = [script.index(head) for head in heads]
        self.assertEqual(places, sorted(places))
        self.assertLess(script.index("pass() {"), places[1])
        self.assertTrue(script.endswith("exit $fails\n"))


if __name__ == "__main__":
    unittest.main()
