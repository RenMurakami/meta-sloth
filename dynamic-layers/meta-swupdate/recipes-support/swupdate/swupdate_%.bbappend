# Build SWUpdate with suricatta, so the board can poll a hawkBit server.
FILESEXTRAPATHS:prepend := "${THISDIR}/files:"
SRC_URI += "file://suricatta.cfg"