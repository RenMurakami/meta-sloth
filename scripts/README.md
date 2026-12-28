# scripts

Tools that work with Sloth builds and boards. None of them is part of an image.

| Script | Runs on | What it does |
|---|---|---|
| [`sloth-pipeline`](#sloth-pipeline) | the build host (WSL or Linux) | Builds the OTA packages, checks them (Gate 1), archives every build, installs a build on the board and checks it there (Gate 2). |
| [`board/sloth-target-check/`](#sloth-target-check) | the board | PASS/FAIL health check of a running board. |

```
scripts/
├── README.md               this file
├── sloth-pipeline          the command (a launcher for sloth_pipeline/)
├── sloth_pipeline/         its code, for the build host
│   ├── cli.py              command line
│   ├── commands/           what can be typed: one file per command
│   ├── steps/              the way of a build, in order:
│   │   ├── step1_checkout/     get the commit from GitHub, with the secrets
│   │   ├── step2_build/        build it and keep the outputs
│   │   ├── step3_gate1/        check the .swu on the PC
│   │   │   └── checks/         one file per topic: swu, rootfs, login, build_settings
│   │   ├── step4_install/      put it on the board and start it
│   │   │   └── delivery/       the way of `cd`, like an update in the field
│   │   ├── step5_gate2/        check the running board
│   │   ├── step6_gate4/        reboot, and check the board again
│   │   ├── step7_rollback/     go back; only if a gate on the board failed
│   │   └── step8_report/       show the result on GitHub
│   │       ├── content/        what a report says
│   │       ├── privacy/        hide what is private in the logs
│   │       └── upload/         write the report as files, pack them, send them to GitHub
│   ├── tools/              one folder per thing outside: archive, board, Git, ...
│   ├── config/             settings from the environment
│   └── common/             small helpers
├── board/                  scripts that run on the board
│   └── sloth-target-check/     one file per section, run in the order of their numbers
└── tests/                  unit tests, in the same folders as what they test
    ├── commands/, steps/, tools/
    ├── workflows/              the workflows on GitHub
    └── shared/                 what several tests use: the stand-ins
```

Which steps a command runs:

| Command | 1 checkout | 2 build | 3 Gate 1 | 4 install | 5 Gate 2 | 6 Gate 4 | 7 rollback | 8 report |
|---|---|---|---|---|---|---|---|---|
| `ci` | ✔ | ✔ | ✔ | | | | | ✔ |
| `cd` | ✔ | after a push | after a push | ✔ | ✔ | ✔ | on a failure | ✔ |
| `build` | | ✔ | ✔ | | | | | |
| `deploy` | | | | ✔ | ✔ | ✔ | on a failure | |

`check`, `gate2`, `gate4`, `rollback` and `report` run one step again: 3, 5, 6,
7 and 8.

To change something, see [Changing the code](#changing-the-code).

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
$S cd dev                           # deliver the build of ci to the board, through hawkBit
$S report <ID>                      # send the result of a CI build to GitHub again
$S hook dev --cd main               # from now on, a push of dev starts ci, one of main ci and cd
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
| `ci [commit] [--background]` | Check a workspace commit out from GitHub in `SLOTH_CI_DIR` and run `build` there, then show the result on GitHub Actions. Default: the current branch, which must be pushed. `--background` is for the [hook](#ci-and-cd-after-a-push): it returns at once, and the run waits for the quick check on GitHub first. See [CI](#ci). |
| `cd [commit] [--background]` | Give the build that passed `ci` to the board through hawkBit, wait until the board has started it, and run Gates 2 and 4. It builds nothing. Default: the current branch, which must be pushed. `--background` is for the [hook](#ci-and-cd-after-a-push): it returns at once, waits for the quick check on GitHub and runs `ci` first. See [CD](#cd). |
| `hook [branch ...] [--cd branch ...] [--remove]` | Start `ci`, or `ci` and `cd` for the branches after `--cd`, by itself after a push of these workspace branches. Without a branch it shows the present setting. See [CI and CD after a push](#ci-and-cd-after-a-push). |
| `report <ID> [--preview DIR]` | Send the result of an archived build to GitHub Actions again. With `--preview` it sends nothing and writes the files into `DIR`. |
| `check <ID>` | Run Gate 1 again on an archived build, after Gate 1 itself changed. It rewrites `gate1-*.txt` and the Gate 1 results in `build.json`. |
| `deploy <ID> [--image prod\|dev]` | Install an archived build on the board named by `SLOTH_BOARD`, reboot into it and run Gates 2 and 4. `--image` defaults to `prod`. See [Deploy](#deploy). |
| `gate2 [ID]` | Run Gate 2 on the board named by `SLOTH_BOARD`. It installs nothing. With an ID it fails if the board runs another build. |
| `gate4` | Reboot the board into the build it runs now and repeat the checks of Gate 2. It installs nothing and does not go back on a failure. |
| `rollback` | Save the board's log, switch to the other slot and reboot. It installs nothing. |
| `list` | Show every archived build: status (see [Gate 2](#gate-2)) and `.swu` size of each image, and the meta-sloth commit. Interrupted builds are listed as incomplete. |

Exit status: 0 for success. 1 when the build, a gate or the delivery failed. 2 for a
setting or usage error, such as `SLOTH_ARCHIVE` not being set, or when the
board cannot be reached.

### Settings

All settings are environment variables. Only `SLOTH_ARCHIVE` is required, and
`SLOTH_BOARD` for the commands that use the board.

| Variable | Default | Meaning |
|---|---|---|
| `SLOTH_ARCHIVE` | none (required) | The archive directory. |
| `SLOTH_BOARD` | none (required by `cd`, `deploy`, `gate2`, `gate4` and `rollback`) | The board's SSH address, `root@<board-ip>`. The SSH key must work without a password prompt. |
| `SLOTH_WORKSPACE` | the directory above `meta-sloth` | The directory holding `meta-sloth`, `docker/` and the build directory. The container sees it as `/work`. |
| `SLOTH_KAS_CONFIG` | `meta-sloth/kas/sloth-orin-nano.yml:meta-sloth/kas/machine-nvme.yml` | The kas configuration, relative to the workspace. |
| `SLOTH_MACHINE` | `sloth-orin-nano-nvme` | The machine of `SLOTH_KAS_CONFIG`. It is where the pipeline looks for the build outputs. |
| `SLOTH_KAS_BUILD_DIR` | `build-sloth` | The build directory, inside the workspace. |
| `SLOTH_KAS_WORK_DIR` | none | Where kas clones the layers, inside the workspace. Only for a kas configuration that fetches them. |
| `SLOTH_CI_DIR` | `~/sloth-ci` | The directory of `ci`. It must be outside the workspace. |
| `SLOTH_HAWKBIT_URL` | `http://localhost:8080` | The hawkBit server, for `cd`. |
| `SLOTH_HAWKBIT_LOGIN` | `~/sloth-ota/.env` | A file with the lines `HAWKBIT_USER=...` and `HAWKBIT_PASSWORD=...`. The password is never printed. |
| `SLOTH_HAWKBIT_TARGET` | `sloth-01` | The name of the board in hawkBit. |
| `SLOTH_GITHUB_API` | `https://api.github.com` | The API of GitHub. Only the tests use another one. |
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
4. It shows the result on GitHub: the build log and the Gate 1 reports. They
   appear on the **Actions** page as a run of the workflow `show ci result`, one
   step per part. The commit that was built gets a check mark or a cross.

Only one build runs at a time; a second one waits. The directory needs about
45 GB. You can delete it when no CI run is active; the next run makes it again.

Everyone can read the result. User and host names, addresses, password hashes,
keys and tokens are replaced first (`<user>`, `<ip>`, ...). If a log still holds
such a value after that, a note is sent in its place. The logs in the archive
stay complete. GitHub cannot run the build itself: a build needs about 140 GB
of disk, and its machines have 14 GB.

The workflow is `.github/workflows/show-ci-result.yml` of the workspace. The PC
starts it through the API of GitHub (`workflow_dispatch`) and sends the files of
the report as its input. GitHub only starts it if it is on `main`. The input can
hold 65,535 characters. A normal report needs about 6,000; the log of a build
that starts from nothing loses its first part. If a result was not sent, the
build itself is still good: `report <ID>` sends the result again.

The API needs a login. The pipeline uses the one of `git push` over HTTPS: it gets
the token from `git credential` and never prints it. The token must be allowed to
start workflows. A classic one needs the scope `repo`, a fine-grained one the
permission **Actions: Read and write**.

### CD

`sloth-pipeline cd` gives the board the build that passed CI, the way an update
reaches it in the field, and checks it there. `deploy` is the quick way on the
bench, over SSH.

1. **Delivery.** It waits for a CI run to finish, then looks for the build of the
   commit in the archive. A merge commit gets the build of the commit with the same
   files. Only [after a push](#ci-and-cd-after-a-push) it runs CI itself before
   that. It stops if there is no such build, if CI failed,
   or if the build failed on the board before. Then it puts `sloth-image` into
   hawkBit (a software module with the `.swu` and a distribution set, both with
   the build ID as version) and assigns it to the board. The commit on GitHub
   gets a yellow dot: delivered, but not started yet.
2. **Start.** The board fetches the build by itself, writes it into the other slot
   and starts it at the next power-on. `cd` says when the build is written, so
   that you can switch the board off and on. It waits up to one hour until the
   board tells hawkBit how that went. If the board could not start the build, it is back
   on the old one already.
3. **Gate 2 and Gate 4,** over SSH, as in [Deploy](#deploy). Gate 4 reboots the
   board. If one fails, `cd` saves the board's log and goes back to the old build.
4. **Report.** The run of the workflow `show cd result` is on the **Actions** page,
   one step per part, and the yellow dot becomes a check mark or a cross. The
   board's log stays in the archive on this PC.

If the board is not switched on within the hour, the yellow dot stays. Run `cd`
again later: what is done already is left out, but the gates always run. Ctrl-C
during the wait does the same as the end of the hour.

If hawkBit or the board does not answer, `cd` tries again after 30 seconds. After
three tries it stops, and the commit gets a cross. That says nothing about the
build, so `cd` can run again.

While one `cd` waits for the board, another one can assign a newer build. The
first one then ends with a cross.

Each delivery adds about 1 GB to the disk of hawkBit, and hawkBit takes 20 GB in
all (its setting `maxArtifactStorage`). Delete old distribution sets and software
modules there from time to time.

`cd` and its checks run from your workspace, not from the commit that is delivered.

The workflow is `.github/workflows/show-cd-result.yml` of the workspace. It gets
the result in the same way as that of [CI](#ci).

### CI and CD after a push

```bash
sloth-pipeline hook dev --cd main
```

After that, a `git push` of the workspace starts three things, one after the other:

| | Where it runs | What it does | `dev` | `main` |
|---|---|---|---|---|
| **1. Quick check** | GitHub | shell script syntax, the unit tests of `sloth-pipeline`; about one minute | ✔ | ✔ |
| **2. CI** | this PC | a build and Gate 1, see [CI](#ci); about 8 minutes | ✔ | ✔ |
| **3. CD** | this PC and the board | the delivery, Gate 2 and Gate 4, see [CD](#cd) | | ✔ |

Each one starts only if the one before has passed. The **Actions** page shows them
as three jobs of one run of the workflow `pipeline`
(`.github/workflows/pipeline.yml` of the workspace). The jobs 2 and 3 do no work
themselves: they wait until the PC has sent the result, and link to its logs. On
the PC, `ci --background` or `cd --background` asks GitHub for the result of the
quick check before it builds.

The push itself does not wait for them, and a failure does not undo it.

- The push prints where the log is and how to stop the run. The PC must stay on
  until the run ends.
- Push meta-sloth before the workspace. Otherwise CI cannot get the commit, and
  shows that as a failure on GitHub.
- Only what is at work at that moment counts, never a build from the past:

  | What is pushed | What happens |
  |---|---|
  | a new commit | It waits until the build before it has ended. Of several that wait, only the newest is built |
  | the same commit again, while its run is still at work (also while `cd` waits for the board) | Nothing new is started. The push says so |
  | `main`, while CI builds the same files for `dev` (or the other way round) | It waits for that build and takes its result. If the build is good, `main` goes on with CD |
  | a commit whose run has ended | Everything starts again, with a new build. A `git push` that says `Everything up-to-date` does this too |
- After a push of `main`, look into the log: it says when the board has the
  build and can be switched off and on. Without that, job 3 ends with a cross after
  90 minutes. Run `cd main` later, and then **Re-run failed jobs** on GitHub.
- If you stop a run on the PC, cancel the run on GitHub too. It would wait for the
  result: job 2 up to three hours.
- A merge of a pull request on GitHub starts nothing on the PC, because no push
  from it took place. Start `cd main --background` by hand then.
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

To add a check, write a function in the file of its topic in
[`steps/step3_gate1/checks/`](sloth_pipeline/steps/step3_gate1/checks/) and add
it to the list `CHECKS` in the `__init__.py` there. Then add a row here and a test
in [`tests/steps/test_gate1.py`](tests/steps/test_gate1.py).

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

Gate 2 checks a running board. It joins the files of
[`sloth-target-check/`](#sloth-target-check) into one script, sends it to the
board's `/tmp`, runs it and fails on any FAIL line, or if the script does not reach its end. Run it
after the boot has finished.

If the connection is lost during the checks, Gate 2 waits up to 15 minutes for it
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

To add a check, put it into the file of its section in
[`board/sloth-target-check/`](board/sloth-target-check/). A new section is a new
file, and its number is its place in the order.

### Gate 4

Gate 4 reboots the board and runs the checks of Gate 2 again. The first boot
after an update is special: UEFI installs the firmware capsule and the rootfs is
new. Some errors only show up in the ordinary boots after it.

### Changing the code

The code is made of functions, not of classes. These principles shape it:

| Principle | Here |
|---|---|
| **Do one thing.** "Make each program do one thing well" ([McIlroy, Pinson and Tague, 1978](https://danluu.com/mcilroy-unix/)) | One file does one job, and its first line says which. |
| **Names that say it, and only once.** "Use Intention-Revealing Names", "Use Searchable Names" (Robert C. Martin, *Clean Code*, chapter 2). The form is that of [PEP 8](https://peps.python.org/pep-0008/#naming-conventions): lowercase words joined with `_`, and short names for files | A name says what is done to what: `copy_secrets`, `check_root_password`. A file with one function has its name, a file with several has the name of their topic: `checks/login.py`, as in [Django](https://github.com/django/django/tree/main/django/core/checks). No file name begins with the name of its folder, so `commands/check.py` holds `check_command`. A question with a yes or no answer starts with `is_` or `has_`, like `is_update_written`. The `if` is where it is asked, not in a name. No two functions share a name, so a search or an error leads to one place. What starts with `_` is private: a name to its file, an attribute to its class, a file to its folder. |
| **Functional core, imperative shell.** Decide in functions that only compute; read, write and start programs in a thin layer around them ([Gary Bernhardt](https://www.destroyallsoftware.com/screencasts/catalog/functional-core-imperative-shell)) | `_image_data.py` reads the `.swu`; the files in `checks/` only judge what it read. `_make_kas_command.py` makes the command; `run_kas_in_container.py` runs it. |
| **Hide one decision per module.** A decision that may change is known in one place only ([Parnas, 1972](https://cse.sc.edu/~mgv/csce330f24/ParnasCriteria.pdf)) | Only `tools/archive/` knows `build.json`. Only `tools/board/` knows SSH and `nvbootctrl`. |
| **High cohesion, low coupling.** What belongs together lies together, and the parts know little of each other ([Stevens, Myers and Constantine, 1974](https://dblp.uni-trier.de/rec/journals/ibmsj/StevensMC74.html)) | One folder per step. If a step has several files for one purpose, they get a folder of their own: `step8_report/privacy/`. Values are passed as arguments; there is no global state. |
| **Not smaller than one job.** Small parts "taken to the extreme" are hard to follow too ([Ousterhout, lecture notes](https://web.stanford.edu/~ouster/cgi-bin/cs190-winter18/lecture.php?topic=modularDesign)). "Place related classes and top-level functions together in a module" ([Google](https://google.github.io/styleguide/pyguide.html#316-naming)) | A part gets its own file if it changes for another reason, if two places use it, or if it hides how to use something outside the program. Otherwise it stays a `_function` in the file that uses it. |

There are three layers. Each one uses only the layers below it.

| Layer | Holds | Example |
|---|---|---|
| `commands/` | the arguments of a command, and which steps it runs | `deploy`: steps 4 to 7 |
| `steps/` | the work, in the order of the numbers. The `__init__.py` of each folder lists the entries in `__all__`: the functions that a command or another step uses. | the checks of Gate 1; going back to the other slot |
| `tools/` | how to use one thing outside the program | the board over SSH; reading a `.swu`; the archive |

`config/` and `common/` are below all of them.

| To add | Do this |
|---|---|
| a command | a file in `commands/` with the name of the command, in it a function `<name>_command` under `@define_command(...)`, and the function in `commands/__init__.py` |
| a Gate 1 check | a function under `@define_check(...)` in the file of its topic in `steps/step3_gate1/checks/`, the function in `CHECKS` in the `__init__.py` there, and a row under [Gate 1](#gate-1) |
| a check on the board | the file of its section in `board/sloth-target-check/` |
| a test | `tests/commands/`, `tests/steps/` or `tests/tools/`, wherever the code lies that it calls. A stand-in goes into `tests/shared/` |
| a setting | `config/settings.py`, its default in `config/default_settings.py`, and the table under [Settings](#settings) |

[`tests/test_structure.py`](tests/test_structure.py) checks the rules: the
layers, no step uses a later one, a step is used only through its entries, private
names and files start with `_`, a check of Gate 1 reads nothing by itself, a file
with one function has its name, no file name begins with the name of its folder, no
two functions have the same name, no name holds a condition, no file has more than
120 lines, and the names of tests and stand-ins start with the right word.

### Tests

The tests run Gate 1 on small fake `.swu` files, `build` with a fake container,
CI with a local directory and a small fake API in place of GitHub, CD with a small
fake hawkBit, and the commands for the board on a mock board. They need no build,
board or container, only Python, Git and the `openssl` command. The tests of the
workflows also need `jq` and the workspace around meta-sloth; without them they are
skipped.

```bash
cd ~/yocto/meta-sloth/scripts/tests
python3 -m unittest                    # all of them
python3 -m unittest commands.test_ci   # one file
```

The rules for them:

- The main class comes first and has the name of its file: `TestGate2` in
  `test_gate2.py`. Tests of another part go into the file of that part. A class
  that only prepares tests is a `TestCase...`, like `TestCaseCd`.
- A test calls public functions only, also those in a `_file`. That a test needs
  a `_function` is no reason to make it public.
- The first word of a name says what it is, for files, classes, functions and
  variables: `test_` for tests and what they share, or the kind of stand-in
  ([Fowler, *Test Double*](https://martinfowler.com/bliki/TestDouble.html)).
  Results and plain input values have no such word.

  | Word | The stand-in | Example |
  |---|---|---|
  | `fake_` | works by itself, or is made-up data | the hawkBit server, `fake_state` |
  | `mock_` | gives the answers a test tells it, and records how it was used | the board |
  | `spy_` | only records what it gets | `spy_record` |

- A function or method that is no test never starts with `test_`: unittest would
  run it.

## sloth-target-check

A PASS/FAIL check of a running board. It covers the boot disk and slot, the
grown rootfs, `/data` and `/rec`, panic and watchdog reboot, the UEFI boot
order, the rescue system, the OTA state (build ID, health gate, slot, SWUpdate,
update public key), errors in this boot's log, the network, the SSH policy,
CUDA, TensorRT and the camera path. The exit status is the number of FAILs. It
is written for busybox `sh`.

[`board/sloth-target-check/`](board/sloth-target-check/) has one file per section.
They only work together, as one script in the order of their numbers:
`00-helpers.sh` first, `99-summary.sh` last.

The log check fails on every line at priority `err` or worse, except the known
harmless ones listed in `81-log-errors.sh`. Add a line there only after finding
out why it is harmless.

`sloth-pipeline gate2` runs the script. To run it by hand, copy it to the board
first. Piping it into `sh -s` lets commands that read stdin eat the rest of the
script. `scp` needs an sftp-server, which `sloth-image` does not carry.

```bash
cat ~/yocto/meta-sloth/scripts/board/sloth-target-check/*.sh | ssh root@<board-ip> 'cat > /tmp/sloth-target-check.sh'
ssh root@<board-ip> sh /tmp/sloth-target-check.sh | tee sloth-target-check.txt
```

The output file is gitignored, because it records site details: addresses, host
names and SSIDs.
