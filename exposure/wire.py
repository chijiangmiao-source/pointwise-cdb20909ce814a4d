from dataclasses import dataclass
from struct import Struct
from .form import INSERT, REMOVE

FIELDS = Struct('>BBQII')


@dataclass(frozen=True)
class Edit:
    site: int
    kind: int
    serial: int
    position: int
    amount: int

    @property
    def key(self):
        return self.site, self.serial

    def encode(self):
        return FIELDS.pack(self.site, self.kind, self.serial, self.position, self.amount)

    @classmethod
    def decode(cls, body):
        edit = cls(*FIELDS.unpack_from(body))
        if edit.site not in (0, 1) or edit.kind not in (INSERT, REMOVE) or not edit.serial:
            raise ValueError('invalid edit header')
        return edit
