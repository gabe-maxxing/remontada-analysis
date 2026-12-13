"""Build the public inspector from the same package used for local reviews."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / 'examples'
sys.path.insert(0,str(ROOT / 'src'))
from remontada import rank_ids
from remontada.review import _prepare, _render


def build():
    source = json.loads((EXAMPLES / 'tracks.json').read_text(encoding='utf-8'))
    scores = json.loads((EXAMPLES / 'ranking.json').read_text(encoding='utf-8'))
    data = _prepare(source)
    if scores!=rank_ids(source):
        raise ValueError('Rebuild examples/ranking.json with the current model first')
    output = EXAMPLES / 'ids.html'
    output.write_text(_render(data,sample=True),encoding='utf-8')
    return output


if __name__ == '__main__':
    print(build())
