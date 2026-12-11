from .journal import Journal
from .recovery import recover
from .table import Table


class Disk:
    def __init__(self, root, hook):
        self.table = Table(root)
        self.journal = Journal(root)
        self.hook = hook
        self.records = recover(self.table, self.journal)

    def append(self, packet):
        self.journal.append(len(self.records) + 1, packet, self.hook)
        self.records.append(packet)

    def install(self, cut):
        self.table.commit()
        self.journal.trim(cut, self.records[cut:])
