"""Where a build leaves its files."""


def find_build_outputs(cfg, image):
    """The files one image's build leaves in the deploy directory, by key."""
    base = f"{image}-{cfg.machine}"
    return {
        "swu": cfg.deploy / f"{base}.swu",
        "manifest": cfg.deploy / f"{base}.rootfs.manifest",
        "spdx": cfg.deploy / f"{base}.rootfs.spdx.json",
        "testdata": cfg.deploy / f"{base}.rootfs.testdata.json",
        "tegraflash": cfg.deploy / f"{base}.rootfs.tegraflash-tar.zst",
    }
