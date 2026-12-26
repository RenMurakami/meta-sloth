"""sloth-pipeline: build, check and archive Sloth builds.

The command is scripts/sloth-pipeline; how to use it is in scripts/README.md.

Modules:
  cli         command line (argparse) and dispatch to commands/
  config      settings from the environment, checks before a build
  common      small helpers (errors, sizes, JSON, hashed copy)
  repos       git state of the workspace repositories
  kas         running kas in the build container, and its outputs
  swu         reading a .swu (newc cpio) and the rootfs inside it
  gate1       Gate 1: the board-free checks of a .swu
  board       the board over SSH: commands, installing a .swu, slots, reboot
  gate2       Gate 2: the checks on the running board
  archive     the build archive ($SLOTH_ARCHIVE/<ID>/)
  commands/   one module per subcommand (build, check, deploy, gate2, gate4, rollback, list)
"""
