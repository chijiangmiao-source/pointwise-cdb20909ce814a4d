class Outbox:
    def __init__(self, site):
        self.site = site
        self.issued = {}

    @property
    def next_number(self):
        return max(self.issued, default=0) + 1

    def retain(self, edit, packet):
        if edit.site == self.site:
            self.issued[edit.serial] = packet

    def ticket(self, serial):
        try:
            return self.issued[serial]
        except KeyError as exc:
            raise ValueError('no such local receipt') from exc
