"""hook: which pushes start CI, and which files it leaves alone."""

import os
import subprocess
import time
import unittest

from fake_github import GithubTestCase, git
from support import run_cli


class HookTest(GithubTestCase):
    def push(self, *args):
        """git push as an editor does it: without the settings of the shell.  Its output."""
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLOTH_")}
        r = subprocess.run(["git", "-C", str(self.ws), "push", *args], env=env, timeout=20,
                           capture_output=True, text=True)
        return r.stdout + r.stderr

    def test_push_starts_ci(self):
        self.assertIn("starts nothing", run_cli("hook")[1])
        self.assertIn("to dev or feature/x starts CI",
                      run_cli("hook", "dev", "feature/x")[1])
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
        run_cli("hook", "dev")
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
        run_cli("hook", "--remove")
        git(self.ws, "reset", "-q", "--hard", "origin/dev")
        self.commit()
        self.assertNotIn("background", self.push())

    def test_hook_of_somebody_else_stays(self):
        path = self.ws / ".git/hooks/reference-transaction"
        path.parent.mkdir(exist_ok=True)
        path.write_text("#!/bin/sh\n")
        self.assertEqual(run_cli("hook", "dev")[0], 2)
        self.assertEqual(run_cli("hook", "--remove")[0], 2)
        self.assertEqual(path.read_text(), "#!/bin/sh\n")

    def test_hook_with_a_bad_branch_name(self):
        for name in ("a b", "$(id)", "a;b", "..", "a)b"):
            self.assertEqual(run_cli("hook", name)[0], 2, name)


if __name__ == "__main__":
    unittest.main()
