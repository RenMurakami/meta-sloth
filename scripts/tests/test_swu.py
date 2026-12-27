"""Reading a .swu: the cpio index, hashing while reading, the rootfs scan."""

import contextlib
import hashlib
import io
import tempfile
import unittest

import fake_swu  # also makes sloth_pipeline importable
from sloth_pipeline.tools.swu._read_cpio import (
    CpioMemberReader, list_cpio_members, read_cpio_member)
from sloth_pipeline.tools.swu._read_files_of_rootfs import read_files_of_rootfs
from sloth_pipeline.tools.swu.read_swu import read_swu


class TestSwu(unittest.TestCase):
    def test_members_and_offsets(self):
        data = fake_swu.newc([("a", b"hello"), ("bb", b""), ("ccc", b"x" * 1001)])
        f = io.BytesIO(data)
        members = list_cpio_members(f)
        self.assertEqual(set(members), {"a", "bb", "ccc"})
        self.assertEqual(read_cpio_member(f, members, "a"), b"hello")
        self.assertEqual(read_cpio_member(f, members, "bb"), b"")
        self.assertEqual(read_cpio_member(f, members, "ccc"), b"x" * 1001)
        self.assertIsNone(read_cpio_member(f, members, "missing"))

    def test_not_a_cpio(self):
        with self.assertRaises(ValueError):
            list_cpio_members(io.BytesIO(b"PK\x03\x04 not a cpio archive" + b"\0" * 200))

    def test_member_reader_hashes_partial_reads(self):
        payload = bytes(range(256)) * 50
        f = io.BytesIO(fake_swu.newc([("p", payload)]))
        members = list_cpio_members(f)
        r = CpioMemberReader(f, *members["p"])
        self.assertEqual(r.read(10), payload[:10])
        self.assertEqual(r.finish(), hashlib.sha256(payload).hexdigest())

    def test_scan_rootfs(self):
        data = fake_swu.rootfs_targz("sloth-image", "prod")
        f = io.BytesIO(fake_swu.newc([("rootfs.tar.gz", data)]))
        members = list_cpio_members(f)
        reader = CpioMemberReader(f, *members["rootfs.tar.gz"])
        with contextlib.redirect_stdout(io.StringIO()):
            found = read_files_of_rootfs(reader, read={"etc/hwrevision"},
                                         exist={"usr/lib/firmware/rtl8822_setting.bin", "nope"})
        self.assertEqual(found["etc/hwrevision"]["data"], b"sloth-orin-nano-nvme 1.0\n")
        self.assertTrue(found["usr/lib/firmware/rtl8822_setting.bin"]["isfile"])
        self.assertNotIn("data", found["usr/lib/firmware/rtl8822_setting.bin"])
        self.assertNotIn("nope", found)
        self.assertEqual(reader.finish(), hashlib.sha256(data).hexdigest())

    def test_read_package(self):
        rootfs = fake_swu.rootfs_targz("sloth-image", "prod")
        with tempfile.NamedTemporaryFile() as f, contextlib.redirect_stdout(io.StringIO()):
            f.write(fake_swu.newc([("sw-description", b"text"), ("r.tar.gz", rootfs),
                                  ("other", b"x")]))
            f.flush()
            package = read_swu(f.name, "sloth-image", "r.tar.gz", {"etc/hwrevision"}, ())
            broken = read_swu(f.name, "sloth-image", "other", (), ())
        self.assertEqual(package.members, ["sw-description", "r.tar.gz", "other"])
        self.assertEqual((package.description, package.signature), (b"text", None))
        self.assertEqual(package.sha256["r.tar.gz"], hashlib.sha256(rootfs).hexdigest())
        self.assertEqual(package.sha256["other"], hashlib.sha256(b"x").hexdigest())
        self.assertEqual(list(package.rootfs), ["etc/hwrevision"])
        self.assertEqual(package.rootfs_error, "")
        self.assertIn("cannot read other", broken.rootfs_error)


if __name__ == "__main__":
    unittest.main()
