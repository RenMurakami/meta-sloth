# swupdate-genconfig (run before swupdate.service starts) mounts the other
# rootfs slot to read its sw-versions, by /dev/disk/by-partlabel/APP{,_b}.
# On this board that name can resolve to the JetPack disk; use the boot-disk
# links from recipes-core/sloth-bootdisk instead.
do_compile:append() {
    sed -i -e 's,/dev/disk/by-partlabel/,/dev/disk/sloth-boot/,' ${B}/swupdate-genconfig.sh
    if grep -q 'by-partlabel' ${B}/swupdate-genconfig.sh; then
        bbfatal "swupdate-genconfig still refers to /dev/disk/by-partlabel"
    fi

    # Upstream runs the serial number file as a command instead of reading it,
    # so hawkBit gets an empty serial number.  Device tree strings end in NUL.
    sed -i -e "s,\$(proc/device-tree/serial-number),\$(tr -d '\\\\0' < /proc/device-tree/serial-number)," ${B}/swupdate-genconfig.sh
    grep -q "tr -d '.0' < /proc/device-tree/serial-number" ${B}/swupdate-genconfig.sh || \
        bbfatal "swupdate-genconfig: the serial number line changed upstream, check if this fix is still needed"

    if [ -n "${SLOTH_SWUPDATE_PUBKEY}" ]; then
        sed -i -e 's,^\(\s*\)loglevel = .*,&\n\1public-key-file = "${datadir}/swupdate/swupdate.pem";,' ${B}/swupdate.cfg.in
        grep -q 'public-key-file' ${B}/swupdate.cfg.in || \
            bbfatal "could not add public-key-file to swupdate.cfg.in"
    fi
}

# The public half of the key that signs the .swu files.  SWUpdate refuses to
# start without it when built with signed.cfg (swupdate_%.bbappend).
SLOTH_SWUPDATE_PUBKEY ?= ""
do_install:append() {
    if [ -n "${SLOTH_SWUPDATE_PUBKEY}" ]; then
        install -m 0644 ${SLOTH_SWUPDATE_PUBKEY} ${D}${datadir}/swupdate/swupdate.pem
    fi
}
do_install[file-checksums] += "${@'%s:True' % d.getVar('SLOTH_SWUPDATE_PUBKEY') if d.getVar('SLOTH_SWUPDATE_PUBKEY') else ''}"

RDEPENDS:${PN} += "sloth-bootdisk"
