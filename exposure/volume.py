from pathlib import Path
from . import seed
from .publish import replace_bytes


class Volume:
    def __init__(self, directory):
        self.root = Path(directory)
        self.site, self.original = seed.decode((self.root / 'reel').read_bytes())

    @staticmethod
    def create(directory, site, durations):
        image = seed.encode(site, durations)
        root = Path(directory)
        root.mkdir(parents=True, exist_ok=True)
        if any(root.iterdir()):
            raise FileExistsError(root)
        replace_bytes(root / 'journal', b'')
        replace_bytes(root / 'reel', image)
