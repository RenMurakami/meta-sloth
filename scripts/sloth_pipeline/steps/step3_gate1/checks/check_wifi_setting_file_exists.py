"""Is the Wi-Fi setting file there?  Without it there is no Wi-Fi (F5)."""

from sloth_pipeline.steps.step3_gate1._check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1._define_check import define_check

# usrmerge puts /lib under /usr/lib.
_WIFI_SETTING = ("usr/lib/firmware/rtl8822_setting.bin", "lib/firmware/rtl8822_setting.bin")


@define_check("Wi-Fi setting file (F5)", exists=_WIFI_SETTING)
def check_wifi_setting_file_exists(image):
    if not image.has(*_WIFI_SETTING):
        return FAIL, "rtl8822_setting.bin missing: no Wi-Fi"
    return PASS, "rtl8822_setting.bin"
