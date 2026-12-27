"""Hiding private values in logs.  All values here are made up."""

import os
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import fake_swu  # also makes sloth_pipeline importable
from sloth_pipeline.steps.step8_report._find_unmasked_values import find_unmasked_values
from sloth_pipeline.steps.step8_report._mask_private_values import mask_private_values
from sloth_pipeline.steps.step8_report import find_private_values

FAKE_KEY = "AAAAC3NzaC1lZDI1NTE5AAAAIexampleexampleexample"
FAKE_VALUES = [(fake_swu.PWHASH, "<password-hash>"), (FAKE_KEY, "<ssh-key>"),
               ("board.example", "<board>"), ("deerpc", "<pc-name>"), ("ren", "<user>")]


class TestMaskPrivateValues(unittest.TestCase):
    def check(self, before, after):
        masked = mask_private_values(before, FAKE_VALUES)
        self.assertEqual(masked, after)
        self.assertEqual(find_unmasked_values(masked, FAKE_VALUES), [])

    def test_known_values(self):
        self.check("$ /home/ren/yocto/run on DEERPC", "$ /home/<user>/yocto/run on <pc-name>")
        self.check("rendering children", "rendering children")
        self.check(f"ssh-ed25519 {FAKE_KEY} x", "ssh-ed25519 <ssh-key> x")
        self.check("ssh root@board.example", "ssh root@<board>")

    def test_password_hash_in_a_failed_do_rootfs(self):
        escaped = fake_swu.PWHASH.replace("$", "\\$")
        self.check(f"| NOTE: usermod with [-R /r -p '{fake_swu.PWHASH}' root]",
                   "| NOTE: usermod with [-R /r -p '<password-hash>' root]")
        self.check(f'usermod -p "{escaped}" root', 'usermod -p "<password-hash>" root')
        self.check("root:$y$j9T$other$hash:19000:0", "root:<password-hash>:19000:0")

    def test_addresses(self):
        self.check("eth0 has IPv4: inet 192.168.7.20/24", "eth0 has IPv4: inet <ip>/24")
        self.check("default via 10.1.2.3 dev eth0 src 172.20.10.4 metric 100",
                   "default via <ip> dev eth0 src <ip> metric 100")
        self.check("http://100.100.1.2:8080/, 203.0.113.9.", "http://<ip>:8080/, <ip>.")
        self.check("inet6 fe80::1a2b:3c4d/64 and fd7a:115c:a1e0::5", "inet6 <ip>/64 and <ip>")
        self.check("link/ether 02:00:5e:10:00:ff brd", "link/ether <mac> brd")

    def test_what_is_not_private_stays(self):
        for line in ("tensorrt-core/10.16.2.10-1/temp", "libcurand_10.3.10.19-1.bb",
                     "tensorrt-core.aarch64 10.16.2.10+1-r0",
                     "foo-1.2.3.4.tar.gz", "listening on 127.0.0.1:22 and 0.0.0.0:22",
                     "2026-12-26 04:39:41 - INFO", "PASS  /usr/lib/libnvinfer.so.10",
                     "FAIL  failed units: wpa_supplicant-nl80211@wlan0.service",
                     "PASS  sshd: no password auth: passwordauthentication no"):
            self.check(line, line)

    def test_other_secrets(self):
        self.check("mail a.b@example.org now", "mail <e-mail> now")
        self.check("SSID='My Home' psk=\"abc def\"", "SSID=<wifi-name> psk=<hidden>")
        self.check("wlan0: Trying to associate with SSID 'My Home'",
                   "wlan0: Trying to associate with SSID <wifi-name>")
        self.check("token ghp_" + "a1" * 18, "token <token>")
        self.check("sloth-01.tail1234.ts.net", "<tailnet-name>")
        self.check("/mnt/c/Users/Someone/x", "/mnt/c/Users/<user>/x")
        begin, end = ("-----%s PRIVATE KEY-----" % w for w in ("BEGIN", "END"))
        self.check(f"a\n| {begin}\n| MIIabc\n| {end}\nb", "a\n| <private-key>\nb")
        self.check(f"cut off {begin}\nMIIabc", "cut off <private-key>")


class TestFindUnmaskedValues(unittest.TestCase):
    def test_each_sign(self):
        for text, label in ((fake_swu.PWHASH, "password-hash"), ("x$6$ab", "password hash"),
                            ("at 192.168.7.20", "IP address"), ("fe80::1", "IP address"),
                            ("Xboard.exampleX", "board"), ("tskey-auth", "token")):
            self.assertIn(label, find_unmasked_values(text, FAKE_VALUES), text)


class TestFindPrivateValues(unittest.TestCase):
    def test_read_from_this_pc(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "hash").write_text(fake_swu.PWHASH + "\n")
            (tmp / "keys").write_text(f"# note\nssh-ed25519 {FAKE_KEY} ren at home\n")
            (tmp / "sign").write_text("-----BEGIN X-----\nMIIsecretline\n-----END X-----\n")
            (tmp / "login").write_text("HAWKBIT_USER=sloth\nHAWKBIT_PASSWORD='made=up'\n")
            fake_cfg = types.SimpleNamespace(board="root@board.example", pwhash=tmp / "hash",
                                             keys=tmp / "keys", sign_key=tmp / "sign",
                                             hawkbit_login=tmp / "login")
            with mock.patch("socket.gethostname", return_value="deerpc"), \
                 mock.patch.object(Path, "home", return_value=Path("/home/deeruser")), \
                 mock.patch.dict(os.environ, {"USER": "root"}):
                values = dict(find_private_values(fake_cfg))
        self.assertEqual(values, {
            fake_swu.PWHASH: "<password-hash>", FAKE_KEY: "<ssh-key>",
            "ren at home": "<ssh-key-comment>", "MIIsecretline": "<private-key>",
            "board.example": "<board>", "deerpc": "<pc-name>", "deeruser": "<user>",
            "made=up": "<server-password>"})  # not the user name: "sloth" is everywhere

    def test_missing_files(self):
        none = Path("/nonexistent")
        fake_cfg = types.SimpleNamespace(board=None, pwhash=none, keys=none, sign_key=none,
                                         hawkbit_login=none)
        self.assertTrue(all(new in ("<user>", "<pc-name>")
                            for _, new in find_private_values(fake_cfg)))


if __name__ == "__main__":
    unittest.main()
