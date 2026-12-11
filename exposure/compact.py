from threading import Lock


class Compactor:
    def __init__(self, disk, state_lock):
        self.disk = disk
        self.state_lock = state_lock
        self.writer = Lock()

    def run(self):
        with self.writer:
            with self.state_lock:
                records = tuple(self.disk.records)
            self.disk.table.stage(records, self.disk.hook)
            with self.state_lock:
                self.disk.install(len(records))
