# SWUpdate package (.swu) for a Sloth image.
#
# OE4T's swupdate-image-tegra-common.inc does the work: it packs the image's
# rootfs tarball, the bootloader capsule (tegra-bl.cap), the ESP archive
# (L4TLauncher, because TEGRA_MINIMAL_BOOT = "0") and the Lua postinst that
# arms the capsule.  The rootfs image is taken from the recipe name:
# sloth-image-swupdate -> sloth-image, sloth-image-dev-swupdate -> sloth-image-dev.
#
# files/sw-description is OE4T's: slot_a (running on APP) writes APP_b, slot_b
# writes APP.  swupdate-genconfig picks the slot at boot.  Two changes for
# signing: the capsule and the ESP archive have a sha256 too (a board that
# checks signatures refuses a file without one), and the ESP entry is written
# out, because $swupdate_get_sha256 is not expanded inside OE4T's
# OPTIONAL_ESP_UPDATE.  One change for power cuts: the ESP archive goes to
# /run, and sloth-esp-install.sh touches the ESP only if L4TLauncher changed.
require dynamic-layers/meta-swupdate/recipes-demo/images/swupdate-image-tegra-common.inc

SRC_URI += "file://sloth-esp-install.sh"

# Where sw-description finds APP and APP_b.  The default, by-partlabel, can
# resolve to the APP partition of the JetPack disk - an update from slot B
# would then overwrite JetPack.  See recipes-core/sloth-bootdisk.
ROOTFS_DEVICE_PATH = "/dev/disk/sloth-boot"

# Sign sw-description.  It holds the sha256 of every file in the .swu, so one
# signature covers the whole update.  The key stays outside this layer; kas
# passes its path through from the environment (kas/include/sloth-common.yml).
SLOTH_SWUPDATE_KEY ?= ""
SWUPDATE_SIGNING = "${@'RSA-PSS' if d.getVar('SLOTH_SWUPDATE_KEY') else ''}"
SWUPDATE_PRIVATE_KEY = "${SLOTH_SWUPDATE_KEY}"
do_swuimage[file-checksums] += "${@'%s:True' % d.getVar('SLOTH_SWUPDATE_KEY') if d.getVar('SLOTH_SWUPDATE_KEY') else ''}"
