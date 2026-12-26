"""The files that are sent: the logs, the page and the workflow that shows them."""

import shutil
from pathlib import Path

from sloth_pipeline.steps.step8_report.format_summary import format_summary
from sloth_pipeline.steps.step8_report.make_log_public import make_log_public

WORKFLOW = Path(__file__).parent / "ci-log"


def write_report_files(dest, name, commit, parts, values):
    """Write them into dest and return the title of the result.

    commit: of the workspace; parts: from collect_results(); values: from
    find_private_values().
    """
    passed = all(ok for ok, _ in parts.values())
    title = f"{name}: {'PASS' if passed else 'FAIL'}"
    parts = {part: (ok, make_log_public(log, values)) for part, (ok, log) in parts.items()}
    for part, (ok, log) in parts.items():
        (dest / f"{part}.txt").write_text(log)
        (dest / f"{part}.status").write_text(f"{0 if ok else 1}\n")
    (dest / "summary.md").write_text(format_summary(title, commit, parts))
    (dest / "commit").write_text(commit + "\n")
    (dest / "state").write_text("success\n" if passed else "failure\n")
    (dest / "title").write_text(title + "\n")
    shutil.copy(WORKFLOW / "show.sh", dest)
    workflows = dest / ".github" / "workflows"
    workflows.mkdir(parents=True)
    shutil.copy(WORKFLOW / "ci-log.yml", workflows)
    return title
