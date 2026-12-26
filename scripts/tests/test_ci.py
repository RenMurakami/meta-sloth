"""ci: the pushed commit is built in its own directory.  GitHub is a local directory here."""

import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401 - puts sloth_pipeline on sys.path
from sloth_pipeline import cli

SECRETS = ("sloth-authorized_keys", "sloth-root-password.hash",
           "sloth-swupdate.key", "sloth-swupdate.pub")

# Stands in for the sloth-pipeline of the commit that is built.
FAKE_PIPELINE = """import json, os, sys
json.dump({"args": sys.argv[1:], "env": {k: v for k, v in os.environ.items()
          if k.startswith("SLOTH_")}}, open(os.environ["SLOTH_ARCHIVE"] + "/call.json", "w"))
sys.exit(%d)
"""


def git(where, *args):
    subprocess.run(["git", "-C", str(where), *args], check=True, capture_output=True)


class CiTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.ws, self.ci = self.tmp / "ws", self.tmp / "ci"
        (self.tmp / "archive").mkdir()
        config = {"protocol.file.allow": "always", "user.name": "t",
                  "user.email": "t@example.invalid", "init.defaultBranch": "main"}
        env = {"SLOTH_WORKSPACE": str(self.ws), "SLOTH_ARCHIVE": str(self.tmp / "archive"),
               "SLOTH_CI_DIR": str(self.ci), "SLOTH_MACHINE": "other", "HOME": str(self.tmp),
               "GIT_CONFIG_COUNT": str(len(config))}
        for i, (key, value) in enumerate(config.items()):
            env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = key, value
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)

        for name in ("ws", "layer"):
            subprocess.run(["git", "init", "-q", "--bare", f"{self.tmp}/{name}.git"], check=True)
        subprocess.run(["git", "clone", "-q", f"{self.tmp}/layer.git", f"{self.tmp}/layer"],
                       check=True, capture_output=True)
        self.write_pipeline(self.tmp / "layer", 0)
        git(self.tmp / "layer", "push", "-q", "origin", "HEAD:main")
        subprocess.run(["git", "clone", "-q", f"{self.tmp}/ws.git", str(self.ws)],
                       check=True, capture_output=True)
        git(self.ws, "checkout", "-q", "-b", "dev")
        git(self.ws, "submodule", "add", "-q", f"{self.tmp}/layer.git", "meta-sloth")
        git(self.ws, "commit", "-q", "-m", "one")
        git(self.ws, "push", "-q", "-u", "origin", "dev")
        for name in SECRETS:
            (self.ws / name).write_text(f"content of {name}\n")

    @staticmethod
    def write_pipeline(layer, status):
        (layer / "scripts").mkdir(exist_ok=True)
        (layer / "scripts/sloth-pipeline").write_text(FAKE_PIPELINE % status)
        git(layer, "add", "scripts")
        git(layer, "commit", "-q", "-m", f"exit {status}")

    def head(self, path):
        return subprocess.run(["git", "-C", str(path), "rev-parse", "HEAD"],
                              capture_output=True, text=True).stdout.strip()

    def run_ci(self, *args):
        """(exit status, what was printed) of sloth-pipeline ci."""
        out = io.StringIO()
        out.reconfigure = lambda **_: None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                status = cli.main(["ci", *args])
            except SystemExit as e:
                status = e.code
        return status, out.getvalue()

    def test_builds_the_pushed_commit(self):
        pushed = self.head(self.ws)
        (self.ws / "meta-sloth/scripts/sloth-pipeline").write_text("not committed")
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "not pushed")
        status, out = self.run_ci()
        self.assertEqual(status, 0, out)
        self.assertEqual(self.head(self.ci), pushed)
        call = json.loads((self.tmp / "archive/call.json").read_text())
        self.assertEqual(call["args"], ["build"])
        self.assertEqual(call["env"]["SLOTH_WORKSPACE"], str(self.ci))
        self.assertIn("sloth-orin-nano-fetch.yml", call["env"]["SLOTH_KAS_CONFIG"])
        self.assertNotIn("SLOTH_MACHINE", call["env"])
        for name in SECRETS:
            self.assertEqual((self.ci / name).read_text(), (self.ws / name).read_text())
            self.assertEqual((self.ci / name).stat().st_mode & 0o777, 0o600)

    def test_next_commit_and_failure(self):
        self.assertEqual(self.run_ci()[0], 0)
        self.write_pipeline(self.ws / "meta-sloth", 1)
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws / "meta-sloth", "push", "-q", "origin", "HEAD:main")
        git(self.ws, "push", "-q")
        (self.ws / SECRETS[1]).write_text("new hash")
        self.assertEqual(self.run_ci()[0], 1)
        self.assertEqual(self.head(self.ci / "meta-sloth"), self.head(self.ws / "meta-sloth"))
        self.assertEqual((self.ci / SECRETS[1]).read_text(), "new hash")

    def test_commit_by_hash(self):
        first = self.head(self.ws)
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "two")
        git(self.ws, "push", "-q")
        self.assertEqual(self.run_ci(first)[0], 0)
        self.assertEqual(self.head(self.ci), first)

    def test_not_on_github(self):
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "not pushed")
        status, out = self.run_ci(self.head(self.ws))
        self.assertEqual(status, 2)
        self.assertIn("is not on GitHub", out)

    def test_meta_sloth_not_pushed(self):
        self.write_pipeline(self.ws / "meta-sloth", 3)  # committed, not pushed
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws, "push", "-q")
        status, out = self.run_ci()
        self.assertEqual(status, 2)
        self.assertIn("Is the meta-sloth commit it records pushed?", out)

    def test_missing_secret(self):
        (self.ws / SECRETS[0]).unlink()
        status, out = self.run_ci()
        self.assertEqual(status, 2)
        self.assertIn("Secrets for a build", out)

    def test_directory_inside_the_workspace(self):
        with mock.patch.dict(os.environ, {"SLOTH_CI_DIR": str(self.ws / "ci")}):
            self.assertEqual(self.run_ci()[0], 2)


if __name__ == "__main__":
    unittest.main()
