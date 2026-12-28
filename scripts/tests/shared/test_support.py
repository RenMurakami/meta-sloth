"""Shared by all tests: the import path, and running sloth-pipeline in the test process.

Run the tests with:  python3 -m unittest discover -s meta-sloth/scripts/tests
The folder tests/ is then in the import path: that is why "from shared import" works.

This file and test_case_cd.py hold no tests.  The other files here each stand in for
one thing the pipeline works with: fake_swu.py (builds), fake_github.py (the workspace
and GitHub, with fake_github_api.py), fake_hawkbit.py (the update server) and
mock_board.py (the board).  test_case_cd.py puts them together for the tests of cd.
README.md, "Tests", says when a name starts with fake_, mock_ or spy_.
"""

import contextlib
import io
import sys
from pathlib import Path

# Make the sloth_pipeline package importable however the tests are started.
SCRIPTS = Path(__file__).resolve().parents[2]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from sloth_pipeline import cli # noqa: E402


def run_cli(*args):
    """Run a command line; return (exit status, what it printed)."""
    out = io.StringIO()
    out.reconfigure = lambda **_: None
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            status = cli.main(list(args))
        except SystemExit as e:
            status = e.code
    return status, out.getvalue()
