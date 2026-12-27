"""build, check and list with a fake build container: what ends up in the archive."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import fake_swu  # also makes sloth_pipeline importable
from test_support import run_cli
from sloth_pipeline.common.allow_only_one_run import allow_only_one_run
from sloth_pipeline.config.settings import Settings

# Stands in for docker/yocto-shell.sh: the "build" copies prepared files.
FAKE_CONTAINER = """#!/bin/sh
echo "$@" > "$YOCTO_WORK/container-call"
echo "building"
[ ! -e "$YOCTO_WORK/break-the-build" ] || { echo "ERROR: task failed"; exit 1; }
id=$(echo "$*" | sed 's/.*SLOTH_BUILD_ID=\\([^ ]*\\) .*/\\1/')
mkdir -p "$YOCTO_WORK/build-sloth/tmp/deploy/images/%(machine)s"
exec python3 "$YOCTO_WORK/make-outputs.py" "$id"
"""
FAKE_BUILD = """import sys
sys.path.insert(0, {tests!r})
import fake_swu  # also makes sloth_pipeline importable
from pathlib import Path
deploy = Path({deploy!r})
for kind in ("prod", "dev"):
    fake_swu.make_build(deploy, kind=kind, build_id=sys.argv[1], **{options!r}.get(kind, {{}}))
"""


class TestBuild(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws, self.archive = Path(tmp.name).resolve() / "ws", Path(tmp.name) / "archive"
        self.archive.mkdir()
        layer = self.ws / "meta-sloth"
        (layer / "kas").mkdir(parents=True)
        for name in ("sloth-orin-nano.yml", "machine-nvme.yml"):
            (layer / "kas" / name).write_text("")
        for args in (["init", "-q"], ["add", "."],
                     ["-c", "user.name=t", "-c", "user.email=t@example.invalid",
                      "commit", "-q", "-m", "one"]):
            subprocess.run(["git", "-C", str(layer), *args], check=True)
        fake_shell = self.ws / "docker" / "yocto-shell.sh"
        fake_shell.parent.mkdir()
        fake_shell.write_text(FAKE_CONTAINER % {"machine": fake_swu.MACHINE})
        fake_shell.chmod(0o755)
        fake_docker = self.ws / "bin" / "docker"
        fake_docker.parent.mkdir()
        fake_docker.write_text("#!/bin/sh\necho sha256:fake\n")
        fake_docker.chmod(0o755)
        self.outputs()
        (self.ws / "sloth-authorized_keys").write_bytes(fake_swu.KEY)
        (self.ws / "sloth-root-password.hash").write_text(fake_swu.PWHASH)
        (self.ws / "sloth-swupdate.key").write_bytes(fake_swu.key_pair("ours")[0])
        (self.ws / "sloth-swupdate.pub").write_bytes(fake_swu.key_pair("ours")[1])
        env = {k: v for k, v in os.environ.items() if not k.startswith("SLOTH_")}
        env.update(SLOTH_WORKSPACE=str(self.ws), SLOTH_ARCHIVE=str(self.archive),
                   PATH=f"{fake_docker.parent}:{os.environ['PATH']}")
        patch = mock.patch.dict(os.environ, env, clear=True)
        patch.start()
        self.addCleanup(patch.stop)

    def outputs(self, **options):
        """What the next build leaves behind; options per image, see fake_swu.make_build()."""
        deploy = self.ws / "build-sloth/tmp/deploy/images" / fake_swu.MACHINE
        # The key pair must be the same in the other process, so it is stored.
        (self.ws / "make-outputs.py").write_text(FAKE_BUILD.format(
            tests=str(Path(fake_swu.__file__).parent), deploy=str(deploy), options=options)
            .replace("from pathlib import Path\n",
                     "from pathlib import Path\n"
                     f"ours = (Path({str(self.ws)!r}, 'sloth-swupdate.key').read_bytes(),\n"
                     f"        Path({str(self.ws)!r}, 'sloth-swupdate.pub').read_bytes())\n"
                     "fake_swu.key_pair = lambda name: ours\n"))

    def newest(self):
        """(build.json, directory) of the newest build."""
        directory = max((d for d in self.archive.iterdir()), key=lambda d: d.stat().st_mtime_ns)
        return json.loads((directory / "build.json").read_text()), directory

    def test_a_second_build_at_the_same_time_stops(self):
        fake_run = allow_only_one_run(Settings().build_lock)
        status, out = run_cli("build")
        self.assertEqual(status, 2)
        self.assertIn("another sloth-pipeline build", out)
        self.assertEqual(list(self.archive.iterdir()), [])
        fake_run.close()
        self.assertEqual(run_cli("build")[0], 0)

    def test_good_build(self):
        status, out = run_cli("build")
        self.assertEqual(status, 0, out)
        record, directory = self.newest()
        self.assertEqual(record["id"], directory.name)
        self.assertEqual((record["status"], record["kas_exit"]), ("checked", 0))
        self.assertEqual(record["docker_image"]["id"], "sha256:fake")
        for kind, image in (("prod", "sloth-image"), ("dev", "sloth-image-dev")):
            img = record["images"][kind]
            self.assertEqual((img["image"], img["status"]), (image, "checked"))
            self.assertEqual(img["gate1"]["verdict"], "pass", img["gate1"])
            self.assertEqual(img["swu_size"], (directory / img["files"]["swu"]).stat().st_size)
            self.assertIn(f"Gate 1  {image} ({kind})",
                          (directory / f"gate1-{kind}.txt").read_text())
        sums = (directory / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(len(sums), 6)
        for line in sums:
            sha256, name = line.split("  ")
            self.assertEqual(sha256, hashlib.sha256((directory / name).read_bytes()).hexdigest())
        call = (self.ws / "container-call").read_text()
        self.assertIn("KAS_BUILD_DIR=/work/build-sloth ", call)
        self.assertIn("--target sloth-image-swupdate --target sloth-image-dev-swupdate", call)
        self.assertIn("building\n", (directory / "build.log").read_text())
        self.assertEqual([p.name for p in self.archive.iterdir()], [record["id"]])

    def test_one_image_and_the_size_before(self):
        run_cli("build")
        first = self.newest()[0]["id"]
        self.assertEqual(run_cli("build", "--image", "prod")[0], 0)
        record, _ = self.newest()
        self.assertEqual(list(record["images"]), ["prod"])
        size = next(r for r in record["images"]["prod"]["gate1"]["results"]
                    if r["check"] == ".swu size")
        self.assertIn(f"since {first}", size["detail"])
        self.assertNotEqual(record["id"], first)

    def test_failed_build(self):
        (self.ws / "break-the-build").touch()
        status, out = run_cli("build")
        self.assertEqual(status, 1)
        self.assertIn("build FAILED (kas exit 1)", out)
        record, directory = self.newest()
        self.assertEqual((record["status"], record["images"]), ("failed", {}))
        self.assertIn("ERROR: task failed", (directory / "build.log").read_text())

    def test_one_image_fails_gate1(self):
        self.outputs(dev={"shadow_pw": ""})
        self.assertEqual(run_cli("build")[0], 1)
        record, _ = self.newest()
        self.assertEqual(record["status"], "failed")
        self.assertEqual([record["images"][k]["status"] for k in ("prod", "dev")],
                         ["checked", "failed"])

    def test_missing_output(self):
        with (self.ws / "make-outputs.py").open("a") as f:
            f.write("next(deploy.glob('sloth-image-dev-*.manifest')).unlink()\n")
        self.assertEqual(run_cli("build")[0], 1)
        results = self.newest()[0]["images"]["dev"]["gate1"]["results"]
        self.assertEqual([r["result"] for r in results], ["FAIL"])
        self.assertIn("manifest", results[0]["detail"])

    def test_uncommitted_changes_are_saved(self):
        (self.ws / "meta-sloth/kas/machine-nvme.yml").write_text("changed\n")
        (self.ws / "meta-sloth/new").write_text("new\n")
        self.assertEqual(run_cli("build", "--image", "prod")[0], 0)
        record, directory = self.newest()
        self.assertTrue(record["id"].endswith("-dirty"))
        self.assertIn("+changed", (directory / "meta-sloth.diff").read_text())
        self.assertTrue((directory / "meta-sloth-untracked.tar").is_file())

    def test_settings_are_checked_first(self):
        for name, setting in (("sloth-swupdate.pub", "SLOTH_SWUPDATE_PUBKEY"),
                              ("sloth-swupdate.key", "SLOTH_SWUPDATE_KEY"),
                              ("sloth-root-password.hash", "SLOTH_ROOT_PASSWORD_HASH_FILE"),
                              ("sloth-authorized_keys", "SLOTH_SSH_AUTHORIZED_KEYS")):
            (self.ws / name).unlink()
            status, out = run_cli("build")
            self.assertEqual(status, 2)
            self.assertIn(f"{setting}:", out)
        self.assertEqual(list(self.archive.iterdir()), [])

    def test_check_again(self):
        run_cli("build")
        record, directory = self.newest()
        path = directory / "build.json"

        def statuses():
            now = json.loads(path.read_text())
            return now["status"], now["images"]["prod"]["status"], now["images"]["dev"]["status"]

        # A status from the board stays while Gate 1 passes.
        record["images"]["prod"]["status"] = "verified"
        path.write_text(json.dumps(record))
        self.assertEqual(run_cli("check", record["id"])[0], 0)
        self.assertEqual(statuses(), ("checked", "verified", "checked"))
        # Another key: Gate 1 fails.  The right key again: it passes.
        ours = (self.ws / "sloth-swupdate.pub").read_bytes()
        (self.ws / "sloth-swupdate.pub").write_bytes(fake_swu.key_pair("someone else")[1])
        self.assertEqual(run_cli("check", record["id"])[0], 1)
        self.assertEqual(statuses(), ("failed", "failed", "failed"))
        (self.ws / "sloth-swupdate.pub").write_bytes(ours)
        self.assertEqual(run_cli("check", record["id"])[0], 0)
        self.assertEqual(statuses(), ("checked", "checked", "checked"))
        # A file is gone.
        (directory / record["images"]["dev"]["files"]["swu"]).unlink()
        self.assertEqual(run_cli("check", record["id"])[0], 1)
        self.assertEqual(statuses(), ("failed", "checked", "failed"))
        self.assertEqual(run_cli("check", "no-such-build")[0], 2)

    def test_list(self):
        self.assertIn("no builds", run_cli("list")[1])
        run_cli("build", "--image", "prod")
        (self.ws / "break-the-build").touch()
        run_cli("build")
        shutil.copytree(self.newest()[1], self.archive / ".incomplete-20260101-0000-0000000")
        (self.archive / "no-build").mkdir()
        (self.archive / "damaged").mkdir()
        (self.archive / "damaged/build.json").write_text("{")
        status, out = run_cli("list")
        self.assertEqual(status, 0)
        lines = out.splitlines()
        self.assertEqual(lines[1].split()[1:3], ["checked", "-"])
        self.assertEqual(lines[2].split()[1:3], ["failed", "failed"])
        self.assertIn("(incomplete", lines[3])
        self.assertEqual(len(lines), 4)


if __name__ == "__main__":
    unittest.main()
