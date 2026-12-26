# The repair tool installs .swu files, so it needs SWUpdate.
PACKAGE_INSTALL:append = " sloth-repair"

# sloth-bootdisk (from swupdate-machine-config) recommends udev for its links.
# The rescue system has no udev: sloth-repair makes the links.  udev would also
# bring in shadow, whose login replaces busybox's on the consoles.
BAD_RECOMMENDATIONS += "udev"
