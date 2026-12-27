"""The report of Gate 1 as text."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, WARN


def format_report(kind, image, results):
    fails = sum(r["result"] == FAIL for r in results)
    warns = sum(r["result"] == WARN for r in results)
    lines = [f"Gate 1  {image} ({kind})"]
    for r in results:
        lines.append(f"  {r['result']:<5} {r['check']:<26} {r['detail']}")
    lines.append(f"  => {'FAIL' if fails else 'PASS'} ({fails} FAIL, {warns} WARN)")
    return "\n".join(lines) + "\n"
