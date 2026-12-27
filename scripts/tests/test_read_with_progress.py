"""Reading a big file to send it: all of it, and how often it says how far it is."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import test_support  # noqa: F401 - makes sloth_pipeline importable
from sloth_pipeline.common.read_with_progress import read_with_progress


class TestReadWithProgress(unittest.TestCase):
    def test_all_blocks_and_the_messages(self):
        content = bytes(range(256)) * (40 << 12)  # 40 MiB: 10 blocks
        with tempfile.NamedTemporaryFile() as f, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            f.write(content)
            f.flush()
            blocks = list(read_with_progress(Path(f.name), messages=4))
        self.assertEqual(b"".join(blocks), content)
        self.assertEqual(len(blocks), 10)
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertEqual(lines[-1], "  sent 41.94 MB of 41.94 MB")


if __name__ == "__main__":
    unittest.main()
