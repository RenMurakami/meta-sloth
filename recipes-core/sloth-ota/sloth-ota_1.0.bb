SUMMARY = "Sloth OTA: boot health check, hawkBit polling and update reports"
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = " \
    file://sloth-ota-installed \
    file://sloth-ota-report \
    file://sloth-ota-report.service \
    file://sloth-hawkbit \
    file://sloth-health \
    file://sloth-boot-ok \
    file://50-sloth-hawkbit \
    file://10-sloth-health.conf \
    file://10-sloth-restart.conf \
"
S = "${UNPACKDIR}"

inherit allarch

do_install() {
    install -d ${D}${sbindir}
    install -m 0755 ${S}/sloth-ota-installed ${S}/sloth-ota-report \
        ${S}/sloth-hawkbit ${S}/sloth-health ${S}/sloth-boot-ok ${D}${sbindir}/
    install -D -m 0644 ${S}/sloth-ota-report.service \
        ${D}${systemd_system_unitdir}/sloth-ota-report.service
    install -D -m 0644 ${S}/50-sloth-hawkbit \
        ${D}${nonarch_libdir}/swupdate/conf.d/50-sloth-hawkbit
    install -D -m 0644 ${S}/10-sloth-health.conf \
        ${D}${systemd_system_unitdir}/nv_update_verifier.service.d/10-sloth-health.conf
    install -D -m 0644 ${S}/10-sloth-restart.conf \
        ${D}${systemd_system_unitdir}/swupdate.service.d/10-sloth-restart.conf
}

FILES:${PN} += " \
    ${nonarch_libdir}/swupdate/conf.d \
    ${systemd_system_unitdir}/sloth-ota-report.service \
    ${systemd_system_unitdir}/nv_update_verifier.service.d \
    ${systemd_system_unitdir}/swupdate.service.d \
"

# nvbootctrl, /data/ota for the memo, and curl for sloth-hawkbit.
RDEPENDS:${PN} = "curl tegra-redundant-boot-base sloth-data"
