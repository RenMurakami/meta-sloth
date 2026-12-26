"""sloth-pipeline report <ID>: show the result of an archived build on GitHub Actions.

`ci` does this by itself.  This command sends a result again, for example after
the Internet was away, or shows with --preview what would be sent.
"""

from pathlib import Path

from sloth_pipeline.commands.define_command import define_command
from sloth_pipeline.common.add_build_id_argument import add_build_id_argument
from sloth_pipeline.common.stop_with_error import stop_with_error
from sloth_pipeline.config.settings import Settings
from sloth_pipeline.steps.step8_report.collect_results import collect_results
from sloth_pipeline.steps.step8_report.find_private_values import find_private_values
from sloth_pipeline.steps.step8_report.send_result_to_github import (
    result_page_url, send_result_to_github)
from sloth_pipeline.steps.step8_report.write_report_files import write_report_files
from sloth_pipeline.tools.archive.build_json import load_build_json
from sloth_pipeline.tools.git.run_git import git


def add_report_arguments(parser):
    add_build_id_argument(parser)
    parser.add_argument("--preview", metavar="DIR",
                        help="send nothing; write what would be sent into the new directory DIR")


@define_command("report", "show the result of an archived build on GitHub Actions",
                arguments=add_report_arguments)
def report_command(args):
    cfg = Settings()
    build = load_build_json(cfg.archive, args.id)
    changed = [name for name, state in build["repos"].items() if state["dirty"]]
    if changed:
        stop_with_error(f"{args.id} was built with uncommitted changes in {', '.join(changed)}; "
                        f"no commit on GitHub stands for it")
    commit = build["repos"]["workspace"]["commit"]
    parts = collect_results(build, cfg.archive / args.id)

    if args.preview:
        dest = Path(args.preview)
        if dest.exists():
            stop_with_error(f"{dest} exists already; name a new directory")
        dest.mkdir(parents=True)
        write_report_files(dest, args.id, commit, parts, find_private_values(cfg))
        print(f"sloth-pipeline: nothing sent; it would send the files in {dest}")
        return 0

    if not git(cfg.ws, "branch", "--remotes", "--contains", commit):
        stop_with_error(f"workspace commit {commit[:7]} is not on GitHub.  "
                        "Push the workspace first")
    if not send_result_to_github(cfg, args.id, commit, parts):
        print("sloth-pipeline: the result was not sent (see the message of git above)")
        return 1
    print(f"sloth-pipeline: result on GitHub: {result_page_url(cfg)}")
    return 0
