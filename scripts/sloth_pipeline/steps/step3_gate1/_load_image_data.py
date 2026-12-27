"""Reading everything the checks need, so that the checks only have to judge."""

import json

from sloth_pipeline.steps.step3_gate1._image_data import Image
from sloth_pipeline.tools.swu.read_swu import read_swu
from sloth_pipeline.tools.swu.verify_signature import verify_signature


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
    return Image(expected, package, files["swu"].stat().st_size, signed,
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
