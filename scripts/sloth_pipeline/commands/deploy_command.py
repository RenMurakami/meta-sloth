"""sloth-pipeline deploy <ID>: install an archived build and run Gates 2 and 4 on it.

The .swu goes into the slot that is not running, so the build that runs now
stays on the board as the fallback.  If a gate fails, the board goes back to it.
"""

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.add_build_id_argument import add_build_id_argument
from sloth_pipeline.config.image_names import IMAGES
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step4_install.check_board_is_ready import check_board_is_ready
from sloth_pipeline.steps.step4_install.find_swu import find_swu
from sloth_pipeline.steps.step4_install.install_swu import install_swu
from sloth_pipeline.steps.step4_install.reboot_into_new_build import reboot_into_new_build
from sloth_pipeline.steps.step5_gate2.run_gate2 import run_gate2
from sloth_pipeline.steps.step5_gate2.save_gate_result import save_gate_result
from sloth_pipeline.steps.step6_gate4.run_gate4 import run_gate4
from sloth_pipeline.steps.step7_rollback.go_back_to_other_slot import go_back_to_other_slot
from sloth_pipeline.tools.board.read_board_state import read_board_state


def add_deploy_arguments(parser):
    add_build_id_argument(parser)
    parser.add_argument("--image", choices=("prod", "dev"), default="prod",
                        help="which image to install (default: prod)")


@define_command("deploy", "install an archived build on the board, then run Gates 2 and 4",
                arguments=add_deploy_arguments)
def deploy_command(args):
    cfg = Settings()
    address = cfg.need_board()
    image = IMAGES[args.image]
    swu, machine = find_swu(cfg.archive, args.id, args.image)
    before = read_board_state(address)
    check_board_is_ready(before, args.id, image, machine)

    old = f"{before['SLOTH_BUILD_ID']} ({before['IMAGE_BASENAME']})"
    print(f"Deploy: {image} {args.id}\n"
          f"  slot {before['SLOT']} runs {old} and stays as the fallback")
    if not install_swu(address, swu):
        print(f"\nsloth-pipeline: {args.id}: NOT installed.  The board still runs {old}.\n"
              "  Why: ssh $SLOTH_BOARD journalctl -b -u swupdate -n 30")
        return 1

    print("  installed; rebooting")
    problem, after = reboot_into_new_build(address, args.id, image, before)
    if problem:
        save_gate_result(cfg.archive, args.id, image, problem + "\n", [problem], gate=2)
        print(f"\nsloth-pipeline: {args.id}: deploy FAIL: {problem}")
        return 1
    print(f"  slot {after['SLOT']} runs it and passed the health gate\n")
    new_slot = after["SLOT"]
    passed = run_gate2(address, cfg.archive, after)
    print()
    if passed:
        passed, after = run_gate4(address, cfg.archive, after)
    if passed:
        print(f"\nsloth-pipeline: {args.id}: deploy PASS")
        return 0
    if after and after.get("SLOT") == new_slot:
        print()
        go_back_to_other_slot(address, cfg.archive, after)
    return 1
