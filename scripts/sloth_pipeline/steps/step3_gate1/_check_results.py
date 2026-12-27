"""What a check can say."""

# Any FAIL fails the gate.  INFO only tells something.
PASS, WARN, FAIL, INFO = "PASS", "WARN", "FAIL", "INFO"


def make_result(name, outcome, detail):
    """One line of the report, as build.json keeps it."""
    return {"check": name, "result": outcome, "detail": detail}


def decide_verdict(results):
    return "fail" if any(r["result"] == FAIL for r in results) else "pass"
