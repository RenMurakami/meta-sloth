"""Running a program: its output is shown and recorded, also after Ctrl-C."""

import contextlib
import io
import os
import unittest

import test_support  # noqa: F401 - makes sloth_pipeline importable
from sloth_pipeline.tools.process.run_with_recorded_output import run_with_recorded_output


class TestRunWithRecordedOutput(unittest.TestCase):
    def run_script(self, script, record):
        with contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(io.StringIO()) as err:
            status = run_with_recorded_output(["sh", "-c", script], record, os.environ,
                                              cwd="/", stop_note="stopping ...")
        self.shown, self.errors = out.getvalue(), err.getvalue()
        return status

    def test_shows_and_records(self):
        lines = []
        self.assertEqual(self.run_script("pwd; echo two >&2; exit 3", lines.append), 3)
        self.assertEqual(lines, ["/\n", "two\n"])
        self.assertEqual((self.shown, self.errors), ("/\ntwo\n", ""))

    def test_ctrl_c_waits_for_the_end_of_the_program(self):
        """More output than a pipe holds follows: the program must not get stuck."""
        lines = []

        def spy_record(line):
            if line == "first\n":
                raise KeyboardInterrupt
            lines.append(line)

        script = "echo first; yes | head -n 200000; echo cleaned up"
        self.assertEqual(self.run_script(script, spy_record), 130)
        self.assertEqual((len(lines), lines[-1]), (200001, "cleaned up\n"))
        self.assertEqual(self.errors, "stopping ...\n")


if __name__ == "__main__":
    unittest.main()
