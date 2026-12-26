SUMMARY = "Repair tool of the Sloth rescue system"
DESCRIPTION = "Shows both rootfs slots, installs a .swu into the slot that is \
not current, and clears a slot's 'unbootable' mark.  Only for sloth-rescue-image."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = "file://sloth-repair.in"
S = "${UNPACKDIR}"
B = "${WORKDIR}/build"

COMPATIBLE_MACHINE = "(tegra)"
# TNSPEC_BOOTDEV comes from the machine configuration.
PACKAGE_ARCH = "${MACHINE_ARCH}"

# nvme0n1p1 -> nvme0n1, as in sloth-bootdisk
SLOTH_BOOTDISK = "${@d.getVar('TNSPEC_BOOTDEV').rsplit('p', 1)[0]}"

do_compile() {
    sed -e 's,@BOOTDISK@,${SLOTH_BOOTDISK},g' ${S}/sloth-repair.in > ${B}/sloth-repair
}

do_install() {
    install -D -m 0755 ${B}/sloth-repair ${D}${sbindir}/sloth-repair
}

# swupdate-machine-config: hwrevision and the public key.
# tegra-redundant-boot: nvbootctrl.  setup-nv-boot-control: uefi_common.func
# and oe4t-set-uefi-OSIndications, which the .swu's own script calls.
# libgcc: SWUpdate's threads end with pthread_exit, and glibc loads libgcc_s
# for that at run time.  Without it SWUpdate aborts after a good install.
RDEPENDS:${PN} = " \
    busybox \
    libgcc \
    setup-nv-boot-control \
    swupdate \
    swupdate-machine-config \
    tegra-redundant-boot \
"
