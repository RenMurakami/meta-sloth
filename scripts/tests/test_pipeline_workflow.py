"""The workflow `pipeline` of the workspace: its order, and how it waits for the PC."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from test_support import SCRIPTS
from sloth_pipeline.steps.step1_checkout.wait_for_quick_check import _JOB
from sloth_pipeline.steps.step8_report.make_report import WORKFLOWS
from sloth_pipeline.steps.step8_report.print_run_info import _WORKFLOW

DOT_GITHUB = SCRIPTS.parents[1] / ".github"
CONTEXT = "ci (build on the PC)"
BEGAN = "2026-12-28T10:00:00Z"

# Answers like `gh api PATH --jq FILTER`; no answer while the file is not there.
FAKE_GH = """#!/bin/sh
case "$2" in
repos/o/ws/actions/runs/7) echo '{"created_at": "%s"}' ;;
repos/o/ws/commits/c0ffee/statuses*) cat statuses.json ;;
esac > answer.json && jq -r "$4" answer.json
""" % BEGAN
# Instead of a pause: the next answer.
FAKE_SLEEP = """#!/bin/sh
echo pause >> pauses
mv "$(ls next-* | head -n 1)" statuses.json
"""


def fake_status(state, at="2026-12-28T10:09:00Z", context=CONTEXT):
    return {"state": state, "created_at": at, "context": context,
            "description": f"build-1: {state}", "target_url": "https://github.com/o/ws/runs/1"}


@unittest.skipUnless((DOT_GITHUB / "workflows").is_dir(), "meta-sloth is not in a workspace")
class TestPipelineWorkflow(unittest.TestCase):
    def setUp(self):
        self.workflow = (DOT_GITHUB / "workflows" / _WORKFLOW).read_text()
        self.jobs = dict(re.findall(r"^  (\w+):\n(    name: .*?)(?=^  \w+:\n|^  #|\Z)",
                                    self.workflow.split("\njobs:\n")[1], re.M | re.S))

    def test_order(self):
        self.assertEqual(list(self.jobs), ["check", "ci", "cd"])
        needs = {name: re.findall(r"^    needs: (.*)", job, re.M)
                 for name, job in self.jobs.items()}
        self.assertEqual(needs, {"check": [], "ci": ["check"], "cd": ["ci"]})

    def test_only_main_is_delivered(self):
        conditions = {name: re.findall(r"^    if: (.*)", job, re.M)
                      for name, job in self.jobs.items()}
        self.assertEqual(conditions, {"check": [], "ci": [],
                                      "cd": ["github.ref == 'refs/heads/main'"]})

    def test_names_that_have_to_be_the_same(self):
        """The PC looks for the first job; the others look for the marks of the results."""
        self.assertIn(f"    name: {_JOB}\n", self.jobs["check"])
        for kind, name in WORKFLOWS.items():
            context = re.search(r'context="(.*)"', (DOT_GITHUB / "workflows" / name).read_text())
            self.assertIn(f'wait-for-result.sh "{context[1]}" ', self.jobs[kind])


@unittest.skipUnless((DOT_GITHUB / "workflows").is_dir(), "meta-sloth is not in a workspace")
@unittest.skipUnless(shutil.which("jq"), "jq is not installed")
class TestWaitForResult(unittest.TestCase):
    def wait(self, *answers, minutes=1):
        """Run the script; answers: the statuses GitHub knows, one list for each time it asks."""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for name, text in (("gh", FAKE_GH), ("sleep", FAKE_SLEEP)):
                (tmp / name).write_text(text)
                (tmp / name).chmod(0o755)
            for number, answer in enumerate(answers):
                if answer is not None:
                    (tmp / (f"next-{number}" if number else "statuses.json")).write_text(
                        json.dumps(answer))
            env = dict(os.environ, PATH=f"{tmp}:{os.environ['PATH']}", GITHUB_REPOSITORY="o/ws",
                       GITHUB_RUN_ID="7", GITHUB_SHA="c0ffee",
                       GITHUB_STEP_SUMMARY=str(tmp / "summary"))
            r = subprocess.run(["bash", str(DOT_GITHUB / "scripts/wait-for-result.sh"), CONTEXT,
                                str(minutes)], cwd=tmp, env=env, capture_output=True, text=True,
                               timeout=20)
            self.pauses = len((tmp / "pauses").read_text().split()) if (
                tmp / "pauses").exists() else 0
            self.summary = (tmp / "summary").read_text() if (tmp / "summary").exists() else ""
        self.text = r.stdout + r.stderr
        return r.returncode

    def test_result(self):
        self.assertEqual(self.wait([fake_status("success")]), 0, self.text)
        self.assertEqual(self.summary, "[build-1: success](https://github.com/o/ws/runs/1)\n")
        self.assertEqual(self.wait([fake_status("failure")]), 1)
        self.assertIn("build-1: failure", self.summary)
        self.assertEqual(self.pauses, 0)

    def test_waits(self):
        """While there is no answer, no result, or one that is not the last."""
        pending = [fake_status("pending")]
        self.assertEqual(self.wait(None, [], pending, pending, [fake_status("success"), *pending]),
                         0, self.text)
        self.assertEqual(self.pauses, 4)
        self.assertEqual(self.text.count("build-1: pending"), 1)

    def test_the_newest_result_counts(self):
        self.assertEqual(self.wait([fake_status("success"), fake_status("failure")]), 0)

    def test_what_does_not_count(self):
        """A result from before the push, and one of something else."""
        old = fake_status("success", at="2026-12-28T09:59:59Z")
        other = fake_status("success", context="cd (delivery to the board)")
        self.assertEqual(self.wait([other, old], [fake_status("failure"), other, old]), 1)
        self.assertEqual(self.pauses, 1)

    def test_no_result_in_time(self):
        self.assertEqual(self.wait([], minutes=0), 1)
        self.assertIn("::error::No result within 0 minutes", self.text)


if __name__ == "__main__":
    unittest.main()
