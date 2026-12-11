import struct
import zlib
from .media import PAGE
from .slot import SIZE

HEAD = struct.Struct('>4sQ')
CRC = struct.Struct('>I')


def pack(number, packet):
    if len(packet) != SIZE:
        raise ValueError('bad journal payload')
    body = (HEAD.pack(b'WAL1', number) + packet).ljust(PAGE - CRC.size, b'\x00')
    return body + CRC.pack(zlib.crc32(body))


def unpack(data):
    magic, number = HEAD.unpack_from(data)
    if magic != b'WAL1' or CRC.unpack(data[-4:])[0] != zlib.crc32(data[:-4]):
        raise ValueError('journal checksum')
    return number, data[HEAD.size:HEAD.size + SIZE]
