"""github: what is sent holds no private values, and show.sh prints it."""

import subprocess
import tempfile
import unittest
from pathlib import Path

import support
from sloth_pipeline import github

VALUES = [(support.PWHASH, "<password-hash>"), ("alice", "<user>")]


class GithubTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name)

    def write(self, **parts):
        return github.write(self.dest, "ID", "c0ffee", parts, VALUES)

    def show(self, part):
        return subprocess.run(["bash", "show.sh", part], cwd=self.dest, capture_output=True,
                              text=True)

    def test_private_values_are_in_no_file(self):
        log = f"ERROR: usermod -p '{support.PWHASH}' in /home/alice\n"
        self.write(build=(False, log), **{"gate1-prod": (True, log)})
        for path in self.dest.rglob("*"):
            if path.is_file():
                self.assertNotIn(support.PWHASH, path.read_text(), path.name)
                self.assertNotIn("alice", path.read_text(), path.name)
        self.assertIn("<password-hash>", (self.dest / "summary.md").read_text())

    def test_log_with_leftovers_is_not_sent(self):
        values = [("secret-name", "<pc-name>")]
        # Glued to other letters, so mask() does not see a whole word.
        github.write(self.dest, "ID", "c0ffee", {"build": (False, "a\nxsecret-namex\n")}, values)
        text = (self.dest / "build.txt").read_text()
        self.assertIn("This log is not shown", text)
        self.assertIn("pc-name", text)
        for path in self.dest.rglob("*.*"):
            if path.is_file():
                self.assertNotIn("secret-name", path.read_text())
        self.assertEqual(self.show("build").returncode, 1)

    def test_show(self):
        self.write(build=(True, "one\n::error::two\n"), **{"gate1-dev": (False, "bad\n")})
        good, bad = self.show("build"), self.show("gate1-dev")
        self.assertEqual((good.returncode, bad.returncode), (0, 1))
        first, *log, last = good.stdout.splitlines()
        self.assertEqual(log, ["one", "::error::two"])
        self.assertEqual(first, "::stop-commands::" + last.strip(":"))

    def test_every_part_has_a_step(self):
        workflow = (github.FILES / "ci-log.yml").read_text()
        for part, title in github.TITLES.items():
            self.assertIn(f"run: bash show.sh {part}\n", workflow)
            self.assertIn(title, workflow)

    def test_actions_page(self):
        page = "https://github.com/o/r/actions?query=branch%3Aci-log"
        for url in ("https://github.com/o/r.git", "https://github.com/o/r", "git@github.com:o/r.git"):
            self.assertEqual(github.actions_page(url), page)
        self.assertEqual(github.actions_page("/tmp/r.git"), "branch ci-log")


if __name__ == "__main__":
    unittest.main()
