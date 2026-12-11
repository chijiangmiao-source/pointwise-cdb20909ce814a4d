class Inbox:
    def __init__(self):
        self.received = [0, 0]
        self.waiting = [{}, {}]

    def deliver(self, edit, include):
        site = edit.site
        if edit.serial <= self.received[site]:
            return
        queue = self.waiting[site]
        queue[edit.serial] = edit
        number = self.received[site] + 1
        while number in queue:
            include(queue[number])
            del queue[number]
            self.received[site] = number
            number += 1
