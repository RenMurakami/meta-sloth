"""Which container a build used."""

import subprocess


def read_container_image_id(cfg):
    """The image ID of the build container, recorded so a build can be redone."""
    return subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", cfg.docker_image],
        capture_output=True, text=True).stdout.strip()
