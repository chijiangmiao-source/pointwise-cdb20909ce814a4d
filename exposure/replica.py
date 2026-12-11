from . import slot
from .inbox import Inbox
from .merge import Projection
from .outbox import Outbox
from .wire import Edit


class Replica:
    def __init__(self, site, original):
        self.projection = Projection(original)
        self.inbox = Inbox()
        self.outbox = Outbox(site)
        self.raw = {}

    def inspect(self, packet):
        edit = Edit.decode(slot.receive(packet))
        old = self.raw.get(edit.key)
        if old is not None and old != packet:
            raise ValueError('conflicting receipt')
        return edit, old is None

    def record(self, edit, packet):
        self.raw[edit.key] = packet
        self.outbox.retain(edit, packet)
        self.inbox.deliver(edit, self.projection.include)

    def restore(self, records):
        for packet in records:
            edit, fresh = self.inspect(packet)
            if fresh:
                self.record(edit, packet)
