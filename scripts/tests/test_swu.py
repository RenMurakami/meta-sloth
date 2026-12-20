"""Reading a .swu: the cpio index, hashing while reading, the rootfs scan."""

import contextlib
import hashlib
import io
import unittest

import support  # also puts sloth_pipeline on sys.path
from sloth_pipeline import swu


class CpioTest(unittest.TestCase):
    def test_members_and_offsets(self):
        data = support.newc([("a", b"hello"), ("bb", b""), ("ccc", b"x" * 1001)])
        f = io.BytesIO(data)
        members = swu.cpio_members(f)
        self.assertEqual(set(members), {"a", "bb", "ccc"})
        self.assertEqual(swu.read_member(f, members, "a"), b"hello")
        self.assertEqual(swu.read_member(f, members, "bb"), b"")
        self.assertEqual(swu.read_member(f, members, "ccc"), b"x" * 1001)
        self.assertIsNone(swu.read_member(f, members, "missing"))

    def test_not_a_cpio(self):
        with self.assertRaises(ValueError):
            swu.cpio_members(io.BytesIO(b"PK\x03\x04 not a cpio archive" + b"\0" * 200))

    def test_member_reader_hashes_partial_reads(self):
        payload = bytes(range(256)) * 50
        f = io.BytesIO(support.newc([("p", payload)]))
        members = swu.cpio_members(f)
        r = swu.MemberReader(f, *members["p"])
        self.assertEqual(r.read(10), payload[:10])
        self.assertEqual(r.finish(), hashlib.sha256(payload).hexdigest())
        self.assertEqual(swu.member_sha256(f, members, "p"), hashlib.sha256(payload).hexdigest())

    def test_scan_rootfs(self):
        data = support.rootfs_targz("sloth-image", "prod")
        f = io.BytesIO(support.newc([("rootfs.tar.gz", data)]))
        members = swu.cpio_members(f)
        reader = swu.MemberReader(f, *members["rootfs.tar.gz"])
        with contextlib.redirect_stdout(io.StringIO()):
            found = swu.scan_rootfs(reader, read={"etc/hwrevision"},
                                    exist={"usr/lib/firmware/rtl8822_setting.bin", "nope"})
        self.assertEqual(found["etc/hwrevision"]["data"], b"sloth-orin-nano-nvme 1.0\n")
        self.assertTrue(found["usr/lib/firmware/rtl8822_setting.bin"]["isfile"])
        self.assertNotIn("data", found["usr/lib/firmware/rtl8822_setting.bin"])
        self.assertNotIn("nope", found)
        self.assertEqual(reader.finish(), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    unittest.main()
