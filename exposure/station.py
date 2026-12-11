from threading import RLock
from .compact import Compactor
from .disk import Disk
from .form import INSERT, REMOVE
from .issuer import issue
from .replica import Replica
from .volume import Volume


class Station:
    def __init__(self, directory, hook=None):
        volume = Volume(directory)
        self.site = volume.site
        self.lock = RLock()
        self.disk = Disk(volume.root, hook or (lambda event: None))
        self.replica = Replica(self.site, volume.original)
        self.replica.restore(self.disk.records)
        self.compactor = Compactor(self.disk, self.lock)

    @classmethod
    def create(cls, directory, site, durations):
        Volume.create(directory, site, durations)
        return cls(directory)

    def _sign(self, kind, position, amount):
        with self.lock:
            packet = issue(self.site, self.replica, kind, position, amount)
            self.receive(packet)
            return packet

    def insert(self, position, ms):
        return self._sign(INSERT, position, ms)

    def remove(self, start, count):
        return self._sign(REMOVE, start, count)

    def receive(self, packet):
        with self.lock:
            edit, fresh = self.replica.inspect(packet)
            if fresh:
                self.disk.append(packet)
                self.replica.record(edit, packet)

    def ticket(self, serial):
        with self.lock:
            return self.replica.outbox.ticket(serial)

    def snapshot(self):
        with self.lock:
            return self.replica.projection.read()

    def compact(self):
        self.compactor.run()
