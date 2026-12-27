"""What makes a function a command of sloth-pipeline."""


def define_command(name, help_line, arguments=None):
    """Put @define_command(...) above a function to make it a command.

    name: what is typed after sloth-pipeline; help_line: its line in `--help`;
    arguments: a function that adds its arguments to an argparse parser.

    The function gets the parsed arguments and returns the exit status.
    """
    def add_properties(function):
        function.command_name, function.help_line = name, help_line
        function.add_arguments = arguments or (lambda parser: None)
        return function
    return add_properties
