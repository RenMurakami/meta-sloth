# scripts

Tools that work with Sloth builds and boards. None of them is part of an image.

| Script | Runs on | What it does |
|---|---|---|
| [`sloth-pipeline`](#sloth-pipeline) | the build host (WSL or Linux) | Builds the OTA packages, checks them (Gate 1), archives every build, installs a build on the board and checks it there (Gate 2). |
| [`sloth-target-check.sh`](#sloth-target-checksh) | the board | PASS/FAIL health check of a running board. |
| [`sloth-net-debug.sh`](#sloth-net-debugsh) | the board | Network report from the D8 bring-up. |

```
scripts/
├── README.md               this file
├── sloth-pipeline          the command (a launcher for sloth_pipeline/)
├── sloth_pipeline/         the pipeline's code
│   ├── cli.py              command line, dispatch to commands/
│   ├── config.py           settings from the environment
│   ├── common.py           small helpers
│   ├── repos.py            git state of the workspace repositories
│   ├── kas.py              kas in the build container, build outputs
│   ├── swu.py              reading a .swu and the rootfs inside it
│   ├── gate1.py            Gate 1 checks
│   ├── board.py            the board over SSH: commands, install, slots, reboot
│   ├── gate2.py            Gate 2: runs sloth-target-check.sh on the board
│   ├── github.py           sends a result to GitHub Actions
│   ├── ci-log/             the workflow that shows it there
│   ├── redact.py           hides private values in logs that leave this PC
│   ├── archive.py          the build archive
│   └── commands/           one file per command
├── tests/                  unit tests for sloth_pipeline
├── sloth-target-check.sh   on the board
└── sloth-net-debug.sh      on the board
```

## sloth-pipeline

Each build gets an ID, a board-free check (Gate 1) and its own folder in an
archive, so any build can be found and installed again later. `deploy` installs
a build on the board and checks it there (Gate 2), then reboots once more and
checks it again (Gate 4). If a gate fails, the board goes back to the build it
ran before.

`sloth-pipeline build` does this:

1. Records the commit of every repository in the workspace and gives the
   build an ID. Uncommitted changes are allowed; they are saved with the build.
2. Builds the `.swu` of each image with kas in the yocto-jetson-buildenv
   container (`sloth-image-swupdate`, `sloth-image-dev-swupdate`). The ID goes
   into the image's `/etc/buildinfo`.
3. Runs Gate 1 on each `.swu`.
4. Copies the results into `$SLOTH_ARCHIVE/<ID>/`.

It exits with status 0 only if the build worked and every image passed Gate 1.

### Before the first run

Run it on the build host, not inside the build container: the container does
not see the archive. It starts the container itself.

- **Build container:** the `yocto-jetson:wrynose` image from
  [yocto-jetson-buildenv](https://github.com/RenMurakami/yocto-jetson-buildenv),
  and `docker/yocto-shell.sh` in the workspace (the directory that holds
  `meta-sloth`).
- **Secrets:** four files in the workspace, described in the main README under
  [Secrets for a build](../README.md#secrets-for-a-build): the root SSH public
  key (`sloth-authorized_keys`), the root password hash
  (`sloth-root-password.hash`) and the key pair that signs updates
  (`sloth-swupdate.key`, `sloth-swupdate.pub`). The pipeline builds both
  images with all of them.
- **Archive:** a directory for the builds, named by `SLOTH_ARCHIVE`. On WSL
  put it on a Windows drive: the WSL disk does not shrink when old builds are
  deleted.

```bash
mkdir -p /mnt/r/sloth/builds
echo 'export SLOTH_ARCHIVE=/mnt/r/sloth/builds' >> ~/.bashrc
```

### Commands

```bash
S=~/yocto/meta-sloth/scripts/sloth-pipeline

$S build                            # sloth-image and sloth-image-dev
$S build --image prod               # only sloth-image (or --image dev)
$S build --image prod --tegraflash  # also keep the flash bundle (release, full reflash)
$S ci                               # build what is on GitHub, show the result there
$S report <ID>                      # send the result of a CI build to GitHub again
$S hook dev                         # from now on, a push of dev starts ci by itself
$S list                             # one line per archived build
$S check <ID>                       # Gate 1 again on an archived build
$S deploy <ID>                      # install its sloth-image on the board, Gates 2 and 4
$S gate2                            # check the build that runs on the board now
$S gate4                            # reboot the board and check it again
$S rollback                         # go back to the build in the other slot
```

| Command | What it does |
|---|---|
| `build [--image both\|prod\|dev] [--tegraflash]` | Build, Gate 1, archive. `--image` defaults to `both`. `--tegraflash` also archives the tegraflash bundle (about 2.5 GB per image). |
| `ci [commit] [--once] [--background]` | Check a workspace commit out from GitHub in `SLOTH_CI_DIR` and run `build` there, then show the result on GitHub Actions. Default: the current branch, which must be pushed. `--once` skips a commit that CI has built already. `--background` returns at once and implies `--once`. See [CI](#ci). |
| `hook [branch ...] [--remove]` | Start `ci` by itself after a push of these workspace branches. Without a branch it shows the present setting. See [CI after a push](#ci-after-a-push). |
| `report <ID> [--preview DIR]` | Send the result of an archived build to GitHub Actions again. With `--preview` it sends nothing and writes the files into `DIR`. |
| `check <ID>` | Run Gate 1 again on an archived build, after Gate 1 itself changed. It rewrites `gate1-*.txt` and the Gate 1 results in `build.json`. |
| `deploy <ID> [--image prod\|dev]` | Install an archived build on the board named by `SLOTH_BOARD`, reboot into it and run Gates 2 and 4. `--image` defaults to `prod`. See [Deploy](#deploy). |
| `gate2 [ID]` | Run Gate 2 on the board named by `SLOTH_BOARD`. It installs nothing. With an ID it fails if the board runs another build. |
| `gate4` | Reboot the board into the build it runs now and repeat the checks of Gate 2. It installs nothing and does not go back on a failure. |
| `rollback` | Save the board's log, switch to the other slot and reboot. It installs nothing. |
| `list` | Show every archived build: status (see [Gate 2](#gate-2)) and `.swu` size of each image, and the meta-sloth commit. Interrupted builds are listed as incomplete. |

Exit status: 0 for success. 1 when the build or a gate failed. 2 for a
setting or usage error, such as `SLOTH_ARCHIVE` not being set, or when the
board cannot be reached.

### Settings

All settings are environment variables. Only `SLOTH_ARCHIVE` is required, and
`SLOTH_BOARD` for the commands that use the board.

| Variable | Default | Meaning |
|---|---|---|
| `SLOTH_ARCHIVE` | none (required) | The archive directory. |
| `SLOTH_BOARD` | none (required by `deploy`, `gate2`, `gate4` and `rollback`) | The board's SSH address, `root@<board-ip>`. The SSH key must work without a password prompt. |
| `SLOTH_WORKSPACE` | the directory above `meta-sloth` | The directory holding `meta-sloth`, `docker/` and the build directory. The container sees it as `/work`. |
| `SLOTH_KAS_CONFIG` | `meta-sloth/kas/sloth-orin-nano.yml:meta-sloth/kas/machine-nvme.yml` | The kas configuration, relative to the workspace. |
| `SLOTH_MACHINE` | `sloth-orin-nano-nvme` | The machine of `SLOTH_KAS_CONFIG`. It is where the pipeline looks for the build outputs. |
| `SLOTH_KAS_BUILD_DIR` | `build-sloth` | The build directory, inside the workspace. |
| `SLOTH_KAS_WORK_DIR` | none | Where kas clones the layers, inside the workspace. Only for a kas configuration that fetches them. |
| `SLOTH_CI_DIR` | `~/sloth-ci` | The directory of `ci`. It must be outside the workspace. |
| `SLOTH_SSH_AUTHORIZED_KEYS` | `sloth-authorized_keys` | The root public key file, inside the workspace. |
| `SLOTH_ROOT_PASSWORD_HASH_FILE` | `sloth-root-password.hash` | The root password hash file, inside the workspace. |
| `SLOTH_SWUPDATE_KEY` | `sloth-swupdate.key` | The private key that signs the `.swu` files, inside the workspace. |
| `SLOTH_SWUPDATE_PUBKEY` | `sloth-swupdate.pub` | Its public half, installed in the image. |
| `YOCTO_IMAGE` | `yocto-jetson:wrynose` | The build container image. |

You can write path settings as host paths or in the container's spelling
(`/work/...`). They must lie inside the workspace, because that is all the
container can see.

### CI

`sloth-pipeline ci` builds what is on GitHub, not what is in your workspace.
Without an argument it stops if the workspace has changes that are not pushed.
With a branch or commit (`ci dev`) it builds what GitHub has.

1. It checks the commit out in `SLOTH_CI_DIR`, with the meta-sloth commit it
   records. The other layers are cloned at the commits pinned in
   `kas/sloth-orin-nano-fetch.yml`.
2. It copies the four [secrets](../README.md#secrets-for-a-build) there. They
   are not on GitHub.
3. It runs `sloth-pipeline build` of that commit. The build goes into the same
   archive as your own builds.
4. It sends the result to GitHub: the build log and the Gate 1 reports. They
   appear on the **Actions** page as a run of the workflow `ci`, one step per
   part. The commit that was built gets a check mark or a cross.

Only one build runs at a time; a second one waits. The directory needs about
45 GB. You can delete it when no CI run is active; the next run makes it again.

Everyone can read the result. User and host names, addresses, password hashes,
keys and tokens are replaced first (`<user>`, `<ip>`, ...). If a log still holds
such a value after that, a note is sent in its place. The logs in the archive
stay complete. GitHub cannot run the build itself: a build needs about 140 GB
of disk, and its machines have 14 GB.

The result travels as a commit on the branch `ci-log`. Each result replaces the
one before, so the branch never grows; the Actions page keeps the older runs for
90 days. Do not merge that branch.

### CI after a push

```bash
sloth-pipeline hook dev
```

After that, a `git push` of the workspace's `dev` starts two things. GitHub runs
its light check (`.github/workflows/pipeline-unit-test.yml` of the workspace), and this PC
runs `ci --background`. The push itself does not wait for either of them, and a
failed CI does not undo it.

- The push prints where the log is and how to stop the run. The PC must stay on
  until the run ends.
- Push meta-sloth before the workspace. Otherwise CI cannot get the commit, and
  shows that as a failure on GitHub.
- Pushes during a run wait for their turn. Then only the newest commit is built.
- A refused push starts nothing. Neither does a fetch of somebody else's work.

`hook` writes the file `.git/hooks/reference-transaction` of the workspace. It
stores the `SLOTH_*` settings of your shell in it, because an editor that pushes
may not have them. Run `hook` again after changing one. The file is not on
GitHub, so every clone needs its own. `hook --remove` deletes it.

### Build ID

`YYYYMMDD-HHMM-<meta-sloth commit>`, plus `-dirty` when meta-sloth or
tegra-demo-distro has uncommitted changes. If an ID is taken, `.2`, `.3`, ...
is added. Example: `20261124-0948-23fcaae-dirty`.

The ID goes into the image as `SLOTH_BUILD_ID` in `/etc/buildinfo`, together
with the branch and commit of every layer. Layers with uncommitted changes
show `-- modified`. To see which build a board runs:

```bash
ssh root@<board-ip> cat /etc/buildinfo
```

A build made with bitbake or kas directly, outside the pipeline, says `local`.

### Archive layout

```
$SLOTH_ARCHIVE/
├── 20261124-0948-23fcaae-dirty/
│   ├── build.json          commits, container image, status, Gate 1 results
│   ├── build.log           the whole kas output
│   ├── gate1-prod.txt      Gate 1 report of sloth-image
│   ├── gate1-dev.txt       Gate 1 report of sloth-image-dev
│   ├── gate2-prod.txt      Gate 2 report, once it ran on the board (or gate2-dev.txt)
│   ├── gate4-prod.txt      the same checks after one more reboot (or gate4-dev.txt)
│   ├── board-log-prod.txt  the board's log before a rollback (or board-log-dev.txt)
│   ├── sloth-image-<machine>.swu                    what the board installs
│   ├── sloth-image-<machine>.rootfs.manifest        package list
│   ├── sloth-image-<machine>.rootfs.spdx.json       SBOM
│   ├── sloth-image-<machine>.rootfs.testdata.json   build settings
│   ├── ... the same four files for sloth-image-dev
│   ├── SHA256SUMS
│   ├── meta-sloth.diff, meta-sloth-untracked.tar    only for a -dirty build
│   └── workspace.diff                               only for a -dirty build
└── .incomplete-<ID>/       a build that is running or was interrupted
```

A build of both images takes about 3.3 GB. It takes about 6 minutes when
only meta-sloth changed. Every `.swu` holds root's password hash, so keep the
archive private.

To install a build on a board, see
[OTA update](../README.md#ota-update) in the main README.
Use `<ID>/sloth-image-<machine>.swu` (or `sloth-image-dev-...`). A board
running the NVMe machine only accepts `.swu` files of the NVMe machine:
`/etc/hwrevision` names the machine.

### Gate 1

Gate 1 reads the `.swu` itself, the same file the board will install. It also
reads the image's manifest and `testdata.json` from the build. Each check gives
PASS, WARN, FAIL or INFO, and any FAIL fails the image. F2 to F5 stand for
failures found on the board before. The machine and distro configs explain
each one.

| Check | Fails when |
|---|---|
| `.swu` contents | the rootfs, capsule, ESP (L4TLauncher) or Lua script is missing |
| sw-description machine | it is for another machine |
| sw-description slots (F4) | the slots are not `/dev/disk/sloth-boot/APP{,_b}` |
| payload checksums | a sha256 in sw-description is missing or does not match the payload |
| signature | the `.swu` is not signed, or not with our key |
| build ID | `/etc/buildinfo` is missing, or it comes from another build |
| root password | it is empty (only a warning when locked) |
| root `authorized_keys` | it is missing (`sloth-image`; a warning on the dev image), its mode is not 600, or it differs from the key file |
| update public key | the image does not hold our public key, so the next OTA would be refused |
| sshd policy | the hardening drop-in is missing (`sloth-image`) |
| Wi-Fi setting file (F5) | `rtl8822_setting.bin` is missing |
| boot-disk links (F4) | `61-sloth-bootdisk.rules` is missing |
| hwrevision | it does not name the machine, so the next OTA would be refused |
| TNSPEC_MACHINE (F2) | it is not `jetson-orin-nano-devkit-super`: UEFI would reject the capsule |
| TEGRA_MINIMAL_BOOT (F3) | it is not `0` |
| no bench tools | `gdb`, `strace`, `gst-perf` or `gst-shark` is in `sloth-image` |
| `.swu` size | never fails; a warning when it changed by more than 15% since the last build |

To add a check, add it to the matching `_check_*` function in
[`sloth_pipeline/gate1.py`](sloth_pipeline/gate1.py). Then add a row here and
a test in [`tests/test_gate1.py`](tests/test_gate1.py).

### Deploy

`deploy` streams the `.swu` over SSH into `swupdate-client`, so nothing is
stored on the board. It does not use hawkBit.

1. It stops before touching the board if the build failed Gate 1, is for another
   machine or runs already, or if the running build has not passed its health
   gate. The running build is the fallback, so it has to be good.
2. SWUpdate checks the signature and writes the other slot. If it refuses the
   file, the board keeps running the old build.
3. The board reboots. `deploy` waits up to 15 minutes for a boot that passed the
   health gate. That is long enough for a bad build to fail three times and for
   UEFI to go back to the old slot, which counts as a failure.
4. Gate 2 runs on the new build.
5. The board reboots once more, and the same checks run again (Gate 4).

If Gate 2 or 4 fails, `deploy` saves the board's log (`board-log-<kind>.txt`) in
the build's archive folder and goes back to the old slot, like `rollback`.

A build that never passes the health gate goes back without `deploy`'s help. Its
log is lost, because the board keeps the log in RAM.

The board reboots without asking, so do not deploy while somebody uses it.

### Gate 2

Gate 2 checks a running board. It sends
[`sloth-target-check.sh`](#sloth-target-checksh) to the board's `/tmp`, runs it
and fails on any FAIL line, or if the script does not reach its end. Run it
after the boot has finished.

If the connection is lost during the checks, Gate 2 waits up to 5 minutes for it
and starts over. It fails if the connection stays away, or if the board rebooted
meanwhile. A board that cannot be reached cannot be rolled back either: it stays
on the new build until `rollback` can reach it.

The board says which build it runs (`/etc/buildinfo`), and the result goes into
that build's archive folder. `list` then shows the image as:

| Status | Meaning |
|---|---|
| `checked` | Gate 1 passed; not checked on a board yet |
| `verified` | the last gate on the board (2 or 4) passed |
| `rejected` | the last gate on the board failed, or the board did not start the build |
| `failed` | the build or Gate 1 failed |

To add a check, add it to `sloth-target-check.sh`.

### Gate 4

Gate 4 reboots the board and runs the checks of Gate 2 again. The first boot
after an update is special: UEFI installs the firmware capsule and the rootfs is
new. Some errors only show up in the ordinary boots after it.

### Tests

The tests run Gate 1 on small fake `.swu` files, and the commands for the
board on a fake board. They need no build, board or container, only Python and the
`openssl` command.

```bash
python3 -m unittest discover -s ~/yocto/meta-sloth/scripts/tests
```

## sloth-target-check.sh

A PASS/FAIL check of a running board. It covers the boot disk and slot, the
grown rootfs, `/data` and `/rec`, panic and watchdog reboot, the UEFI boot
order, the rescue system, the OTA state (build ID, health gate, slot, SWUpdate,
update public key), errors in this boot's log, the network, the SSH policy,
CUDA, TensorRT and the camera path. The exit status is the number of FAILs. It
is written for busybox `sh`.

The log check fails on every line at priority `err` or worse, except the known
harmless ones listed in the script. Add a line there only after finding out why
it is harmless.

Copy it to the board first, then run it. Piping it into `sh -s` lets commands
that read stdin eat the rest of the script. `scp` needs an sftp-server, which
`sloth-image` does not carry.

```bash
ssh root@<board-ip> 'cat > /tmp/sloth-target-check.sh' < ~/yocto/meta-sloth/scripts/sloth-target-check.sh
ssh root@<board-ip> sh /tmp/sloth-target-check.sh | tee sloth-target-check.txt
```

## sloth-net-debug.sh

The network report generator from the D8 bring-up. Run it on the board:
`sh sloth-net-debug.sh`. It writes `/tmp/sloth-net-debug.txt`.

The output files of both board scripts are gitignored, because they record
site details: addresses, host names and SSIDs.
