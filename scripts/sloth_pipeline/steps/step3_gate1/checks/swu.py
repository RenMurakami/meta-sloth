"""The .swu as SWUpdate on the board sees it."""

import re

from sloth_pipeline.common.bytes_to_readable import bytes_to_readable
from sloth_pipeline.steps.step3_gate1._check_results import FAIL, INFO, PASS, WARN
from sloth_pipeline.steps.step3_gate1._define_check import define_check

# Warn when the .swu grows or shrinks by more than this against the last build.
_SIZE_WARN = 0.15


@define_check(".swu contents")
def check_swu_files(image):
    """Is every file there that SWUpdate installs?"""
    # The ESP archive is only there with TEGRA_MINIMAL_BOOT = "0" (F3).
    required = ("sw-description", image.expected.rootfs_name, "tegra-bl.cap",
                "tegra-swupdate-script.lua", f"tegra-espimage-{image.expected.machine}.tar.gz")
    missing = [name for name in required if name not in image.package.members]
    if missing:
        return FAIL, "missing: " + ", ".join(missing)
    return PASS, "rootfs, capsule, ESP (L4TLauncher), Lua script"


@define_check("sw-description machine")
def check_machine(image):
    """Is it made for our machine?"""
    machine = image.expected.machine
    if re.search(rf"^\s*{re.escape(machine)}\s*=\s*\{{", image.description, re.M):
        return PASS, machine
    return FAIL, f"not built for {machine}; SWUpdate on the board would refuse it"


@define_check("sw-description slots (F4)")
def check_slots(image):
    """Does it find the two slots by the links of sloth-bootdisk?

    By partition label it could write to another disk (F4).
    """
    if "by-partlabel" in image.description or "/dev/disk/sloth-boot/APP" not in image.description:
        return FAIL, "slots not taken from /dev/disk/sloth-boot (ROOTFS_DEVICE_PATH)"
    return PASS, "/dev/disk/sloth-boot/APP and APP_b"


@define_check("payload checksums")
def check_checksums(image):
    """Do the files match the checksums that SWUpdate verifies on the board?"""
    names = set(re.findall(r'filename\s*=\s*"([^"]+)"', image.description))
    sums = dict(re.findall(r'filename\s*=\s*"([^"]+)"\s*;[^{}]*?sha256\s*=\s*"([0-9a-fA-F]{64})"',
                           image.description, re.S))
    bad = []
    if "$swupdate_get_sha256" in image.description:
        bad.append("unexpanded $swupdate_get_sha256")
    # A board that checks signatures refuses a file without a sha256.
    bad += [f"no sha256 for {name}" for name in sorted(names - set(sums))]
    bad += [name for name, want in sums.items() if image.package.sha256.get(name) != want.lower()]
    if bad:
        return FAIL, "wrong: " + ", ".join(bad)
    if not sums:
        return FAIL, "no sha256 in sw-description"
    return PASS, f"{len(sums)} sha256 match sw-description"


@define_check("signature")
def check_signature(image):
    """Is it signed with our key?  The board installs no other."""
    package, name = image.package, image.expected.pubkey_file.name
    if package.signature is None:
        return FAIL, "not signed; the board would refuse it"
    if package.members[:2] != ["sw-description", "sw-description.sig"]:
        return FAIL, "sw-description.sig is not the second file"
    if image.our_pubkey is None:
        return FAIL, "no public key to check it with"
    if not image.is_signature_valid:
        return FAIL, f"does not match {name}"
    return PASS, f"RSA-PSS, matches {name}"


@define_check(".swu size")
def check_swu_size(image):
    """Did the size jump?  Only a warning: that usually means a packaging mistake."""
    if not image.expected.prev:
        return INFO, f"{bytes_to_readable(image.size)} (no earlier build to compare)"
    before, before_id = image.expected.prev
    change = image.size / before - 1
    sizes = f"{bytes_to_readable(before)} -> {bytes_to_readable(image.size)}"
    return (WARN if abs(change) > _SIZE_WARN else PASS,
            f"{sizes} ({change:+.0%}) since {before_id}")
