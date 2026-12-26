"""The page that GitHub shows for a result."""

from sloth_pipeline.steps.step8_report.collect_results import TITLES


def format_summary(title, commit, parts):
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
