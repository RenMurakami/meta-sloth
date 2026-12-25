"""Gate 1: the board-free checks of one image's .swu.

Gate 1 reads the .swu itself, the same file the board will install, plus the
image's manifest and testdata.json from the build.  Each check gives PASS,
WARN, FAIL or INFO; any FAIL fails the gate.  The checks and what makes them
fail are listed in scripts/README.md.  F2 to F5 are failures found on the
board before (meta-sloth/README.md and the machine and distro configs say
why each one matters).
"""

import json
import re
import subprocess
import tarfile
import tempfile
from pathlib import Path

from .common import human
from .swu import MemberReader, cpio_members, member_sha256, read_member, scan_rootfs

# F2: with any other TNSPEC_MACHINE, UEFI rejects the bootloader capsule.
TNSPEC_MACHINE = "jetson-orin-nano-devkit-super"
# Bench tools that sloth-image must not ship (sloth-image-dev adds them).
BENCH_PACKAGES = ("gdb", "strace", "gst-perf", "gst-shark")
# Warn when a .swu grows or shrinks by more than this against the last build.
SIZE_WARN = 0.15

# Rootfs files Gate 1 reads (paths without the leading "./").
PUBKEY_ON_BOARD = "usr/share/swupdate/swupdate.pem"
READ_FILES = ("etc/buildinfo", "etc/shadow", "etc/hwrevision", "root/.ssh/authorized_keys",
              PUBKEY_ON_BOARD)
# Rootfs files Gate 1 only needs to exist.  usrmerge puts /lib under /usr/lib.
EXIST_FILES = {
    "wifi": ("usr/lib/firmware/rtl8822_setting.bin", "lib/firmware/rtl8822_setting.bin"),
    "bootdisk": ("usr/lib/udev/rules.d/61-sloth-bootdisk.rules",
                 "lib/udev/rules.d/61-sloth-bootdisk.rules"),
    "hardening": ("etc/ssh/sshd_config.d/10-sloth-hardening.conf",),
}


class Report:
    """The results of one image's Gate 1, in the order they were checked."""

    def __init__(self):
        self.results = []

    def add(self, check, result, detail=""):
        self.results.append({"check": check, "result": result, "detail": detail})


def root_password_state(shadow):
    """'set', 'locked', 'empty' or 'missing'.  Never returns the hash."""
    for line in shadow.decode(errors="replace").splitlines():
        fields = line.split(":")
        if fields[0] == "root" and len(fields) > 1:
            pw = fields[1]
            if pw == "":
                return "empty"
            if pw[0] in "!*":
                return "locked"
            return "set"
    return "missing"


def parse_buildinfo(data):
    """The "NAME = value" lines of /etc/buildinfo as a dict."""
    out = {}
    for line in data.decode(errors="replace").splitlines():
        k, sep, v = line.partition(" = ")
        if sep and re.fullmatch(r"[A-Z0-9_]+", k.strip()):
            out[k.strip()] = v.strip()
    return out


def signature_ok(pubkey, data, sig):
    """Check an RSA-PSS signature the way SWUpdate on the board does."""
    with tempfile.TemporaryDirectory() as tmp:
        d, s = Path(tmp) / "data", Path(tmp) / "sig"
        d.write_bytes(data)
        s.write_bytes(sig)
        return subprocess.run(
            ["openssl", "dgst", "-sha256", "-verify", str(pubkey),
             "-sigopt", "rsa_padding_mode:pss", "-sigopt", "rsa_pss_saltlen:-2",
             "-signature", str(s), str(d)],
            capture_output=True).returncode == 0


# ---------------------------------------------------------------------------
# The checks, in report order
# ---------------------------------------------------------------------------

def check(files, exp):
    """Check one image's .swu, manifest and testdata.json before any board.

    files: {"swu", "manifest", "testdata"} -> Path
    exp:   id, kind, image, machine, keys_file, prev (size, id) or None
    Returns a list of {"check", "result", "detail"}.
    """
    report = Report()
    found = _check_package(files["swu"], exp, report)
    if found is None:
        return report.results
    _check_rootfs(found, exp, report)
    _check_build_settings(files, exp, report)
    _check_size(files["swu"], exp, report)
    return report.results


def _check_package(swu, exp, report):
    """The .swu as SWUpdate sees it: contents, sw-description, checksums.

    Returns the rootfs files scan_rootfs() found, or None when the .swu
    cannot be read at all.
    """
    machine, image = exp["machine"], exp["image"]
    rootfs_name = f"{image}-{machine}.rootfs.tar.gz"
    esp_name = f"tegra-espimage-{machine}.tar.gz"

    with open(swu, "rb", buffering=1 << 20) as f:
        try:
            members = cpio_members(f)
        except ValueError as e:
            report.add(".swu archive", "FAIL", str(e))
            return None

        # Contents.  The ESP archive is only there with TEGRA_MINIMAL_BOOT = "0" (F3).
        required = ["sw-description", rootfs_name, "tegra-bl.cap",
                    "tegra-swupdate-script.lua", esp_name]
        missing = [n for n in required if n not in members]
        if missing:
            report.add(".swu contents", "FAIL", "missing: " + ", ".join(missing))
        else:
            report.add(".swu contents", "PASS", "rootfs, capsule, ESP (L4TLauncher), Lua script")

        swdesc = (read_member(f, members, "sw-description") or b"").decode(errors="replace")

        if re.search(rf"^\s*{re.escape(machine)}\s*=\s*\{{", swdesc, re.M):
            report.add("sw-description machine", "PASS", machine)
        else:
            report.add("sw-description machine", "FAIL",
                       f"not built for {machine}; SWUpdate on the board would refuse it")

        # F4: the slots must come from sloth-bootdisk's links, never by-partlabel.
        if "by-partlabel" in swdesc or "/dev/disk/sloth-boot/APP" not in swdesc:
            report.add("sw-description slots (F4)", "FAIL",
                       "slots not taken from /dev/disk/sloth-boot (ROOTFS_DEVICE_PATH)")
        else:
            report.add("sw-description slots (F4)", "PASS", "/dev/disk/sloth-boot/APP and APP_b")

        # The rootfs: read the files the later checks need, hashing it on the way.
        found = {}
        rootfs_sha = None
        if rootfs_name in members:
            print(f"  reading the {image} rootfs from the .swu "
                  f"({human(members[rootfs_name][1])}) ...", flush=True)
            reader = MemberReader(f, *members[rootfs_name])
            exist = {p for paths in EXIST_FILES.values() for p in paths}
            try:
                found = scan_rootfs(reader, READ_FILES, exist)
            except (tarfile.TarError, OSError, EOFError) as e:
                report.add("rootfs archive", "FAIL", f"cannot read {rootfs_name}: {e}")
            rootfs_sha = reader.finish()

        # Checksums that SWUpdate verifies on the board, checked here first.
        sums = dict(re.findall(
            r'filename\s*=\s*"([^"]+)"\s*;[^{}]*?sha256\s*=\s*"([0-9a-fA-F]{64})"',
            swdesc, re.S))
        bad = []
        if "$swupdate_get_sha256" in swdesc:
            bad.append("unexpanded $swupdate_get_sha256")
        # A board that checks signatures refuses a file without a sha256.
        for name in sorted(set(re.findall(r'filename\s*=\s*"([^"]+)"', swdesc)) - set(sums)):
            bad.append(f"no sha256 for {name}")
        for name, want in sums.items():
            if name == rootfs_name:
                got = rootfs_sha
            elif name in members:
                got = member_sha256(f, members, name)
            else:
                got = None
            if got != want.lower():
                bad.append(name)
        if bad or not sums:
            report.add("payload checksums", "FAIL",
                       ("wrong: " + ", ".join(bad)) if bad else "no sha256 in sw-description")
        else:
            report.add("payload checksums", "PASS", f"{len(sums)} sha256 match sw-description")

        _check_signature(f, members, exp, report)

    return found


def _check_signature(f, members, exp, report):
    """The board only installs a .swu signed with our key."""
    pubkey = exp.get("pubkey_file")
    if "sw-description.sig" not in members:
        report.add("signature", "FAIL", "not signed; the board would refuse it")
    elif list(members)[:2] != ["sw-description", "sw-description.sig"]:
        report.add("signature", "FAIL", "sw-description.sig is not the second file")
    elif not pubkey or not pubkey.is_file():
        report.add("signature", "FAIL", "no public key to check it with")
    elif not signature_ok(pubkey, read_member(f, members, "sw-description"),
                          read_member(f, members, "sw-description.sig")):
        report.add("signature", "FAIL", f"does not match {pubkey.name}")
    else:
        report.add("signature", "PASS", f"RSA-PSS, matches {pubkey.name}")


def _check_rootfs(found, exp, report):
    """Files inside the rootfs: build ID, logins, regressions F4/F5, hwrevision."""
    machine, image, kind = exp["machine"], exp["image"], exp["kind"]

    def data(name):
        return found.get(name, {}).get("data")

    def exists(key):
        return any(found.get(p, {}).get("isfile") for p in EXIST_FILES[key])

    # Build identity.
    bi = parse_buildinfo(data("etc/buildinfo")) if data("etc/buildinfo") else None
    if bi is None:
        report.add("build ID", "FAIL", "/etc/buildinfo missing")
    else:
        got = (bi.get("SLOTH_BUILD_ID"), bi.get("IMAGE_BASENAME"), bi.get("MACHINE"))
        want = (exp["id"], image, machine)
        if got == want:
            report.add("build ID", "PASS", " / ".join(want))
        else:
            report.add("build ID", "FAIL", "rootfs says " + " / ".join(str(x) for x in got)
                       + "; this is not the image just built")
        report.add("L4T version", "INFO", bi.get("L4T_VERSION") or "? (not in /etc/buildinfo)")

    # Root login.  With Tailscale the board is reachable from outside the LAN,
    # so an empty root password is never acceptable, not even on the dev image.
    shadow = data("etc/shadow")
    pw = root_password_state(shadow) if shadow else "missing"
    if pw == "set":
        report.add("root password", "PASS", "set (hash not shown)")
    elif pw == "locked":
        report.add("root password", "WARN", "locked: key login only")
    elif pw == "empty":
        report.add("root password", "FAIL", "EMPTY: anyone who reaches the board logs in as root")
    else:
        report.add("root password", "FAIL", "no root entry in /etc/shadow")

    ak = found.get("root/.ssh/authorized_keys")
    if not ak or not ak.get("isfile"):
        report.add("root authorized_keys", "FAIL" if kind == "prod" else "WARN",
                   "missing" + (": the board would be unreachable" if kind == "prod" else ""))
    elif ak["mode"] & 0o777 != 0o600:
        report.add("root authorized_keys", "FAIL", f"mode {ak['mode'] & 0o777:o}; sshd wants 600")
    elif exp.get("keys_file") and exp["keys_file"].is_file() \
            and ak["data"].strip() != exp["keys_file"].read_bytes().strip():
        report.add("root authorized_keys", "FAIL", f"differs from {exp['keys_file'].name}")
    else:
        n = len([line for line in ak["data"].splitlines() if line.strip()])
        report.add("root authorized_keys", "PASS", f"{n} key(s), mode 600")

    # The key this image will check the next update with.
    pem, pubkey = data(PUBKEY_ON_BOARD), exp.get("pubkey_file")
    if pem is None:
        report.add("update public key", "FAIL",
                   "missing: SWUpdate would not start, or accept unsigned updates")
    elif not pubkey or not pubkey.is_file() or pem.strip() != pubkey.read_bytes().strip():
        report.add("update public key", "FAIL",
                   "not our key; the next update would be refused")
    else:
        report.add("update public key", "PASS", f"{pubkey.name} is in the image")

    if kind == "prod":
        if exists("hardening"):
            report.add("sshd policy", "PASS", "keys only, password from LAN/tailnet (W3)")
        else:
            report.add("sshd policy", "FAIL", "10-sloth-hardening.conf missing")
    else:
        report.add("sshd policy", "INFO", "open login (bench image, by design)")

    # Regressions of earlier failures.
    if exists("wifi"):
        report.add("Wi-Fi setting file (F5)", "PASS", "rtl8822_setting.bin")
    else:
        report.add("Wi-Fi setting file (F5)", "FAIL", "rtl8822_setting.bin missing: no Wi-Fi")
    if exists("bootdisk"):
        report.add("boot-disk links (F4)", "PASS", "61-sloth-bootdisk.rules")
    else:
        report.add("boot-disk links (F4)", "FAIL", "61-sloth-bootdisk.rules missing")

    hw = (data("etc/hwrevision") or b"").split()
    if hw[:1] == [machine.encode()]:
        report.add("hwrevision", "PASS", f"{machine}: the next .swu will be accepted")
    else:
        report.add("hwrevision", "FAIL",
                   f"/etc/hwrevision does not name {machine}; later OTA updates would be refused")


def _check_build_settings(files, exp, report):
    """Settings recorded with the image (testdata.json) and its package list."""
    try:
        td = json.loads(Path(files["testdata"]).read_text())
    except (OSError, ValueError) as e:
        report.add("build settings", "FAIL", f"testdata.json unreadable: {e}")
    else:
        if td.get("TNSPEC_MACHINE") == TNSPEC_MACHINE:
            report.add("TNSPEC_MACHINE (F2)", "PASS", TNSPEC_MACHINE)
        else:
            report.add("TNSPEC_MACHINE (F2)", "FAIL",
                       f"{td.get('TNSPEC_MACHINE')}; UEFI would reject the capsule")
        if td.get("TEGRA_MINIMAL_BOOT") == "0":
            report.add("TEGRA_MINIMAL_BOOT (F3)", "PASS", "0")
        else:
            report.add("TEGRA_MINIMAL_BOOT (F3)", "FAIL",
                       f"{td.get('TEGRA_MINIMAL_BOOT')}; must be 0")

    if exp["kind"] == "prod":
        try:
            pkgs = {line.split()[0] for line in Path(files["manifest"]).read_text().splitlines()
                    if line.strip()}
        except OSError as e:
            report.add("no bench tools", "FAIL", f"manifest unreadable: {e}")
        else:
            bench = sorted(p for p in BENCH_PACKAGES if p in pkgs)
            if bench:
                report.add("no bench tools", "FAIL", "sloth-image ships " + ", ".join(bench))
            else:
                report.add("no bench tools", "PASS", ", ".join(BENCH_PACKAGES) + " absent")


def _check_size(swu, exp, report):
    """Only a warning: a big jump in .swu size usually means a packaging mistake."""
    size = Path(swu).stat().st_size
    prev = exp.get("prev")
    if not prev:
        report.add(".swu size", "INFO", f"{human(size)} (no earlier build to compare)")
    else:
        change = size / prev[0] - 1
        detail = f"{human(prev[0])} -> {human(size)} ({change:+.0%}) since {prev[1]}"
        report.add(".swu size", "WARN" if abs(change) > SIZE_WARN else "PASS", detail)


# ---------------------------------------------------------------------------
# Verdict and report
# ---------------------------------------------------------------------------

def failed_result(check_name, detail):
    """A one-line Gate 1 result for files that are not there to be checked."""
    return [{"check": check_name, "result": "FAIL", "detail": detail}]


def verdict(results):
    return "fail" if any(r["result"] == "FAIL" for r in results) else "pass"


def format_report(kind, image, results):
    fails = sum(r["result"] == "FAIL" for r in results)
    warns = sum(r["result"] == "WARN" for r in results)
    lines = [f"Gate 1  {image} ({kind})"]
    for r in results:
        lines.append(f"  {r['result']:<5} {r['check']:<26} {r['detail']}")
    lines.append(f"  => {'FAIL' if fails else 'PASS'} ({fails} FAIL, {warns} WARN)")
    return "\n".join(lines) + "\n"


def record(kind, image, results, out_dir):
    """Print the report, write out_dir/gate1-<kind>.txt, return build.json's "gate1"."""
    text = format_report(kind, image, results)
    print(text, end="")
    (out_dir / f"gate1-{kind}.txt").write_text(text)
    return {"verdict": verdict(results), "results": results}
