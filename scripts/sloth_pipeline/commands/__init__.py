"""The commands: one file each, and COMMANDS, their list.

Each file has the name of its function, and define_command.py says what a command
is.  A command only says which steps run, and in which order.

To add a command: a new file here, and its function in COMMANDS.
"""

from .build_command import build_command
from .cd_command import cd_command
from .check_command import check_command
from .ci_command import ci_command
from .deploy_command import deploy_command
from .gate2_command import gate2_command
from .gate4_command import gate4_command
from .hook_command import hook_command
from .list_command import list_command
from .report_command import report_command
from .rollback_command import rollback_command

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
