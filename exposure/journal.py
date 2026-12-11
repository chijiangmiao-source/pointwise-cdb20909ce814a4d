from . import page
from .media import PAGE, flush, write_image
from .publish import publish


class Journal:
    def __init__(self, root):
        self.path = root / 'journal'

    def scan(self):
        with self.path.open('r+b') as stream:
            while True:
                start = stream.tell()
                data = stream.read(PAGE)
                if not data:
                    return
                if len(data) < PAGE:
                    stream.truncate(start)
                    flush(stream)
                    return
                yield page.unpack(data)

    def append(self, number, packet, hook):
        with self.path.open('ab') as stream:
            write_image(stream, page.pack(number, packet), 'wal', hook)

    def trim(self, cut, tail):
        staged = self.path.with_suffix('.trim')
        with staged.open('wb') as stream:
            for number, packet in enumerate(tail, cut + 1):
                stream.write(page.pack(number, packet))
            flush(stream)
        publish(staged, self.path)
