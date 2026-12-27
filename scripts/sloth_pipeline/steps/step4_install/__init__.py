"""Step 4: put a build on the board and start it.

There are two ways.  `deploy` does it at once, over SSH: find_swu, install_swu, and
reboot_into_build in tools/board.  `cd` does it like an update in the field:
wait_for_ci_build (find_build_to_deliver), deliver_with_hawkbit, then wait_for_start
and connect_to_started_build (both in delivery_start).
"""
