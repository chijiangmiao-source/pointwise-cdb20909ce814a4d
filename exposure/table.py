import struct
import zlib
from .media import PAGE, write_image
from .publish import publish
from .slot import SIZE

HEAD = struct.Struct('>4sQII')


class Table:
    def __init__(self, root):
        self.path = root / 'table'
        self.staged = root / 'table.build'

    def stage(self, records, hook):
        packed = zlib.compress(b''.join(records))
        header = HEAD.pack(b'TBL1', len(records), len(packed), zlib.crc32(packed))
        image = header + packed
        image += bytes(-len(image) % PAGE)
        with self.staged.open('wb') as stream:
            write_image(stream, image, 'table', hook)

    def commit(self):
        publish(self.staged, self.path)

    def read(self):
        if not self.path.exists():
            return []
        data = self.path.read_bytes()
        magic, count, length, checksum = HEAD.unpack_from(data)
        packed = data[HEAD.size:HEAD.size + length]
        if magic != b'TBL1' or len(packed) != length or zlib.crc32(packed) != checksum:
            raise ValueError('table checksum')
        raw = zlib.decompress(packed)
        if len(raw) != count * SIZE:
            raise ValueError('table length')
        return [raw[i:i + SIZE] for i in range(0, len(raw), SIZE)]
