import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from .drill import BASE, during_table, pair, stopped_insert
from .station import Station


def display(label, view):
    print(f'{label} {list(view.durations_ms)} {view.total_ms} ms')


def matches(view, rows):
    return view.durations_ms == tuple(rows) and view.total_ms == sum(rows)


def run(root):
    a, b = pair(root / 'edit')
    a_path, b_path = root / 'edit/A', root / 'edit/B'
    withdrawal = a.remove(1, 2)
    del b
    insertion, old, new = during_table(b_path)
    display('整理中旧点', old)
    display('签收后新点', new)
    print(f'撤件 {len(withdrawal)} B，补件 {len(insertion)} B')
    b = Station(b_path)
    b.receive(withdrawal)
    a.receive(insertion)
    del a, b
    av, bv = Station(a_path).snapshot(), Station(b_path).snapshot()
    display('甲机合单重开', av)
    display('乙机合单重开', bv)
    wanted = (10, 7, 40)
    good = all((matches(old, BASE), matches(new, (10, 20, 7, 30, 40)), matches(av, wanted), matches(bv, wanted), len(withdrawal) <= 128, len(insertion) <= 128))
    for edge, local, merged in [('wal.half', BASE, (10, 40)), ('wal.durable', (10, 20, 7, 30, 40), wanted)]:
        folder = root / edge
        sender, peer = pair(folder)
        delayed = sender.remove(1, 2)
        del peer
        peer = stopped_insert(folder / 'B', edge)
        before = peer.snapshot()
        display(edge + ' 接班', before)
        peer.receive(delayed)
        peer.compact()
        del peer
        after = Station(folder / 'B').snapshot()
        display(edge + ' 收迟件再开', after)
        good = matches(before, local) and matches(after, merged) and good
    if bv.durations_ms == (10, 30, 40) and bv.total_ms == 80:
        print('EXPOSURE_WRONG_SELECTION')
    return good


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    with TemporaryDirectory() as root:
        good = run(Path(root))
    return int(args.check and not good)


if __name__ == '__main__':
    raise SystemExit(main())
