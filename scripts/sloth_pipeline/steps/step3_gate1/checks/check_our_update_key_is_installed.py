"""Will the board accept our next update?  It checks it with the key in this image."""

from sloth_pipeline.steps.step3_gate1.check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1.define_check import define_check

UPDATE_KEY = "usr/share/swupdate/swupdate.pem"


@define_check("update public key", reads=[UPDATE_KEY])
def check_our_update_key_is_installed(image):
    key = image.content(UPDATE_KEY)
    if key is None:
        return FAIL, "missing: SWUpdate would not start, or accept unsigned updates"
    if image.our_pubkey is None or key.strip() != image.our_pubkey.strip():
        return FAIL, "not our key; the next update would be refused"
    return PASS, f"{image.expected.pubkey_file.name} is in the image"
