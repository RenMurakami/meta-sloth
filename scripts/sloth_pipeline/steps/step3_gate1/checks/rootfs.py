"""What is in the rootfs."""

from sloth_pipeline.common.parse_buildinfo import parse_buildinfo
from sloth_pipeline.steps.step3_gate1._check_results import FAIL, INFO, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check

_BUILDINFO = "etc/buildinfo"
_UPDATE_KEY = "usr/share/swupdate/swupdate.pem"
_HWREVISION = "etc/hwrevision"
# usrmerge puts /lib under /usr/lib.
_WIFI_SETTING = ("usr/lib/firmware/rtl8822_setting.bin", "lib/firmware/rtl8822_setting.bin")
_BOOT_DISK_RULE = ("usr/lib/udev/rules.d/61-sloth-bootdisk.rules",
                   "lib/udev/rules.d/61-sloth-bootdisk.rules")
_BENCH_PACKAGES = ("gdb", "strace", "gst-perf", "gst-shark")


@define_check("rootfs archive")
def check_rootfs_archive(image):
    """Could it be read?  Says something only if not."""
    return (FAIL, image.package.rootfs_error) if image.package.rootfs_error else None


@define_check("build ID", reads=[_BUILDINFO])
def check_build_id(image):
    """Is this the image that was just built?"""
    data = image.content(_BUILDINFO)
    if not data:
        return FAIL, "/etc/buildinfo missing"
    info = parse_buildinfo(data)
    got = [info.get(k) for k in ("SLOTH_BUILD_ID", "IMAGE_BASENAME", "MACHINE")]
    want = [image.expected.id, image.expected.image, image.expected.machine]
    if got != want:
        return FAIL, (f"rootfs says {' / '.join(str(x) for x in got)}"
                      "; this is not the image just built")
    return PASS, " / ".join(want)


@define_check("L4T version", reads=[_BUILDINFO])
def show_l4t_version(image):
    """Which L4T is in the image?  Only tells, never fails."""
    data = image.content(_BUILDINFO)
    if not data:
        return None
    return INFO, parse_buildinfo(data).get("L4T_VERSION") or "? (not in /etc/buildinfo)"


@define_check("update public key", reads=[_UPDATE_KEY])
def check_update_key(image):
    """Will the board accept our next update?  It checks it with the key in this image."""
    key = image.content(_UPDATE_KEY)
    if key is None:
        return FAIL, "missing: SWUpdate would not start, or accept unsigned updates"
    if image.our_pubkey is None or key.strip() != image.our_pubkey.strip():
        return FAIL, "not our key; the next update would be refused"
    return PASS, f"{image.expected.pubkey_file.name} is in the image"


@define_check("Wi-Fi setting file (F5)", exists=_WIFI_SETTING)
def check_wifi_setting(image):
    """Is the Wi-Fi setting file there?  Without it there is no Wi-Fi (F5)."""
    if not image.has(*_WIFI_SETTING):
        return FAIL, "rtl8822_setting.bin missing: no Wi-Fi"
    return PASS, "rtl8822_setting.bin"


@define_check("boot-disk links (F4)", exists=_BOOT_DISK_RULE)
def check_boot_disk_rule(image):
    """Is the rule there that names the partitions of the boot disk (F4)?"""
    if not image.has(*_BOOT_DISK_RULE):
        return FAIL, "61-sloth-bootdisk.rules missing"
    return PASS, "61-sloth-bootdisk.rules"


@define_check("hwrevision", reads=[_HWREVISION])
def check_hwrevision(image):
    """Will the board accept the next .swu?  SWUpdate compares its machine with this file."""
    machine = image.expected.machine
    if (image.content(_HWREVISION) or b"").split()[:1] != [machine.encode()]:
        return FAIL, f"/etc/hwrevision does not name {machine}; later OTA updates would be refused"
    return PASS, f"{machine}: the next .swu will be accepted"


@define_check("no bench tools")
def check_bench_tools(image):
    """Is sloth-image free of the bench tools?  Only sloth-image-dev has them."""
    if image.expected.kind != "prod":
        return None
    if image.packages_error:
        return FAIL, f"manifest unreadable: {image.packages_error}"
    bench = sorted(image.packages.intersection(_BENCH_PACKAGES))
    if bench:
        return FAIL, "sloth-image ships " + ", ".join(bench)
    return PASS, ", ".join(_BENCH_PACKAGES) + " absent"
