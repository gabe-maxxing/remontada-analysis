"""Download the match files for local use and verify their contents."""
import hashlib
from pathlib import Path
from urllib.request import urlopen

checksums = {
    'events/69299': '7327071d1ddfe7b3c863d70cf8cf0aca46e124a7e9da0c298f4f82993a113ac9',
    'events/18236': '46cb026b71cf211098e05f731593f0da9af85cdd012d44990c50e4412763379a',
    'lineups/69299': '03cce16eb09f0044d31d55e155f36232bec72e3ffbebd30063cbd3c862399783',
    'lineups/18236': 'd4c024282c54cfaa5c1935b4cd1f24ff432d8d8e310c3596b0cf46b3a85b60d0'
}
base = 'https://raw.githubusercontent.com/hudl/open-data/master/data/'
for key, expected in checksums.items():
    path = Path('data') / (key + '.json')
    if path.exists():
        content = path.read_bytes()
    else:
        with urlopen(base + key + '.json',timeout=40) as response:
            content = response.read()
    if hashlib.sha256(content).hexdigest() != expected:
        raise ValueError(f'Controleer de bron en versie van {key} voor gebruik')
    if not path.exists():
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(content)
    print(f'Geverifieerd • {path}')
