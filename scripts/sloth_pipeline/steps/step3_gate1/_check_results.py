"""What the checks have found: one result, the verdict of all, the report as text."""

# Any FAIL fails the gate.  INFO only tells something.
PASS, WARN, FAIL, INFO = "PASS", "WARN", "FAIL", "INFO"


def make_result(name, outcome, detail):
    """One line of the report, as build.json keeps it."""
    return {"check": name, "result": outcome, "detail": detail}


def decide_verdict(results):
    return "fail" if any(r["result"] == FAIL for r in results) else "pass"


def format_report(kind, image, results):
    """The report of one image as text."""
    fails = sum(r["result"] == FAIL for r in results)
    warns = sum(r["result"] == WARN for r in results)
    lines = [f"Gate 1  {image} ({kind})"]
    for r in results:
        lines.append(f"  {r['result']:<5} {r['check']:<26} {r['detail']}")
    lines.append(f"  => {'FAIL' if fails else 'PASS'} ({fails} FAIL, {warns} WARN)")
    return "\n".join(lines) + "\n"
