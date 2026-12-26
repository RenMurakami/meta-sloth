"""The signature of a .swu."""

import subprocess
import tempfile
from pathlib import Path


def verify_signature(pubkey, data, sig):
    """Check an RSA-PSS signature the way SWUpdate on the board does."""
    with tempfile.TemporaryDirectory() as tmp:
        d, s = Path(tmp) / "data", Path(tmp) / "sig"
        d.write_bytes(data)
        s.write_bytes(sig)
        return subprocess.run(
            ["openssl", "dgst", "-sha256", "-verify", str(pubkey),
             "-sigopt", "rsa_padding_mode:pss", "-sigopt", "rsa_pss_saltlen:-2",
             "-signature", str(s), str(d)],
            capture_output=True).returncode == 0
