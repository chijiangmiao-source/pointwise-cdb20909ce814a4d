import os

PAGE = 4096


def flush(stream):
    stream.flush()
    os.fsync(stream.fileno())


def write_image(stream, data, kind, hook):
    if len(data) < PAGE:
        raise ValueError('short device page')
    stream.write(data[:PAGE // 2])
    flush(stream)
    hook(kind + '.half')
    stream.write(data[PAGE // 2:])
    flush(stream)
    hook(kind + '.durable')
