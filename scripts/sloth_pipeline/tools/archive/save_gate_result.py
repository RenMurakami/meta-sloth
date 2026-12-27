"""Keeping the result of a gate on the board with the build."""

from sloth_pipeline.config.image_names import find_image_kind
from sloth_pipeline.tools.archive.build_json import find_build_json, save_build_json
from sloth_pipeline.tools.archive.set_build_status import set_board_gate_result


def save_gate_result(archive_dir, build_id, image, text, failed, gate):
    """Write gate<N>-<kind>.txt and the result into build.json.

    Return the path of the report, or None if the archive has no such build.
    """
    build, kind = find_build_json(archive_dir, build_id), find_image_kind(image)
    img = (build or {}).get("images", {}).get(kind)
    if img is None:
        return None
    report = archive_dir / build_id / f"gate{gate}-{kind}.txt"
    report.write_text(text)
    set_board_gate_result(img, gate, failed)
    save_build_json(archive_dir / build_id, build)
    return report


def save_boot_problem(archive_dir, build_id, image, problem, gate):
    """The board does not run the build, so the gate that comes next has failed."""
    return save_gate_result(archive_dir, build_id, image, problem + "\n", [problem], gate)
