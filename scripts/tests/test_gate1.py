"""Gate 1 on fake .swu files: a good build passes, and each fault fails its check."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fake_swu  # also makes sloth_pipeline importable
from sloth_pipeline.common.parse_buildinfo import parse_buildinfo
from sloth_pipeline.steps.step3_gate1._check_results import decide_verdict
from sloth_pipeline.steps.step3_gate1._format_report import format_report
from sloth_pipeline.steps.step3_gate1._run_all_checks import run_all_checks
from sloth_pipeline.steps.step3_gate1.checks.check_root_has_password import (
    check_root_has_password)
from sloth_pipeline.steps.step3_gate1 import run_gate1


def results_of(tmp, **kw):
    files, exp = fake_swu.make_build(tmp, **kw)
    with contextlib.redirect_stdout(io.StringIO()):
        results = run_all_checks(files, exp)
    return {r["check"]: r for r in results}, results


class TestGate1(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def assertResult(self, by_check, name, result):
        self.assertIn(name, by_check)
        self.assertEqual(by_check[name]["result"], result, by_check[name])

    def test_good_prod_build_passes(self):
        by_check, results = results_of(self.tmp, kind="prod")
        self.assertEqual(decide_verdict(results), "pass", results)
        self.assertResult(by_check, "no bench tools", "PASS")
        self.assertResult(by_check, "sshd policy", "PASS")
        self.assertResult(by_check, "payload checksums", "PASS")
        self.assertResult(by_check, ".swu size", "INFO")

    def test_good_dev_build_passes(self):
        by_check, results = results_of(self.tmp, kind="dev")
        self.assertEqual(decide_verdict(results), "pass", results)
        self.assertNotIn("no bench tools", by_check)
        self.assertResult(by_check, "sshd policy", "INFO")

    def test_not_a_swu(self):
        files, exp = fake_swu.make_build(self.tmp)
        files["swu"].write_bytes(b"\0" * 200)
        results = run_all_checks(files, exp)
        self.assertEqual([r["check"] for r in results], [".swu archive"])
        self.assertEqual(decide_verdict(results), "fail")

    def test_missing_member(self):
        by_check, _ = results_of(self.tmp, drop_member="tegra-bl.cap")
        self.assertResult(by_check, ".swu contents", "FAIL")

    def test_other_machine(self):
        by_check, _ = results_of(self.tmp, sw_machine="sloth-orin-nano-sd")
        self.assertResult(by_check, "sw-description machine", "FAIL")

    def test_by_partlabel_slots(self):  # F4
        by_check, _ = results_of(self.tmp, device="/dev/disk/by-partlabel")
        self.assertResult(by_check, "sw-description slots (F4)", "FAIL")

    def test_checksum_mismatch(self):
        by_check, _ = results_of(self.tmp, bad_sha=True)
        self.assertResult(by_check, "payload checksums", "FAIL")

    def test_file_without_checksum(self):
        by_check, _ = results_of(self.tmp, cap_sha=False)
        self.assertResult(by_check, "payload checksums", "FAIL")
        self.assertIn("tegra-bl.cap", by_check["payload checksums"]["detail"])

    def test_signature(self):
        by_check, _ = results_of(self.tmp)
        self.assertResult(by_check, "signature", "PASS")
        self.assertResult(by_check, "update public key", "PASS")
        by_check, _ = results_of(self.tmp, signed_by=None)
        self.assertResult(by_check, "signature", "FAIL")
        by_check, _ = results_of(self.tmp, signed_by="someone else")
        self.assertResult(by_check, "signature", "FAIL")

    def test_public_key_in_image(self):
        by_check, _ = results_of(self.tmp, board_key="someone else")
        self.assertResult(by_check, "update public key", "FAIL")
        by_check, _ = results_of(self.tmp, drop=("usr/share/swupdate/swupdate.pem",))
        self.assertResult(by_check, "update public key", "FAIL")

    def test_other_build_id(self):
        by_check, _ = results_of(self.tmp, build_id="20200101-0000-0000000")
        self.assertResult(by_check, "build ID", "FAIL")

    def test_empty_root_password(self):
        by_check, _ = results_of(self.tmp, shadow_pw="")
        self.assertResult(by_check, "root password", "FAIL")

    def test_locked_root_password_warns(self):
        by_check, results = results_of(self.tmp, shadow_pw="!")
        self.assertResult(by_check, "root password", "WARN")
        self.assertEqual(decide_verdict(results), "pass")

    def test_authorized_keys_mode(self):
        by_check, _ = results_of(self.tmp, key_mode=0o644)
        self.assertResult(by_check, "root authorized_keys", "FAIL")

    def test_authorized_keys_missing(self):
        by_check, _ = results_of(self.tmp, kind="prod", drop=("root/.ssh/authorized_keys",))
        self.assertResult(by_check, "root authorized_keys", "FAIL")
        by_check, _ = results_of(self.tmp, kind="dev", drop=("root/.ssh/authorized_keys",))
        self.assertResult(by_check, "root authorized_keys", "WARN")

    def test_wifi_file_missing(self):  # F5
        by_check, _ = results_of(self.tmp, drop=("usr/lib/firmware/rtl8822_setting.bin",))
        self.assertResult(by_check, "Wi-Fi setting file (F5)", "FAIL")

    def test_hwrevision(self):
        by_check, _ = results_of(self.tmp, hwrevision="jetson-orin-nano-devkit")
        self.assertResult(by_check, "hwrevision", "FAIL")

    def test_tnspec_and_minimal_boot(self):  # F2, F3
        by_check, _ = results_of(self.tmp, testdata={"TNSPEC_MACHINE": "sloth-orin-nano-nvme",
                                                    "TEGRA_MINIMAL_BOOT": "1"})
        self.assertResult(by_check, "TNSPEC_MACHINE (F2)", "FAIL")
        self.assertResult(by_check, "TEGRA_MINIMAL_BOOT (F3)", "FAIL")

    def test_bench_tool_in_prod(self):
        by_check, _ = results_of(self.tmp, kind="prod", manifest_extra=("gst-shark",))
        self.assertResult(by_check, "no bench tools", "FAIL")
        self.assertIn("gst-shark", by_check["no bench tools"]["detail"])

    def test_size_change_warns(self):
        files, exp = fake_swu.make_build(self.tmp)
        size = files["swu"].stat().st_size
        with contextlib.redirect_stdout(io.StringIO()):
            exp.prev = (size, "earlier")
            same = {r["check"]: r for r in run_all_checks(files, exp)}
            exp.prev = (size * 2, "earlier")
            half = {r["check"]: r for r in run_all_checks(files, exp)}
        self.assertResult(same, ".swu size", "PASS")
        self.assertResult(half, ".swu size", "WARN")


class TestHelpers(unittest.TestCase):
    def test_password_state(self):
        for shadow, result, words in ((b"root:$6$a$b:1::::::\n", "PASS", "set"),
                                      (b"root:!:1::::::\n", "WARN", "locked"),
                                      (b"root:*:1::::::\n", "WARN", "locked"),
                                      (b"root::1::::::\n", "FAIL", "EMPTY"),
                                      (b"daemon:*:1::::::\n", "FAIL", "no root entry")):
            mock_image = mock.Mock()
            mock_image.content.return_value = shadow
            with self.subTest(shadow):
                found, detail = check_root_has_password(mock_image)
                self.assertEqual(found, result)
                self.assertTrue(detail.startswith(words), detail)

    def test_parse_buildinfo(self):
        bi = parse_buildinfo(b"Build Configuration:  |\nSLOTH_BUILD_ID = x-1\n"
                             b"meta-sloth = dev:abc -- modified\nMACHINE = m\n")
        self.assertEqual(bi, {"SLOTH_BUILD_ID": "x-1", "MACHINE": "m"})

    def test_verdict_and_report(self):
        results = [{"check": "a", "result": "PASS", "detail": "ok"},
                   {"check": "b", "result": "WARN", "detail": "hm"}]
        self.assertEqual(decide_verdict(results), "pass")
        text = format_report("prod", "sloth-image", results)
        self.assertTrue(text.endswith("  => PASS (0 FAIL, 1 WARN)\n"))
        results.append({"check": "c", "result": "FAIL", "detail": "bad"})
        self.assertEqual(decide_verdict(results), "fail")

    def test_record_writes_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                g = run_gate1(None, {}, "dev", "sloth-image-dev", {}, "the archive", Path(tmp))
            self.assertEqual(g["verdict"], "fail")
            self.assertEqual((Path(tmp) / "gate1-dev.txt").read_text(), out.getvalue())


if __name__ == "__main__":
    unittest.main()
