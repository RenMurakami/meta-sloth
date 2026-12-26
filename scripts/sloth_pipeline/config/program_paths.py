"""Where this program lies."""

from pathlib import Path

# meta-sloth itself: this file is meta-sloth/scripts/sloth_pipeline/config/paths.py.
LAYER_DIR = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = LAYER_DIR / "scripts"
# The command that a user types.
PROGRAM = SCRIPTS_DIR / "sloth-pipeline"
