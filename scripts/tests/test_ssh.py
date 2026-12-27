"""Running a command on the board: what ssh says when it cannot, with a local shell in its place."""

import contextlib
import io
import unittest
from unittest import mock

import test_support  # noqa: F401 - makes sloth_pipeline importable
from sloth_pipeline.tools.board import ssh


class TestSsh(unittest.TestCase):
    def test_only_the_message_of_ssh_is_shown(self):
        with mock.patch.object(ssh, "SSH", ("sh", "-c", "echo PASS a; echo lost; exit 255")), \
                self.assertRaises(ssh.BoardUnreachable) as e:
            ssh.try_to_run_on_board("root@board", "true")
        self.assertEqual(str(e.exception), "lost")

    def test_unreachable_board_stops(self):
        with mock.patch.object(ssh, "SSH", ("sh", "-c", "exit 255")), \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            ssh.run_on_board("root@board", "true")
        self.assertEqual(e.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
