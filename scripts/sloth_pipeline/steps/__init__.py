"""The way of a build, from a commit to the board.  The folders are in this order:

  step1_checkout    get the commit from GitHub, with the secrets
  step2_build       build it and keep the outputs
  step3_gate1       check the .swu on this PC
  step4_install     put it on the board and start it
  step5_gate2       check the running board
  step6_gate4       reboot, and check the board again
  step7_rollback    go back to the old build; only if a gate on the board failed
  step8_report      show the result on GitHub

A command runs some of them: `ci` 1, 2, 3 and 8; `cd` 1 and 4 to 8, and after a push
all of them; `build` 2 and 3; `deploy` 4 to 7.
Start with the __init__.py of a folder: __all__ lists its entries, the functions that a
command or another step uses.  What starts with _ is private: a file to its folder, a
name to its file.
"""
