"""Is the Wi-Fi setting file there?  Without it there is no Wi-Fi (F5)."""

from sloth_pipeline.steps.step3_gate1.check_results import FAIL, PASS
from sloth_pipeline.steps.step3_gate1.define_check import define_check

# usrmerge puts /lib under /usr/lib.
WIFI_SETTING = ("usr/lib/firmware/rtl8822_setting.bin", "lib/firmware/rtl8822_setting.bin")


@define_check("Wi-Fi setting file (F5)", exists=WIFI_SETTING)
def check_wifi_setting_file_exists(image):
    if not image.has(*WIFI_SETTING):
        return FAIL, "rtl8822_setting.bin missing: no Wi-Fi"
    return PASS, "rtl8822_setting.bin"
