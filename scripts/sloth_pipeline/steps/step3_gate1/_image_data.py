"""What the checks look at: plain values, all read before the first check runs."""

import json
from dataclasses import dataclass, field
from pathlib import Path

from sloth_pipeline.tools.swu.read_swu import SwuContent, read_swu
from sloth_pipeline.tools.swu.verify_signature import verify_signature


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
class _Image:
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


def load_image_data(files, expected, read, exist):
    """Read one image's .swu, manifest and testdata.json.

    files: {"swu", "manifest", "testdata"} -> Path; read, exist: the rootfs
    files to look for, see read_files_of_rootfs().  Raises ValueError if it is no .swu.
    """
    package = read_swu(files["swu"], expected.image, expected.rootfs_name, read, exist)
    pubkey = expected.pubkey_file
    signed = (package.signature is not None and pubkey.is_file()
              and verify_signature(pubkey, package.description, package.signature))
    settings, settings_error = _try(lambda: json.loads(files["testdata"].read_text()), {})
    packages, packages_error = _try(lambda: _package_names(files["manifest"]), set())
    return _Image(expected, package, files["swu"].stat().st_size, signed,
                 _content(pubkey), _content(expected.keys_file),
                 settings, settings_error, packages, packages_error)


def _try(read, otherwise):
    """(what read() returns, "") or (otherwise, the error)"""
    try:
        return read(), ""
    except (OSError, ValueError) as e:
        return otherwise, str(e)


def _package_names(manifest):
    return {line.split()[0] for line in manifest.read_text().splitlines() if line.strip()}


def _content(path):
    return path.read_bytes() if path.is_file() else None
