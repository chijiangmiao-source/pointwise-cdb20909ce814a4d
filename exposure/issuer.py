from . import slot
from .form import INSERT, validate
from .wire import Edit


def issue(site, replica, kind, position, amount):
    projection = replica.projection
    validate(projection.row_count, kind, position, amount)
    serial = replica.outbox.next_number

    if kind == INSERT:
        parent, clock = projection.insertion_plan(position)
        edit = Edit(
            site, kind, serial, position, amount,
            parent=parent, clock=clock,
        )
    else:
        selection = projection.removal_plan(position, amount)
        edit = Edit(
            site, kind, serial, position, amount,
            selection=selection,
        )

    return slot.send(edit.encode())
