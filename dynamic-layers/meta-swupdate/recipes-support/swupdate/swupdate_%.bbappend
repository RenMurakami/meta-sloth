# Build SWUpdate with suricatta, so the board can poll a hawkBit server.
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "file://suricatta.cfg"

# With a public key, accept only signed updates (swupdate-machine-config
# installs the key).
SLOTH_SWUPDATE_PUBKEY ?= ""
SRC_URI += "${@'file://signed.cfg' if d.getVar('SLOTH_SWUPDATE_PUBKEY') else ''}"
