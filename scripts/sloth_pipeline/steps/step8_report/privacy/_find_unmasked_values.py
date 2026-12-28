"""The second look at a masked log, with simpler rules than the first.

A log in which it finds something must not be sent.
"""

import re

from sloth_pipeline.steps.step8_report.privacy._mask_private_values import HASH_ID

# What to look for besides the known values.
_SIGNS = [(re.compile(regex), label) for regex, label in (
    (r"PRIVATE KEY-----", "private key"),
    (r"\$" + HASH_ID + r"\\*\$", "password hash"),
    (r"gh[pousr]_\w{20}|github_pat_|tskey-", "token"),
    (r"(?<!\d)192\.168\.\d+\.\d|(?<!\d)100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d",
     "IP address"),
    (r"(?i)fe80::", "IP address"),
)]


def find_unmasked_values(text, values):
    """What is still private in a masked text, by name; empty if it can be sent."""
    lower = text.lower()
    found = {new.strip("<>") for value, new in values
             if len(value) > 5 and value.lower() in lower}
    found |= {label for regex, label in _SIGNS if regex.search(text)}
    return sorted(found)
