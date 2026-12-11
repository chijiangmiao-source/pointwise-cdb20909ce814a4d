from . import slot
from .form import validate
from .wire import Edit


def issue(site, replica, kind, position, amount):
    validate(len(replica.projection.rows), kind, position, amount)
    serial = replica.outbox.next_number
    return slot.send(Edit(site, kind, serial, position, amount).encode())
