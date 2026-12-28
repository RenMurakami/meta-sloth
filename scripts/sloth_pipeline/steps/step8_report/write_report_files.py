"""The files that are sent: the logs, and the page above them."""

from sloth_pipeline.steps.step8_report._format_summary import format_summary
from sloth_pipeline.steps.step8_report._make_log_public import make_log_public


def write_report_files(dest, report, values):
    """Write a report into dest, without private values (from find_private_values())."""
    parts = {part: (ok, make_log_public(log, values)) for part, (ok, log) in report.parts.items()}
    for part, (ok, log) in parts.items():
        (dest / f"{part}.txt").write_text(log)
        (dest / f"{part}.status").write_text(f"{0 if ok else 1}\n")
    (dest / "summary.md").write_text(format_summary(report.title, report.commit, parts))
    (dest / "commit").write_text(report.commit + "\n")
    (dest / "state").write_text(report.state + "\n")
    (dest / "title").write_text(report.title + "\n")
