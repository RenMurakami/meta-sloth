"""The commands: one file each, and COMMANDS, their list.

Each file has the name of its command: check.py holds check_command.  _define_command.py
says what a command is.  A command only says which steps run, and in which order.

To add a command: a new file here, and its function in COMMANDS.
"""

from .build import build_command
from .cd import cd_command
from .check import check_command
from .ci import ci_command
from .deploy import deploy_command
from .gate2 import gate2_command
from .gate4 import gate4_command
from .hook import hook_command
from .list import list_command
from .report import report_command
from .rollback import rollback_command

# In the order of `sloth-pipeline --help`.
COMMANDS = (
    build_command,
    ci_command,
    cd_command,
    report_command,
    hook_command,
    check_command,
    deploy_command,
    gate2_command,
    gate4_command,
    rollback_command,
    list_command,
)
