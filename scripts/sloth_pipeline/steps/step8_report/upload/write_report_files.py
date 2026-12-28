"""The files that are sent: the logs, and the page above them."""

from sloth_pipeline.steps.step8_report.content.make_report import TITLES
from sloth_pipeline.steps.step8_report.privacy.make_log_public import make_log_public


def write_report_files(dest, report, values):
    """Write a report into dest, without private values (from find_private_values())."""
    parts = {part: (ok, make_log_public(log, values)) for part, (ok, log) in report.parts.items()}
    for part, (ok, log) in parts.items():
        (dest / f"{part}.txt").write_text(log)
        (dest / f"{part}.status").write_text(f"{0 if ok else 1}\n")
    (dest / "summary.md").write_text(_format_summary(report.title, report.commit, parts))
    (dest / "commit").write_text(report.commit + "\n")
    (dest / "state").write_text(report.state + "\n")
    (dest / "title").write_text(report.title + "\n")


def _format_summary(title, commit, parts):
    """The page as Markdown.  parts: {part: (passed, masked log)}"""
    lines = [f"## {title}", "", f"Workspace commit {commit}", "", "| Part | Result |", "|---|---|"]
    lines += [f"| {TITLES[part]} | {'✅' if ok else '❌'} |" for part, (ok, _) in parts.items()]
    for part, (ok, log) in parts.items():
        if part != "build":
            lines += ["", "```", log.rstrip(), "```"]
        elif not ok:
            errors = [line for line in log.splitlines() if "ERROR" in line] or log.splitlines()
            lines += ["", "```", *errors[-30:], "```"]
    return "\n".join(lines) + "\n"
