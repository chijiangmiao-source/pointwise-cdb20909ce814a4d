from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from exposure import Station
from exposure.drill import BASE, during_table, pair, stopped_insert


class OrdinaryRecording(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_serial_exchange(self):
        a, b = pair(self.root, [10, 20])
        first = a.insert(1, 7)
        b.receive(first)
        old = b.snapshot()
        second = b.remove(0, 2)
        a.receive(second)
        b.receive(first)
        a.compact()
        self.assertEqual(old.durations_ms, (10, 7, 20))
        self.assertEqual(old.total_ms, 37)
        for name in ('A', 'B'):
            cold = Station(self.root / name)
            self.assertEqual(cold.snapshot().durations_ms, (20,))
            self.assertEqual(cold.snapshot().total_ms, 20)
        self.assertEqual(Station(self.root / 'B').ticket(1), second)

    def test_empty_and_rejected_ranges(self):
        a, _ = pair(self.root, [])
        for args in [(-1, 1), (0, 0), (0, 65536), (1, 10)]:
            with self.assertRaises(ValueError):
                a.insert(*args)
        for args in [(0, 0), (0, 1), (-1, 1)]:
            with self.assertRaises(ValueError):
                a.remove(*args)
        self.assertEqual(a.snapshot().total_ms, 0)
        first = a.insert(0, 65535)
        self.assertEqual(a.ticket(1), first)
        a.remove(0, 1)
        self.assertEqual(a.snapshot().durations_ms, ())

    def test_pending_survives_compaction(self):
        a, b = pair(self.root, [10])
        first = a.insert(1, 20)
        second = a.remove(0, 1)
        b.receive(second)
        b.compact()
        b = Station(self.root / 'B')
        self.assertEqual(b.snapshot().durations_ms, (10,))
        b.receive(first)
        b.receive(second)
        self.assertEqual(b.snapshot().durations_ms, (20,))

    def test_online_readers(self):
        pair(self.root)
        _, old, new = during_table(self.root / 'B')
        self.assertEqual(old.durations_ms, BASE)
        self.assertEqual(new.durations_ms, (10, 20, 7, 30, 40))
        self.assertEqual(Station(self.root / 'B').snapshot(), new)

    def test_local_power_edges_and_subsequent_signature(self):
        for edge, expected in [('wal.half', BASE), ('wal.durable', (10, 20, 7, 30, 40))]:
            with self.subTest(edge=edge):
                root = self.root / edge
                pair(root)
                b = stopped_insert(root / 'B', edge)
                self.assertEqual(b.snapshot().durations_ms, expected)
                b.insert(0, 1)
                b.compact()
                self.assertEqual(Station(root / 'B').snapshot().durations_ms, (1,) + expected)
