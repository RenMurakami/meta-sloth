"""Builders for small fake .swu files, shaped like the real ones.

Run the tests with:  python3 -m unittest discover -s meta-sloth/scripts/tests

A real .swu is about 1-2.5 GB; these are a few KB but have the same layout:
a newc cpio with sw-description, a rootfs .tar.gz, the capsule, the ESP
archive and the Lua script.  Each builder argument breaks one thing, so a
test can show that the matching Gate 1 check fails.
"""

import gzip
import hashlib
import io
import json
import subprocess
import sys
import tarfile
import tempfile
from functools import lru_cache
from pathlib import Path

# Make the sloth_pipeline package importable however the tests are started.
SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

MACHINE = "sloth-orin-nano-nvme"
BUILD_ID = "20261219-1200-abcdef0"
KEY = b"ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIExampleExampleExampleExampleExample test@host\n"
# A crypt(3)-shaped value; not the hash of any password.
PWHASH = "$6$saltsalt$" + "x" * 86


@lru_cache(maxsize=None)
def key_pair(name):
    """A throwaway RSA key pair as (private, public) PEM, one per name."""
    with tempfile.TemporaryDirectory() as tmp:
        key = Path(tmp) / "key"
        subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt",
                        "rsa_keygen_bits:2048", "-out", str(key)],
                       check=True, capture_output=True)
        pub = subprocess.run(["openssl", "pkey", "-in", str(key), "-pubout"],
                             check=True, capture_output=True).stdout
        return key.read_bytes(), pub


def sign(data, name):
    """Sign data the way meta-swupdate does with SWUPDATE_SIGNING = "RSA-PSS"."""
    with tempfile.TemporaryDirectory() as tmp:
        key, d = Path(tmp) / "key", Path(tmp) / "data"
        key.write_bytes(key_pair(name)[0])
        d.write_bytes(data)
        return subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(key),
                               "-sigopt", "rsa_padding_mode:pss",
                               "-sigopt", "rsa_pss_saltlen:-2", str(d)],
                              check=True, capture_output=True).stdout


def newc(entries):
    """A newc cpio archive of [(name, bytes)], as SWUpdate's .swu uses."""
    out = bytearray()
    for ino, (name, data) in enumerate(list(entries) + [("TRAILER!!!", b"")], start=1):
        nb = name.encode() + b"\0"
        fields = (ino, 0o100644, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(nb), 0)
        out += b"070701" + "".join(f"{v:08x}" for v in fields).encode() + nb
        out += b"\0" * (-len(out) % 4)
        out += data
        out += b"\0" * (-len(out) % 4)
    return bytes(out)


def rootfs_targz(image, kind, shadow_pw=PWHASH, key_mode=0o600, hwrevision=MACHINE,
                 build_id=BUILD_ID, board_key="ours", drop=()):
    """A rootfs .tar.gz holding the files Gate 1 looks at (minus those in drop)."""
    files = {
        "etc/buildinfo": (f"-----------------------\nBuild Configuration:  |\n"
                          f"-----------------------\nSLOTH_BUILD_ID = {build_id}\n"
                          f"MACHINE = {MACHINE}\nIMAGE_BASENAME = {image}\n"
                          f"L4T_VERSION = 39.2.1\n").encode(),
        "etc/shadow": f"root:{shadow_pw}:20000:0:99999:7:::\n".encode(),
        "etc/hwrevision": f"{hwrevision} 1.0\n".encode(),
        "root/.ssh/authorized_keys": KEY,
        "usr/lib/firmware/rtl8822_setting.bin": b"\x00" * 16,
        "usr/lib/udev/rules.d/61-sloth-bootdisk.rules": b"# rule\n",
        "usr/share/swupdate/swupdate.pem": key_pair(board_key)[1],
    }
    if kind == "prod":
        files["etc/ssh/sshd_config.d/10-sloth-hardening.conf"] = b"PasswordAuthentication no\n"
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
        with tarfile.open(fileobj=gz, mode="w") as t:
            for name, data in files.items():
                if name in drop:
                    continue
                ti = tarfile.TarInfo("./" + name)
                ti.size = len(data)
                ti.mode = key_mode if name == "root/.ssh/authorized_keys" else 0o644
                t.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


def sw_description(rootfs_name, rootfs_sha, lua_sha, cap_sha, machine=MACHINE,
                   device="/dev/disk/sloth-boot"):
    """Two slots, each writing the other one, as OE4T's sw-description does."""
    slots = []
    for slot, part in (("slot_a", "APP_b"), ("slot_b", "APP")):
        slots.append(f"""
            {slot} : {{
                images: (
                    {{
                        filename = "{rootfs_name}";
                        type = "archive";
                        device = "{device}/{part}";
                        sha256 = "{rootfs_sha}";
                    }}
                );
                files: (
                    {{
                        filename = "tegra-bl.cap";
                        path = "/boot/efi/EFI/UpdateCapsule/TEGRA_BL.Cap";
                        {cap_sha}
                    }}
                );
                scripts: (
                    {{
                        filename = "tegra-swupdate-script.lua";
                        type = "lua"
                        sha256 = "{lua_sha}";
                    }}
                );
            }};""")
    return (f"software =\n{{\n\tversion = \"0.1\";\n\n\t{machine} = {{\n"
            f"\t\thardware-compatibility: [ \"1.0\" ]\n\t\tsystem = {{"
            + "".join(slots) + "\n\t\t};\n\t}\n}\n").encode()


def make_build(tmp, kind="prod", sw_machine=MACHINE, device="/dev/disk/sloth-boot",
               bad_sha=False, cap_sha=True, signed_by="ours", manifest_extra=(), testdata=None, drop_member=None,
               **rootfs_args):
    """Write a fake build into tmp; return (files, exp) as gate1.check() takes them."""
    image = "sloth-image" if kind == "prod" else "sloth-image-dev"
    rootfs_name = f"{image}-{MACHINE}.rootfs.tar.gz"
    rootfs = rootfs_targz(image, kind, **rootfs_args)
    lua = b"function postinst() return true, '' end\n"
    rootfs_sha = hashlib.sha256(rootfs).hexdigest()
    if bad_sha:
        rootfs_sha = "0" * 64
    cap = b"CAPSULE"
    cap_line = f'sha256 = "{hashlib.sha256(cap).hexdigest()}";' if cap_sha else ""
    desc = sw_description(rootfs_name, rootfs_sha, hashlib.sha256(lua).hexdigest(), cap_line,
                          machine=sw_machine, device=device)
    members = [("sw-description", desc)]
    if signed_by:
        members.append(("sw-description.sig", sign(desc, signed_by)))
    members += [
        (rootfs_name, rootfs),
        ("tegra-bl.cap", cap),
        (f"tegra-espimage-{MACHINE}.tar.gz", b"ESP"),
        ("tegra-swupdate-script.lua", lua),
    ]
    members = [m for m in members if m[0] != drop_member]

    tmp = Path(tmp)
    files = {
        "swu": tmp / f"{image}-{MACHINE}.swu",
        "manifest": tmp / f"{image}-{MACHINE}.rootfs.manifest",
        "testdata": tmp / f"{image}-{MACHINE}.rootfs.testdata.json",
    }
    files["swu"].write_bytes(newc(members))
    files["manifest"].write_text("".join(f"{p} aarch64 1.0\n"
                                         for p in ("busybox", "swupdate", *manifest_extra)))
    files["testdata"].write_text(json.dumps(testdata if testdata is not None else {
        "TNSPEC_MACHINE": "jetson-orin-nano-devkit-super", "TEGRA_MINIMAL_BOOT": "0"}))
    keys = tmp / "sloth-authorized_keys"
    keys.write_bytes(KEY)
    pubkey = tmp / "sloth-swupdate.pub"
    pubkey.write_bytes(key_pair("ours")[1])
    exp = {"id": BUILD_ID, "kind": kind, "image": image, "machine": MACHINE,
           "keys_file": keys, "pubkey_file": pubkey, "prev": None}
    return files, exp
