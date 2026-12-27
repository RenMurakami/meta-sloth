"""Gate 1: is the .swu good enough for a board?

It reads the .swu itself, the same file the board will install, plus the
image's manifest and testdata.json from the build.
"""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, decide_verdict, make_result
from sloth_pipeline.steps.step3_gate1._format_report import format_report
from sloth_pipeline.steps.step3_gate1._image_data import Expected
from sloth_pipeline.steps.step3_gate1._run_all_checks import run_all_checks
from sloth_pipeline.tools.archive.find_previous_swu_size import find_previous_swu_size

# The build outputs Gate 1 reads; without them an image cannot be checked.
_REQUIRED = ("swu", "manifest", "testdata")


def run_gate1(cfg, build, kind, image, files, where, out_dir):
    """Check one image, print the report and save it in out_dir.

    build: build.json; files: {"swu", "manifest", "testdata"} -> Path; where:
    the place they should be in.  Returns the "gate1" part of build.json.
    """
    missing = [k for k in _REQUIRED if k not in files or not files[k].exists()]
    if missing:
        results = [make_result("build outputs", FAIL, f"missing in {where}: " + ", ".join(missing))]
    else:
        print(f"Gate 1: {image}")
        results = run_all_checks(files, Expected(
            build["id"], kind, image, build["machine"], cfg.keys, cfg.sign_pubkey,
            find_previous_swu_size(cfg.archive, kind, build["id"])))
    text = format_report(kind, image, results)
    print(text, end="")
    (out_dir / f"gate1-{kind}.txt").write_text(text)
    return {"verdict": decide_verdict(results), "results": results}
