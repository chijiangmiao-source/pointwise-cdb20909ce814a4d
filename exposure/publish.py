import os


def sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(staged, final):
    os.replace(staged, final)
    sync_directory(final.parent)


def replace_bytes(final, data):
    staged = final.with_suffix('.next')
    with staged.open('wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    publish(staged, final)
