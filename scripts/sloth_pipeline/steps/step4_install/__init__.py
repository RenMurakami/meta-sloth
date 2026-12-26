"""Step 4: put a build on the board and start it.

There are two ways.  `deploy` does it at once, over SSH: find_swu,
check_board_is_ready, install_swu, reboot_into_new_build.  `cd` does it like an
update in the field: find_build_that_passed_ci, deliver_with_hawkbit,
wait_for_start, connect_to_started_build.
"""
