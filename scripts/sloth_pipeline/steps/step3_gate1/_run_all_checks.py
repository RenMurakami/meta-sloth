"""Running the checks of Gate 1 on one image."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, make_result
from sloth_pipeline.steps.step3_gate1._load_image_data import load_image_data
from sloth_pipeline.steps.step3_gate1.checks import CHECKS


def run_all_checks(files, expected):
    """Read the image and run all CHECKS on it.  Returns a list of make_result()."""
    reads = {name for check in CHECKS for name in check.reads}
    exists = {name for check in CHECKS for name in check.exists}
    try:
        image = load_image_data(files, expected, reads, exists)
    except ValueError as e:
        return [make_result(".swu archive", FAIL, str(e))]
    outcomes = [(check.title, check(image)) for check in CHECKS]
    return [make_result(title, *outcome) for title, outcome in outcomes if outcome]
