"""sloth-pipeline: build, check, archive and deploy Sloth builds.

The command is scripts/sloth-pipeline; how to use it is in scripts/README.md.

The code has three layers.  Each one uses only the layers below it:

  commands/   what can be typed: one file per subcommand, its arguments and the
              order of its steps
  steps/      the way of a build in order, step1_checkout to step8_report
  tools/      one folder per thing outside this program: the archive, the board,
              the container, Git, GitHub, a .swu file

config/ (settings) and common/ (small helpers) are below all of them.

One file does one job.  scripts/README.md, "Changing the code", names the
principles behind this; tests/test_structure.py checks the rules.
"""
