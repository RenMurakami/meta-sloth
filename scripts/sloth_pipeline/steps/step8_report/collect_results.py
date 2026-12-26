"""The parts of a result: each one is a step of ci-log/ci-log.yml, green or red."""

from sloth_pipeline.config.image_names import IMAGES

TITLES = {"build": "Build",
          **{f"gate1-{kind}": f"Gate 1: {image}" for kind, image in IMAGES.items()}}


def collect_results(record, directory):
    """{part: (passed, log)} of an archived build."""
    parts = {"build": (record.get("kas_exit") == 0, _read(directory / "build.log"))}
    for kind in IMAGES:
        gate1 = record.get("images", {}).get(kind, {}).get("gate1")
        if gate1:
            parts[f"gate1-{kind}"] = (gate1["verdict"] == "pass",
                                      _read(directory / f"gate1-{kind}.txt"))
    return parts


def _read(path):
    return path.read_text(errors="replace") if path.is_file() else f"({path.name} is missing)\n"
