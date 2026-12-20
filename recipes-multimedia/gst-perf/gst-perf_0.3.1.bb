SUMMARY = "gst-perf - GStreamer element that prints frame rate, bitrate and CPU load (RidgeRun)"
DESCRIPTION = "A pass-through element (\"perf\") to put anywhere in a pipeline. \
Every second it prints the frame rate and bitrate of the buffers going \
through it, and with print-cpu-load=true the CPU load of the board."
HOMEPAGE = "https://github.com/RidgeRun/gst-perf"
SECTION = "multimedia"

LICENSE = "LGPL-2.0-or-later"
LIC_FILES_CHKSUM = "file://LICENSE;md5=5f30f0716dfdd0d91eb439ebec522ec2"

# v0.3.1 (2022-01-05), still the latest release.
SRC_URI = "git://github.com/RidgeRun/gst-perf.git;protocol=https;branch=master;tag=v${PV}"
SRCREV = "d50ddc4a8c0dedd4f2de77d7f3f570548a1a0d76"

DEPENDS = "gstreamer1.0"

inherit autotools pkgconfig

FILES:${PN} += "${libdir}/gstreamer-1.0/libgstperf.so"
FILES:${PN}-dev += "${libdir}/gstreamer-1.0/libgstperf.la"
FILES:${PN}-staticdev += "${libdir}/gstreamer-1.0/libgstperf.a"

RDEPENDS:${PN} = "gstreamer1.0"
