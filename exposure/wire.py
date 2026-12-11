from dataclasses import dataclass
from dataclasses import replace
from struct import Struct

from .form import INSERT, REMOVE, check_duration

# The first 18 bytes keep the original radio header layout.  The semantic
# block follows it so that ordinary headers and the one-slot framing remain
# compatible with the journal/table layers.
FIELDS = Struct('>BBQII')
HEADER_SIZE = FIELDS.size
SEMANTIC_VERSION = 2
SEMANTIC_MARKER = bytes((SEMANTIC_VERSION,))

# Reference forms:
#   ('B', index)                 -- one immutable reel segment
#   ('E', site, serial)          -- one segment created by an insert edit
#
# Selection tokens form the exact ordered span chosen by a removal:
#   ('range', start, count)      -- consecutive reel indices
#   ('ref', reference)           -- one inserted/reel segment


def base_ref(index):
    return ('B', index)


def edit_ref(site, serial):
    return ('E', site, serial)


def encode_uvar(value):
    if type(value) is not int or value < 0:
        raise ValueError('invalid unsigned variable integer')
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        if value:
            out.append(byte | 0x80)
        else:
            out.append(byte)
            return bytes(out)


def decode_uvar(data, position):
    value = 0
    shift = 0
    while True:
        if position >= len(data) or shift >= 64:
            raise ValueError('truncated radio variable integer')
        byte = data[position]
        position += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, position
        shift += 7


def encode_ref(ref):
    if ref[0] == 'B':
        return b'\x00' + encode_uvar(ref[1])
    if ref[0] == 'E':
        _, site, serial = ref
        if site not in (0, 1):
            raise ValueError('invalid segment site')
        return b'\x01' + bytes((site,)) + encode_uvar(serial)
    raise ValueError('invalid segment reference')


def decode_ref(data, position):
    tag = data[position]
    position += 1
    if tag == 0x00:
        index, position = decode_uvar(data, position)
        return ('B', index), position
    if tag == 0x01:
        site = data[position]
        position += 1
        serial, position = decode_uvar(data, position)
        if site not in (0, 1) or not serial:
            raise ValueError('invalid inserted segment reference')
        return ('E', site, serial), position
    raise ValueError('invalid segment reference tag')


def encode_descriptor(edit):
    if edit.kind == INSERT:
        if edit.clock is None:
            raise ValueError('insert lacks ordering clock')
        out = bytearray(encode_uvar(edit.clock))
        if edit.parent is None:
            out.append(0)
        else:
            out.append(1)
            out.extend(encode_ref(edit.parent))
        return bytes(out)

    if edit.kind == REMOVE:
        out = bytearray(encode_uvar(len(edit.selection)))
        for token in edit.selection:
            if token[0] == 'range':
                _, start, count = token
                if count <= 0:
                    raise ValueError('invalid selection range')
                out.append(0x10)
                out.extend(encode_uvar(start))
                out.extend(encode_uvar(count))
            elif token[0] == 'ref':
                out.append(0x11)
                out.extend(encode_ref(token[1]))
            else:
                raise ValueError('invalid selection token')
        return bytes(out)

    raise ValueError('unknown edit kind')


def decode_descriptor(kind, data):
    position = 0
    if kind == INSERT:
        clock, position = decode_uvar(data, position)
        flag = data[position]
        position += 1
        parent = None
        if flag == 1:
            parent, position = decode_ref(data, position)
        elif flag != 0:
            raise ValueError('invalid insert parent flag')
        if position != len(data):
            raise ValueError('trailing insert descriptor bytes')
        return {'clock': clock, 'parent': parent}

    count, position = decode_uvar(data, position)
    selection = []
    for _ in range(count):
        tag = data[position]
        position += 1
        if tag == 0x10:
            start, position = decode_uvar(data, position)
            length, position = decode_uvar(data, position)
            if length <= 0:
                raise ValueError('invalid selection range')
            selection.append(('range', start, length))
        elif tag == 0x11:
            ref, position = decode_ref(data, position)
            selection.append(('ref', ref))
        else:
            raise ValueError('invalid selection token tag')
    if position != len(data):
        raise ValueError('trailing removal descriptor bytes')
    return {'selection': tuple(selection)}


@dataclass(frozen=True)
class Edit:
    site: int
    kind: int
    serial: int
    position: int
    amount: int
    parent: object = None
    clock: int | None = None
    selection: tuple = ()

    @property
    def key(self):
        return self.site, self.serial

    @property
    def node_id(self):
        return ('E', self.site, self.serial)

    def has_semantic_block(self):
        return self.clock is not None or bool(self.selection)

    def encode(self):
        header = FIELDS.pack(
            self.site, self.kind, self.serial, self.position, self.amount
        )
        if not self.has_semantic_block():
            return header

        descriptor = encode_descriptor(self)
        block = SEMANTIC_MARKER + encode_uvar(len(descriptor)) + descriptor
        body = header + block
        # slot.send also enforces this, but keeping the check here gives the
        # exact protocol error before a packet is framed.
        if len(body) > 128 - 4:
            raise ValueError('radio slot overflow')
        return body

    @classmethod
    def decode(cls, body):
        if type(body) is not bytes or len(body) < HEADER_SIZE:
            raise ValueError('invalid edit body')
        site, kind, serial, position, amount = FIELDS.unpack_from(body)
        edit = cls(site, kind, serial, position, amount)

        if site not in (0, 1) or kind not in (INSERT, REMOVE) or not serial:
            raise ValueError('invalid edit header')
        if type(position) is not int or position < 0:
            raise ValueError('invalid edit position')
        if kind == INSERT:
            check_duration(amount)
        elif amount < 1:
            raise ValueError('invalid removal count')

        if len(body) >= HEADER_SIZE + 1 and body[HEADER_SIZE] == SEMANTIC_VERSION:
            position_in_body = HEADER_SIZE + 1
            descriptor_length, position_in_body = decode_uvar(
                body, position_in_body
            )
            descriptor_end = position_in_body + descriptor_length
            if descriptor_end > len(body):
                raise ValueError('truncated edit descriptor')
            descriptor = body[position_in_body:descriptor_end]
            parameters = decode_descriptor(kind, descriptor)
            edit = replace(edit, **parameters)

            if kind == REMOVE:
                selected_count = 0
                for token in edit.selection:
                    if token[0] == 'range':
                        selected_count += token[2]
                    else:
                        selected_count += 1
                if selected_count != edit.amount:
                    raise ValueError('selection does not match removal count')

        return edit
