SUMMARY = "GstShark - GStreamer pipeline profiling tracers (RidgeRun)"
DESCRIPTION = "Tracers that measure a running GStreamer pipeline: processing \
time per element (proctime), latency between elements (interlatency), CPU \
usage per core (cpuusage), frame rate, bitrate, queue levels and buffer \
scheduling.  They stay idle until GST_TRACERS names them, so installing \
them changes nothing for a pipeline that does not ask for a measurement."
HOMEPAGE = "https://developer.ridgerun.com/wiki/index.php/GstShark"
SECTION = "multimedia"

# The library and tracer sources say LGPL-2.1-or-later in every file header.
# COPYING (GPL-2.0) belongs to the Octave plotting scripts in scripts/,
# which this recipe does not install (they run on a PC, not on the board).
LICENSE = "LGPL-2.1-or-later"
LIC_FILES_CHKSUM = " \
    file://COPYING.LESSER;md5=66c40c88533cd228b5b85936709801c8 \
    file://plugins/tracers/gstplugin.c;beginline=1;endline=19;md5=71564960be94a49541de3a7228211657 \
"

# v0.9.1 (2025-10-21).  tag= makes the fetch fail if the tag ever moves.
SRC_URI = "git://github.com/RidgeRun/gst-shark.git;protocol=https;branch=master;tag=v${PV}"
SRCREV = "3e3370e3cc66912f88235c43a3b926ea8fc35313"

DEPENDS = "glib-2.0 gstreamer1.0 libxml2"

inherit meson pkgconfig

# Tests and docs: not needed on the target.  Plotting: the "graphic" tracer
# draws the pipeline with graphviz, which a headless board cannot show (core
# GStreamer's GST_DEBUG_DUMP_DOT_DIR gives the same graph as a file).
EXTRA_OEMESON = " \
    -Denable-tests=false \
    -Denable-check=false \
    -Denable-docs=false \
    -Denable-plotting=disabled \
"

# The tracer plugin is built as a versioned library.  GStreamer only loads
# names ending in ".so", so the unversioned link has to ship with the
# runtime package (hence dev-so), next to the file it points to.
FILES:${PN} += "${libdir}/gstreamer-1.0/libgstsharktracers.so*"
FILES:${PN}-staticdev += "${libdir}/gstreamer-1.0/libgstsharktracers.a"
INSANE_SKIP:${PN} += "dev-so"
# Keep the package name "gst-shark".  The package holds one shared library
# (libgstshark.so.0), so debian.bbclass would rename it to libgstshark0, and
# Gate 1's "no bench tools" check looks for "gst-shark" (BENCH_PACKAGES in
# scripts/sloth_pipeline/steps/step3_gate1/checks/check_no_bench_tools.py).
DEBIAN_NOAUTONAME:${PN} = "1"

# The tracers hook into GStreamer core, which oe-core builds without tracer
# hooks; recipes-multimedia/gstreamer/gstreamer1.0_%.bbappend turns them on.
RDEPENDS:${PN} = "gstreamer1.0"
