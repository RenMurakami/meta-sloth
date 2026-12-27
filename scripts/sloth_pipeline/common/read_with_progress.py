"""Reading a file that is too big for the memory, to send it somewhere."""

from sloth_pipeline.common.bytes_to_readable import bytes_to_readable


def read_with_progress(path, messages):
    """The file in blocks.  Says about that many times how much of it has been sent."""
    size, sent, shown = path.stat().st_size, 0, 0
    with open(path, "rb") as f:
        while block := f.read(4 << 20):
            yield block
            sent += len(block)
            if sent * messages // size > shown:
                shown = sent * messages // size
                print(f"  sent {bytes_to_readable(sent)} of {bytes_to_readable(size)}")
