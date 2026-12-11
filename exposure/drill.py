import os
from pathlib import Path
import signal
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from .station import Station

BASE = (10, 20, 30, 40)


def pair(root, seed=BASE):
    root = Path(root)
    return tuple(Station.create(root / name, site, seed) for site, name in enumerate(('A', 'B')))


def during_table(path):
    reached, resume = Event(), Event()

    def device(event):
        if event == 'table.half':
            reached.set()
            if not resume.wait(12):
                raise TimeoutError('table was not released')

    b = Station(path, device)
    with ThreadPoolExecutor(max_workers=2) as workers:
        table = workers.submit(b.compact)
        try:
            if not reached.wait(10):
                raise TimeoutError('half page was not reached')
            old = b.snapshot()
            packet = workers.submit(b.insert, 2, 7).result(timeout=10)
            new = b.snapshot()
        finally:
            resume.set()
        table.result(timeout=10)
    return packet, old, new


def stopped_insert(path, edge):
    argv = [sys.executable, '-m', 'exposure.drill', str(path), edge]
    run = subprocess.run(argv, capture_output=True, text=True, timeout=20)
    if run.returncode != -signal.SIGKILL or run.stdout.splitlines() != [edge]:
        raise RuntimeError(f'interruption not observed: {run.returncode} {run.stdout!r} {run.stderr!r}')
    return Station(path)


def child(path, edge):
    def device(event):
        if event == edge:
            print(event, flush=True)
            os.kill(os.getpid(), signal.SIGKILL)
    Station(path, device).insert(2, 7)
    raise RuntimeError('write returned before interruption')


if __name__ == '__main__':
    child(*sys.argv[1:])
