# Kaoly · the language behind Remontada

[![Built in Kaoly](assets/kaoly.svg)](README.md)

[Home](README.md) · [Source](src/remontada/) · [Python library](LIBRARY.md) · [Tracking benchmark](benchmark/README.md)

Gabriel Van Langenhove created **Kaoly**. A `.kao` file can describe how to follow a pass, draw its path and turn its destination into a note.

**Want to try Kaoly in your own project?** [Tell Gabriel what you’d build](https://github.com/gabe-maxxing/remontada-analysis/issues/new?title=I%27d%20like%20to%20try%20Kaoly&body=I%27d%20use%20Kaoly%20for%20). One sentence is enough. The compiler is private. You can already run the football examples using the Python builds included here.

## Read your first program

Here is how the [ID ranking](src/remontada/identity.kao) reads the [sample tracking report](examples/tracks.json) and prints the first entry.

```kao
from remontada import rank_ids
import json
from pathlib import Path
let report = json.loads(Path('examples/tracks.json').read_text())
let result = rank_ids(report)
show(result['tracks'][0])
```

`let` binds a name. `show` prints a value. Imports, function calls and indexing work as in Python, so the same program can use the standard library, NumPy and Pillow. Open [the pitch map](map.kao) beside [its generated Python](generated/map.py) to see how `define` becomes `def`.

To try the same ranking from the repository root, use a Python 3.10+ virtual environment.

```sh
python -m pip install .
remontada rank examples/tracks.json --out my-ranking.json
python -c "import json; print(json.load(open('my-ranking.json'))['tracks'][0])"
```

The example works offline once installed. Compare the output with [the saved ranking](examples/ranking.json). An ID belongs to one track and a player can have several. The [English preprint](paper/identity.pdf) explains how to evaluate proposed links.

## Review one handover in Kaoly

The [review module](src/remontada/review.kao) uses the same ranking to produce a self-contained HTML page. Run this after the first example, then open `my-review.html` and choose **Start review**.

```kao
from remontada import review_html
let page = review_html(report)
with Path('my-review.html').open('x', encoding='utf-8') as output:
    output.write(page)
```

The [audit](benchmark/audit.kao) shows how the review cutoff was chosen. The [tests](tests/test_review.kao) show which labels the library accepts.

## From a frame to an ID decision

[vision.kao](src/remontada/vision.kao) extracts optional shirt and camera evidence. [selection.kao](src/remontada/selection.kao) weights observations, ranks identities and selects links. [verification.kao](src/remontada/verification.kao) checks mutual matches with longer motion fits. [feedback.kao](src/remontada/feedback.kao) learns a local review order from your labels. The [benchmark suite](benchmark/suite.kao) keeps the real-label replays and simulated crossings separate.

For a media example, [compound.kao](tools/compound.kao) prepares the vertical input master for the [finishing prompt](examples/compound/prompt.txt).

## Follow one pass through the code

| Question | Kaoly source | What to look for |
| --- | --- | --- |
| Who receives the ball? | [Match analysis](barca.kao) | How recorded actions are grouped into attacks. |
| What does it sound like? | [Score](src/remontada/score.kao) | How the destination sets pitch and stereo position, and the receiver selects a voice. |
| Where does the mark go? | [Artwork](src/remontada/tribute.kao) · [Scene](src/remontada/scene.kao) | How one drawing becomes an SVG and a PNG. |
| How do the notes and pictures line up? | [Media](src/remontada/media.kao) | How FFmpeg combines a sequence of images with a soundtrack. |

[Listen to Para Leo](https://para-leo-remontada.lithenoodle8.chatgpt.site) to hear all 97 passes. The [score tests](tests/test_score.kao) check pitch, stereo panning and the rendered files. With the optional [Wembley data](WEMBLEY.md), they also check the pass count and the break at half-time. Run the generated test suite from a checkout.

```sh
python -m unittest discover -s tests -v
```

Editing workflow inspired by [Compound](https://compound.mov/).

## Source inventory

<!-- kaoly:begin -->

| Subsystem | Files | Nonblank lines | Bytes | Relative size |
| :--- | ---: | ---: | ---: | :--- |
| [Library and CLI](src/remontada/) | 37 | 4,888 | 241,920 | ████████████ |
| [Match analysis and exports](./) | 9 | 673 | 32,783 | ██ |
| [Tracking benchmark](benchmark/) | 35 | 3,227 | 168,781 | ████████ |
| [Tests](tests/) | 32 | 2,960 | 155,028 | ███████ |
| [Project tools](tools/) | 4 | 360 | 18,253 | █ |
| [Research paper](paper/) | 1 | 237 | 15,166 | █ |
| **Total** | **118** | **12,345** | **631,931** | |

<!-- kaoly:end -->

The bars compare nonblank lines with the largest subsystem, rounded to the nearest block. A nonblank line contains at least one non-whitespace character. This includes comments and docstrings. Bytes count the full UTF-8 files on disk, including blank lines and line endings.

The [inventory script](tools/kaoly_stats.kao) counts regular `.kao` files directly in the repository root, `src/remontada`, `benchmark`, `tests`, `paper` and `tools`. It reads Git’s tracked files and untracked files outside ignore rules, so contributors can check a change before committing. It skips hidden files and symlinks. Generated Python, datasets, images and other languages are outside these totals.

GitHub’s [Linguist language registry](https://github.com/github-linguist/linguist/blob/main/lib/linguist/languages.yml) does not currently recognise Kaoly. The badge and table give a local count of Kaoly source independent of the GitHub language bar. [Repository attributes](.gitattributes) mark the Python builds and bundled inspector as generated, and exclude the HTML presentation templates from the bar. GitHub may omit the bar until Kaoly is supported. The .kao files keep their own extension without an alias to another language.

### Refresh the badge and table

Run the [compiled inventory script](tools/kaoly_stats.py) in a Git checkout. It needs only Git and the Python standard library. The badge is a local SVG with no remote counter.

```sh
python tools/kaoly_stats.py
```

If you have the compiler, edit `.kao` first and compile to a new path. Compare the result with the checked-in Python before replacing it.

```sh
kaoly build tools/kaoly_stats.kao -o /tmp/kaoly-stats.py
diff -u tools/kaoly_stats.py /tmp/kaoly-stats.py
```
