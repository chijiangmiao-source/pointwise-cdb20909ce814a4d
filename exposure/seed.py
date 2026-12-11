import struct
import zlib
from .form import check_duration

HEAD = struct.Struct('>4sBI')
CRC = struct.Struct('>I')


def encode(site, durations):
    if site not in (0, 1):
        raise ValueError('invalid recorder')
    rows = tuple(durations)
    for value in rows:
        check_duration(value)
    data = HEAD.pack(b'EXP1', site, len(rows)) + struct.pack(f'>{len(rows)}H', *rows)
    return data + CRC.pack(zlib.crc32(data))


def decode(data):
    magic, site, count = HEAD.unpack_from(data)
    if magic != b'EXP1' or site not in (0, 1) or len(data) != HEAD.size + 2 * count + CRC.size:
        raise ValueError('invalid exposure reel')
    if zlib.crc32(data[:-4]) != CRC.unpack(data[-4:])[0]:
        raise ValueError('reel checksum')
    return site, struct.unpack_from(f'>{count}H', data, HEAD.size)
