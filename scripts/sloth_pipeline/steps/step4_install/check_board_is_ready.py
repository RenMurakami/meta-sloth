"""Is it safe to install on this board now?"""

from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.tools.board.board_state import has_passed_health_gate


def check_board_is_ready(now, build_id, image, machine):
    """Stop unless the board can take this build and keep a good fallback."""
    if now.get("MACHINE") != machine:
        stop_with_error(f"the board is a {now.get('MACHINE')}, the build is for {machine}")
    if now.get("SLOTH_BUILD_ID") == build_id and now.get("IMAGE_BASENAME") == image:
        stop_with_error(f"the board already runs {image} {build_id}; use gate2 to check it")
    if not has_passed_health_gate(now):
        stop_with_error("the running build has not passed its health gate, so it is no safe "
                        "fallback.  Wait for the boot to finish, or repair the board first")
