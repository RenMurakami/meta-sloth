"""Understanding what sloth-target-check prints: PASS, FAIL and INFO lines."""

SUMMARY = "=== summary:"


def find_failures(text):
    """The FAIL lines.  A script that did not reach its end is a failure too."""
    failed = [line[4:].strip() for line in text.splitlines() if line.startswith("FAIL")]
    if not any(line.startswith(SUMMARY) for line in text.splitlines()):
        failed.append("sloth-target-check.sh did not finish")
    return failed


def shorten_report(text):
    """The output without INFO lines, except those that explain a FAIL."""
    lines, after_fail = [], False
    for line in text.splitlines():
        if not line.startswith("INFO"):
            after_fail = line.startswith("FAIL")
        elif not after_fail:
            continue
        lines.append("  " + line)
    return "\n".join(lines) + "\n"
