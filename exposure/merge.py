from .form import INSERT
from .view import View


class Projection:
    def __init__(self, original):
        self.rows = list(original)

    def include(self, edit):
        start = edit.position
        if edit.kind == INSERT:
            self.rows[start:start] = [edit.amount]
        else:
            del self.rows[start:start + edit.amount]

    def read(self):
        return View.capture(self.rows)
