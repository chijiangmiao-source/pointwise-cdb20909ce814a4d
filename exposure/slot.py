import struct
import zlib

SIZE = 128
CHECK = struct.Struct('>I')


def send(body):
    if len(body) > SIZE - CHECK.size:
        raise ValueError('radio slot overflow')
    padded = body.ljust(SIZE - CHECK.size, b'\x00')
    return padded + CHECK.pack(zlib.crc32(padded))


def receive(packet):
    if type(packet) is not bytes or len(packet) != SIZE:
        raise ValueError('invalid radio slot')
    body = packet[:-CHECK.size]
    if CHECK.unpack_from(packet, len(body))[0] != zlib.crc32(body):
        raise ValueError('radio checksum')
    return body
