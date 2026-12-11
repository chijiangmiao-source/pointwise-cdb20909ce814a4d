from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from exposure import Station
from exposure.drill import pair, stopped_insert


class CrossStationEditing(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def expect(self, path, rows):
        view = Station(path).snapshot()
        self.assertEqual((view.durations_ms, view.total_ms), (tuple(rows), sum(rows)))

    def test_selection_depends_on_sheet_seen(self):
        for seen, expected in [(False, (10, 7, 40)), (True, (10, 30, 40))]:
            with self.subTest(seen=seen):
                path = self.root / str(seen)
                a, b = pair(path)
                inserted = b.insert(2, 7)
                if seen:
                    a.receive(inserted)
                removed = a.remove(1, 2)
                b.compact()
                b = Station(path / 'B')
                b.receive(removed)
                a.receive(inserted)
                self.expect(path / 'B', expected)
                self.expect(path / 'A', expected)

    def test_equal_durations(self):
        for index, wanted in [(0, [7, 5, 9]), (1, [5, 7, 9])]:
            with self.subTest(index=index):
                path = self.root / str(index)
                a, b = pair(path, [5, 5, 9])
                take = a.remove(index, 1)
                put = b.insert(1, 7)
                a.receive(put)
                b.receive(take)
                self.expect(path / 'A', wanted)
                self.expect(path / 'B', wanted)

    def test_shared_gap(self):
        a, b = pair(self.root, [10, 40])
        x = a.insert(1, 5)
        y = b.insert(1, 6)
        a.receive(y)
        b.receive(x)
        rows = a.snapshot().durations_ms
        self.assertIn(rows, [(10, 5, 6, 40), (10, 6, 5, 40)])
        self.expect(self.root / 'B', rows)

    def test_second_round(self):
        a, b = pair(self.root)
        take = a.remove(1, 2)
        put = b.insert(2, 7)
        a.receive(put)
        b.receive(take)
        self.assertEqual(b.snapshot().durations_ms, (10, 7, 40))
        x = a.remove(1, 1)
        y = b.insert(2, 8)
        for name, late in [('B', x), ('A', y)]:
            path = self.root / name
            station = Station(path)
            station.compact()
            station.receive(late)
            station.receive(late)
            self.expect(path, [10, 8, 40])

    def test_full_reel_one_slot(self):
        a, b = pair(self.root, [1] * 16384)
        take = a.remove(1, 16382)
        put = b.insert(8192, 7)
        self.assertLessEqual(len(take), 128)
        self.assertLessEqual(len(put), 128)
        b.compact()
        b = Station(self.root / 'B')
        a.receive(put)
        b.receive(take)
        for name in ('B', 'A'):
            self.expect(self.root / name, [1, 7, 1])

    def test_late_mail_after_interruption(self):
        for edge, wanted in [('wal.half', [10, 40]), ('wal.durable', [10, 7, 40])]:
            with self.subTest(edge=edge):
                root = self.root / edge
                a, b = pair(root)
                late = a.remove(1, 2)
                del b
                b = stopped_insert(root / 'B', edge)
                b.receive(late)
                b.compact()
                self.expect(root / 'B', wanted)
