"""What makes a function a check of Gate 1."""


def define_check(title, reads=(), exists=()):
    """Put @define_check(...) above a function to make it a check.

    title: its name in the report.  reads, exists: lists of the rootfs files it
    needs, without the leading "/": reads with their content, exists only to know
    that they are there.

    The function gets an Image and returns (result, detail), or None if there is
    nothing to say.  It only judges: load_image_data() has read everything before.
    """
    def add_properties(function):
        function.title, function.reads, function.exists = title, reads, exists
        return function
    return add_properties
