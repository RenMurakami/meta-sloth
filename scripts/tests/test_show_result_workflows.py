"""The workflows of the workspace that show a result: they fit what the pipeline sends."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_support import SCRIPTS
from sloth_pipeline.steps.step8_report._pack_report_files import pack_report_files
from sloth_pipeline.steps.step8_report.make_report import TITLES, WORKFLOWS, make_report
from sloth_pipeline.steps.step8_report.write_report_files import write_report_files

DOT_GITHUB = SCRIPTS.parents[1] / ".github"
SHOW = "bash .github/scripts/show-report-part.sh"


@unittest.skipUnless((DOT_GITHUB / "workflows").is_dir(), "meta-sloth is not in a workspace")
class TestShowResultWorkflows(unittest.TestCase):
    def setUp(self):
        self.workflows = {kind: (DOT_GITHUB / "workflows" / name).read_text()
                          for kind, name in WORKFLOWS.items()}

    def test_every_part_has_a_step(self):
        steps = "".join(self.workflows.values())
        for part, title in TITLES.items():
            self.assertIn(f"run: {SHOW} {part}\n", steps)
            self.assertRegex(steps, f'- name: "?{re.escape(title)}"?\n')

    @unittest.skipUnless(shutil.which("jq"), "jq is not installed")
    def test_shows_what_is_sent(self):
        """Run the commands of the workflows on a report, as GitHub does."""
        parts = {"ci": {"build": (True, "one\n::error::two\n"), "gate1-dev": (False, "bad\n")},
                 "cd": {"delivery": (True, "one\n::error::two\n"), "gate4": (False, "bad\n")}}
        for kind, workflow in self.workflows.items():
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                (tmp / "sent").mkdir()
                write_report_files(tmp / "sent", make_report(kind, "ID", "c0ffee", parts[kind]), [])
                inputs = {"title": "ID: FAIL", "report": pack_report_files(tmp / "sent")}
                self.assertEqual(set(re.findall(r"^      (\w+):$", workflow, re.M))
                                 & set(inputs), set(inputs))
                (tmp / "event.json").write_text(json.dumps({"inputs": inputs}))
                shutil.copytree(DOT_GITHUB, tmp / ".github")
                self._run_step(tmp, re.search(r"Unpack the report\n        run: \|\n(.*?)\n\n",
                                              workflow, re.S)[1])
                good, bad = (self._run_step(tmp, f"{SHOW} {part}") for part in parts[kind])
                self.assertEqual((good.returncode, bad.returncode), (0, 1))
                first, *log, last = good.stdout.splitlines()
                self.assertEqual(log, ["one", "::error::two"])
                self.assertEqual(first, "::stop-commands::" + last.strip(":"))
                for name in re.findall(r"\$\(cat (\w+)\)", workflow):
                    self.assertTrue((tmp / "report" / name).is_file(), name)
                for name in re.findall(r"report/([\w-]+)\.txt", workflow):
                    self.assertIn(name, TITLES)

    @staticmethod
    def _run_step(directory, commands):
        env = dict(os.environ, GITHUB_EVENT_PATH=str(directory / "event.json"))
        return subprocess.run(["bash", "-e", "-c", commands], cwd=directory, env=env,
                              capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
