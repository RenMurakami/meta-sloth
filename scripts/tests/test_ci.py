"""ci: the pushed commit is built in its own directory.  GitHub is a local directory here."""

import contextlib
import io
import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import support  # noqa: F401 - puts sloth_pipeline on sys.path
from sloth_pipeline import cli

SECRETS = ("sloth-authorized_keys", "sloth-root-password.hash",
           "sloth-swupdate.key", "sloth-swupdate.pub")

# Stands in for the sloth-pipeline of the commit that is built.  Status 0: a good
# build, 1: Gate 1 fails for the dev image, 2: it stops before it has an ID.
FAKE_PIPELINE = """import datetime, json, os, subprocess, sys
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
    images[kind] = {"gate1": {"verdict": verdict}}
json.dump({"id": build.name, "started": datetime.datetime.now().isoformat(timespec="seconds"),
           "kas_exit": 0, "images": images, "kas_config": os.environ["SLOTH_KAS_CONFIG"],
           "repos": {"workspace": {"commit": commit, "dirty": False}}},
          open(build / "build.json", "w"))
print("the build ran")
sys.exit(status)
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
        (self.tmp / ".gitconfig").write_text(
            "[protocol \"file\"]\nallow = always\n[init]\ndefaultBranch = main\n"
            "[user]\nname = t\nemail = t@example.invalid\n")
        env = {"SLOTH_WORKSPACE": str(self.ws), "SLOTH_ARCHIVE": str(self.tmp / "archive"),
               "SLOTH_CI_DIR": str(self.ci), "SLOTH_MACHINE": "other", "HOME": str(self.tmp),
               "GIT_CONFIG_GLOBAL": str(self.tmp / ".gitconfig")}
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
        return self.run_cli("ci", *args)

    def run_cli(self, *args):
        """(exit status, what was printed) of sloth-pipeline."""
        out = io.StringIO()
        out.reconfigure = lambda **_: None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                status = cli.main(list(args))
            except SystemExit as e:
                status = e.code
        return status, out.getvalue()

    def sent(self, name):
        """A file of the result on "GitHub", or None."""
        r = subprocess.run(["git", "-C", f"{self.tmp}/ws.git", "show", f"ci-log:{name}"],
                           capture_output=True, text=True)
        return None if r.returncode else r.stdout

    def test_builds_the_pushed_commit(self):
        pushed = self.head(self.ws)
        (self.ws / "meta-sloth/scripts/sloth-pipeline").write_text("not committed")
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "not pushed")
        status, out = self.run_ci("dev")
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

    def test_work_that_is_not_pushed(self):
        (self.ws / "meta-sloth/scripts/sloth-pipeline").write_text("not committed")
        status, out = self.run_ci()
        self.assertEqual(status, 2)
        self.assertIn("changes in meta-sloth (not committed)", out)
        git(self.ws / "meta-sloth", "checkout", "-q", ".")
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "not pushed")
        status, out = self.run_ci()
        self.assertEqual(status, 2)
        self.assertIn("1 commit(s) (not pushed)", out)
        self.assertFalse(self.ci.exists())

    def test_result_is_sent(self):
        status, out = self.run_ci()
        self.assertEqual(status, 0, out)
        self.assertIn("the build ran", out)
        self.assertIn("result on GitHub", out)
        self.assertEqual(self.sent("commit").strip(), self.head(self.ws))
        self.assertEqual(self.sent("state"), "success\n")
        self.assertEqual(self.sent("build.txt"), "built at <ip>\n::error::only text\n")
        self.assertIn("prod: pass", self.sent("gate1-prod.txt"))
        self.assertIn("branches: [ci-log]", self.sent(".github/workflows/ci-log.yml"))

    def test_failed_result_replaces_the_one_before(self):
        self.run_ci()
        self.write_pipeline(self.ws / "meta-sloth", 1)
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws / "meta-sloth", "push", "-q", "origin", "HEAD:main")
        git(self.ws, "push", "-q")
        self.assertEqual(self.run_ci()[0], 1)
        self.assertEqual(self.sent("state"), "failure\n")
        self.assertEqual([self.sent(f"{part}.status") for part in
                          ("build", "gate1-prod", "gate1-dev")], ["0\n", "0\n", "1\n"])
        count = subprocess.run(["git", "-C", f"{self.tmp}/ws.git", "rev-list", "--count",
                                "ci-log"], capture_output=True, text=True).stdout
        self.assertEqual(count.strip(), "1")

    def test_build_that_did_not_start(self):
        self.write_pipeline(self.ws / "meta-sloth", 2)
        git(self.ws, "commit", "-q", "-am", "two")
        git(self.ws / "meta-sloth", "push", "-q", "origin", "HEAD:main")
        git(self.ws, "push", "-q")
        self.assertEqual(self.run_ci()[0], 1)  # sys.exit("text") is status 1
        self.assertEqual(self.sent("build.txt"), "kas file not found\n")
        self.assertEqual(self.sent("build.status"), "1\n")
        self.assertIsNone(self.sent("gate1-prod.txt"))
        self.assertIn("kas file not found", self.sent("summary.md"))

    def test_github_refuses_the_result(self):
        hook = self.tmp / "ws.git/hooks/pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        status, out = self.run_ci()
        self.assertEqual(status, 0)  # the build is still good
        self.assertIn("Send it later:  sloth-pipeline report build-1", out)
        hook.unlink()
        self.assertEqual(self.run_cli("report", "build-1")[0], 0)
        self.assertEqual(self.sent("title"), "build-1: PASS\n")

    def test_report_preview(self):
        self.run_ci()
        git(self.tmp / "ws.git", "branch", "-D", "ci-log")
        status, out = self.run_cli("report", "build-1", "--preview", f"{self.tmp}/preview")
        self.assertEqual(status, 0, out)
        self.assertIn("<ip>", (self.tmp / "preview/build.txt").read_text())
        self.assertIsNone(self.sent("commit"))
        self.assertEqual(self.run_cli("report", "build-1", "--preview", str(self.tmp))[0], 2)

    def test_report_of_a_dirty_build(self):
        self.run_ci()
        path = self.tmp / "archive/build-1/build.json"
        record = json.loads(path.read_text())
        record["repos"]["workspace"]["dirty"] = True
        path.write_text(json.dumps(record))
        status, out = self.run_cli("report", "build-1")
        self.assertEqual(status, 2)
        self.assertIn("uncommitted changes in workspace", out)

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
        # Nobody watches a run in the background, so GitHub shows the reason.
        self.assertEqual(self.sent("state"), "failure\n")
        self.assertIn("Is the meta-sloth commit it records pushed?", self.sent("summary.md"))

    def test_once(self):
        self.assertIn("the build ran", self.run_ci("--once")[1])
        status, out = self.run_ci("--once")
        self.assertEqual(status, 0)
        self.assertIn("has built", out)
        self.assertNotIn("the build ran", out)
        self.assertIn("the build ran", self.run_ci()[1])

    def push(self, *args):
        """git push as an editor does it: without the settings of the shell.  Its output."""
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLOTH_")}
        r = subprocess.run(["git", "-C", str(self.ws), "push", *args], env=env, timeout=20,
                           capture_output=True, text=True)
        return r.stdout + r.stderr

    def commit(self):
        git(self.ws, "commit", "-q", "--allow-empty", "-m", "next")

    def test_push_starts_ci(self):
        self.assertIn("starts nothing", self.run_cli("hook")[1])
        self.assertIn("to dev or feature/x starts CI",
                      self.run_cli("hook", "dev", "feature/x")[1])
        self.commit()
        out = self.push()
        self.assertIn("CI of dev runs in the background", out)
        log = self.tmp / "ci.log"
        for _ in range(200):
            if "result on GitHub" in log.read_text():
                break
            time.sleep(0.1)
        self.assertEqual((self.sent("commit") or "").strip(), self.head(self.ws), log.read_text())
        self.assertIn("the build ran", log.read_text())

    def test_what_does_not_start_ci(self):
        self.run_cli("hook", "dev")
        self.commit()
        git(self.ws, "branch", "other")
        self.assertNotIn("background", self.push("origin", "other"))
        hook = self.tmp / "ws.git/hooks/pre-receive"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        self.assertIn("rejected", self.push())
        hook.unlink()
        # Somebody else pushes; we fetch it.
        subprocess.run(["git", "clone", "-q", "-b", "dev", f"{self.tmp}/ws.git",
                        f"{self.tmp}/else"], check=True, capture_output=True)
        git(self.tmp / "else", "commit", "-q", "--allow-empty", "-m", "theirs")
        git(self.tmp / "else", "push", "-q")
        git(self.ws, "fetch", "-q")
        self.assertFalse((self.tmp / "ci.log").exists())
        self.run_cli("hook", "--remove")
        git(self.ws, "reset", "-q", "--hard", "origin/dev")
        self.commit()
        self.assertNotIn("background", self.push())

    def test_hook_of_somebody_else_stays(self):
        path = self.ws / ".git/hooks/reference-transaction"
        path.parent.mkdir(exist_ok=True)
        path.write_text("#!/bin/sh\n")
        self.assertEqual(self.run_cli("hook", "dev")[0], 2)
        self.assertEqual(self.run_cli("hook", "--remove")[0], 2)
        self.assertEqual(path.read_text(), "#!/bin/sh\n")

    def test_hook_with_a_bad_branch_name(self):
        for name in ("a b", "$(id)", "a;b", "..", "a)b"):
            self.assertEqual(self.run_cli("hook", name)[0], 2, name)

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
