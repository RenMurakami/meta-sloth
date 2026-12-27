"""sloth-pipeline deploy <ID>: install an archived build and run Gates 2 and 4 on it.

The .swu goes into the slot that is not running, so the build that runs now
stays on the board as the fallback.  If a gate fails, the board goes back to it.
"""

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.command_arguments import add_build_id_argument
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.image_names import IMAGES
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step4_install.find_swu import find_swu
from sloth_pipeline.steps.step4_install.install_swu import install_swu
from sloth_pipeline.steps.step7_rollback.run_gates_with_rollback import run_gates_with_rollback
from sloth_pipeline.tools.archive.save_gate_result import save_boot_problem
from sloth_pipeline.tools.board.board_state import has_passed_health_gate, read_board_state
from sloth_pipeline.tools.board.reboot_board import reboot_into_build


def _add_deploy_arguments(parser):
    add_build_id_argument(parser)
    parser.add_argument("--image", choices=("prod", "dev"), default="prod",
                        help="which image to install (default: prod)")


@define_command("deploy", "install an archived build on the board, then run Gates 2 and 4",
                arguments=_add_deploy_arguments)
def deploy_command(args):
    cfg = Settings()
    address = cfg.need_board()
    image = IMAGES[args.image]
    swu, machine = find_swu(cfg.archive, args.id, args.image)
    before = read_board_state(address)
    problem = _find_install_problem(before, args.id, image, machine)
    if problem:
        stop_with_error(problem)

    old = f"{before['SLOTH_BUILD_ID']} ({before['IMAGE_BASENAME']})"
    print(f"Deploy: {image} {args.id}\n"
          f"  slot {before['SLOT']} runs {old} and stays as the fallback")
    if not install_swu(address, swu):
        print(f"\nsloth-pipeline: {args.id}: NOT installed.  The board still runs {old}.\n"
              "  Why: ssh $SLOTH_BOARD journalctl -b -u swupdate -n 30")
        return 1

    print("  installed; rebooting")
    problem, after = reboot_into_build(address, args.id, image, before["BOOT_ID"])
    if problem:
        save_boot_problem(cfg.archive, args.id, image, problem, gate=2)
        print(f"\nsloth-pipeline: {args.id}: deploy FAIL: {problem}")
        return 1
    print(f"  slot {after['SLOT']} runs it and passed the health gate")
    parts = run_gates_with_rollback(address, cfg.archive, after)
    if all(passed for passed, _ in parts.values()):
        print(f"\nsloth-pipeline: {args.id}: deploy PASS")
        return 0
    return 1


def _find_install_problem(now, build_id, image, machine):
    """Why this build must not go onto the board now, or None if it can.

    now: from read_board_state().  The build that runs now stays as the fallback.
    """
    if now.get("MACHINE") != machine:
        return f"the board is a {now.get('MACHINE')}, the build is for {machine}"
    if now.get("SLOTH_BUILD_ID") == build_id and now.get("IMAGE_BASENAME") == image:
        return f"the board already runs {image} {build_id}; use gate2 to check it"
    if not has_passed_health_gate(now):
        return ("the running build has not passed its health gate, so it is no safe "
                "fallback.  Wait for the boot to finish, or repair the board first")
    return None
