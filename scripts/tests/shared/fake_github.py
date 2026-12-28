"""A workspace with meta-sloth, and "GitHub": two bare repositories and a small API."""

import base64
import io
import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shared import test_support  # noqa: F401 - makes sloth_pipeline importable
from shared.fake_github_api import FAKE_PASSWORD, FakeGithubApi

SECRETS = ("sloth-authorized_keys", "sloth-root-password.hash",
           "sloth-swupdate.key", "sloth-swupdate.pub")

# Stands in for the sloth-pipeline of the commit that is built.  Status 0: a good
# build, 1: Gate 1 fails for the dev image, 2: it stops before it has an ID.
FAKE_PIPELINE = """import datetime, hashlib, json, os, subprocess, sys
from pathlib import Path
status = %d
archive = Path(os.environ["SLOTH_ARCHIVE"])
json.dump({"args": sys.argv[1:], "env": {k: v for k, v in os.environ.items()
          if k.startswith("SLOTH_")}}, open(archive / "call.json", "w"))
if status == 2:
    sys.exit("kas file not found")
commit = subprocess.run(["git", "-C", os.environ["SLOTH_WORKSPACE"], "rev-parse", "HEAD"],
                        capture_output=True, text=True).stdout.strip()
build = archive / f"build-{len(list(archive.iterdir()))}"
build.mkdir()
(build / "build.log").write_text("built at 192.168.7.7\\n::error::only text\\n")
images = {}
for kind, verdict in (("prod", "pass"), ("dev", "fail" if status else "pass")):
    (build / f"gate1-{kind}.txt").write_text(f"Gate 1 {kind}: {verdict}\\n")
    images[kind] = {"gate1": {"verdict": verdict}, "files": {"swu": f"{kind}.swu"},
                    "status": "checked" if verdict == "pass" else "failed"}
(build / "prod.swu").write_bytes(b"the update")
(build / "SHA256SUMS").write_text(hashlib.sha256(b"the update").hexdigest() + "  prod.swu\\n")
json.dump({"id": build.name, "started": datetime.datetime.now().isoformat(timespec="seconds"),
           "status": "failed" if status else "checked", "machine": "other",
           "kas_exit": 0, "images": images, "kas_config": os.environ["SLOTH_KAS_CONFIG"],
           "repos": {"workspace": {"commit": commit, "dirty": False}}},
          open(build / "build.json", "w"))
print("the build ran")
sys.exit(status)
"""


def git(where, *args):
    subprocess.run(["git", "-C", str(where), *args], check=True, capture_output=True)


class TestCaseGithub(unittest.TestCase):
    """self.ws is a clone of ws.git, on the branch dev; its submodule is meta-sloth."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.ws, self.ci = self.tmp / "ws", self.tmp / "ci"
        (self.tmp / "archive").mkdir()
        (self.tmp / ".gitconfig").write_text(
            "[protocol \"file\"]\nallow = always\n[init]\ndefaultBranch = main\n"
            "[user]\nname = t\nemail = t@example.invalid\n"
            f"[url \"{self.tmp}/\"]\ninsteadOf = https://github.com/o/\n"
            f"[credential]\nhelper = store --file={self.tmp}/passwords\n")
        (self.tmp / "passwords").write_text(f"https://t:{FAKE_PASSWORD}@github.com\n")
        self.fake_api = FakeGithubApi()
        self.addCleanup(self.fake_api.stop)
        env = {"SLOTH_WORKSPACE": str(self.ws), "SLOTH_ARCHIVE": str(self.tmp / "archive"),
               "SLOTH_CI_DIR": str(self.ci), "SLOTH_MACHINE": "other", "HOME": str(self.tmp),
               "GIT_CONFIG_GLOBAL": str(self.tmp / ".gitconfig"),
               "SLOTH_GITHUB_API": self.fake_api.url}
        patch = mock.patch.dict(os.environ, env)
        patch.start()
        self.addCleanup(patch.stop)

        for name in ("ws", "layer"):
            subprocess.run(["git", "init", "-q", "--bare", f"{self.tmp}/{name}.git"], check=True)
        subprocess.run(["git", "clone", "-q", f"{self.tmp}/layer.git", f"{self.tmp}/layer"],
                       check=True, capture_output=True)
        self.write_pipeline(self.tmp / "layer", 0)
        git(self.tmp / "layer", "push", "-q", "origin", "HEAD:main")
        subprocess.run(["git", "clone", "-q", "https://github.com/o/ws.git", str(self.ws)],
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

    def sent(self, name, kind="ci"):
        """A file of the newest result on "GitHub", or None."""
        reports = [inputs["report"] for workflow, inputs in self.fake_api.runs
                   if workflow == f"show-{kind}-result.yml"]
        if not reports:
            return None
        with tarfile.open(fileobj=io.BytesIO(base64.b64decode(reports[-1]))) as tar:
            return tar.extractfile(name).read().decode() if name in tar.getnames() else None

    def sent_titles(self):
        return [inputs["title"] for _, inputs in self.fake_api.runs]

    def commit(self):
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "next")
