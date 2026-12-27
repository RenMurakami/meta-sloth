"""Is the .swu signed with our key?  The board installs no other."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check


@define_check("signature")
def check_swu_is_signed_by_us(image):
    package, name = image.package, image.expected.pubkey_file.name
    if package.signature is None:
        return FAIL, "not signed; the board would refuse it"
    if package.members[:2] != ["sw-description", "sw-description.sig"]:
        return FAIL, "sw-description.sig is not the second file"
    if image.our_pubkey is None:
        return FAIL, "no public key to check it with"
    if not image.signature_ok:
        return FAIL, f"does not match {name}"
    return PASS, f"RSA-PSS, matches {name}"
