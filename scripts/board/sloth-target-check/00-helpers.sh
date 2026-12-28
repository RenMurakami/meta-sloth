#!/bin/sh
# sloth-target-check: is a board with sloth-image or sloth-image-dev healthy?
#
# One file per section, all in this folder.  They run as ONE script, in the order of
# their numbers: this file first, 99-summary.sh last.  "sloth-pipeline gate2" does
# that.  By hand, from the workspace on the PC:
#   cat meta-sloth/scripts/board/sloth-target-check/*.sh | \
#       ssh root@<board-ip> 'cat > /tmp/sloth-target-check.sh'
#   ssh root@<board-ip> sh /tmp/sloth-target-check.sh | tee sloth-target-check.txt
# (Copy first, then run: with `sh -s`, a command that reads stdin would eat the
# rest of the script.  scp needs an sftp-server that sloth-image does not have.)
#
# Every check prints PASS, FAIL or INFO with what it saw, so the output can be
# pasted into a verification record as it is.  The exit status is the FAIL count.
# The shell is that of busybox: no bash-isms.
#
# To add a check: put it into the file of its section.  A new section is a new file;
# it begins with its "===", and its number is its place in the order:
#   1x to 6x  the board starts and keeps running, also after a fault
#   7x, 8x    the system: services, updates, log, network, SSH
#   9x        what the application needs, and the tools of the dev image

fails=0
pass() { echo "PASS  $*"; }
fail() { echo "FAIL  $*"; fails=$((fails + 1)); }
info() { echo "INFO  $*"; }
check() {   # check <description> <command...>
    desc="$1"; shift
    if out=$("$@" 2>&1); then pass "$desc${out:+: $(echo "$out" | head -n 1)}"
    else fail "$desc${out:+: $(echo "$out" | head -n 1)}"; fi
}

# The partition this system runs from.  Several files need it.
root=$(readlink -f "$(findmnt -n -o SOURCE /)")
