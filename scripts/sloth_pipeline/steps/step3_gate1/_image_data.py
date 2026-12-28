"""What the checks look at: plain values, all read before the first check runs."""

from dataclasses import dataclass, field
from pathlib import Path

from sloth_pipeline.tools.swu.read_swu import SwuContent


@dataclass
class Expected:
    """What the image should be, and what to compare it with."""
    id: str
    kind: str               # "prod" or "dev"
    image: str
    machine: str
    keys_file: Path         # root's authorized_keys
    pubkey_file: Path       # the key the board checks updates with
    prev: tuple = None      # (size, ID) of the build before

    @property
    def rootfs_name(self):
        return f"{self.image}-{self.machine}.rootfs.tar.gz"


@dataclass
class Image:
    """What the build made.  load_image_data() fills it."""
    expected: Expected
    package: SwuContent                # the .swu
    size: int                       # of the .swu
    is_signature_valid: bool        # by our key
    our_pubkey: bytes               # None if the file is missing
    our_keys: bytes                 # None if the file is missing
    settings: dict                  # testdata.json
    settings_error: str = ""
    packages: set = field(default_factory=set)      # the manifest
    packages_error: str = ""

    @property
    def description(self):
        return self.package.description.decode(errors="replace")

    def content(self, name):
        """The content of a rootfs file, or None if it is missing."""
        return self.package.rootfs.get(name, {}).get("data")

    def has(self, *names):
        """Is one of these files in the rootfs?"""
        return any(self.package.rootfs.get(name, {}).get("isfile") for name in names)
