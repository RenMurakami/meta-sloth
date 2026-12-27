"""Do the files match the checksums that SWUpdate verifies on the board?"""

import re

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check


@define_check("payload checksums")
def check_file_checksums(image):
    names = set(re.findall(r'filename\s*=\s*"([^"]+)"', image.description))
    sums = dict(re.findall(r'filename\s*=\s*"([^"]+)"\s*;[^{}]*?sha256\s*=\s*"([0-9a-fA-F]{64})"',
                           image.description, re.S))
    bad = []
    if "$swupdate_get_sha256" in image.description:
        bad.append("unexpanded $swupdate_get_sha256")
    # A board that checks signatures refuses a file without a sha256.
    bad += [f"no sha256 for {name}" for name in sorted(names - set(sums))]
    bad += [name for name, want in sums.items() if image.package.sha256.get(name) != want.lower()]
    if bad:
        return FAIL, "wrong: " + ", ".join(bad)
    if not sums:
        return FAIL, "no sha256 in sw-description"
    return PASS, f"{len(sums)} sha256 match sw-description"
