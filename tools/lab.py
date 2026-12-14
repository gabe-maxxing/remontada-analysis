"""Build the offline Remontada Lab from public examples without scanning folders."""
import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
EXAMPLES=('lab.html','graph.html','vision.html','twin.html','orchestra.opus','orchestra.kns',
          'orchestra.mid','score.kns','pressure.svg','audio.kaog','para-leo.kaog','compression.json')
GUIDE="""REMONTADA LAB  /  KAOLY .kao
Extract this entire folder and open lab.html in a modern browser.
The audio, pass map, simulations and graph run offline.
The setup, study and source links go to GitHub.

The experiments use match data from StatsBomb Open Data, Wembley 2011.
https://github.com/hudl/open-data
The interactive passing and 3D demonstrations use fictional positions.
The five-shot study describes simulated choices from partial snapshots.
Independent, non-commercial work by Gabriel Van Langenhove.
Editing workflow inspired by Compound (https://compound.mov/).

To reconstruct the separate Para Leo studio mix with the Python package,
run the following commands in this folder with Python 3.10 or later.

python -m pip install https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/v0.7.0/downloads/remontada_kao-0.7.0-py3-none-any.whl
remontada unpack para-leo.kaog --mix --out editor

Open editor/index.html for the vertical cut. Use the MP4 audio by default.
In this edition editor/studio.wav is a direct render of the score. It differs
from the older ZIP's MP3-derived backup. Never layer it over the MP4 audio.

Full instructions and Kaoly source
https://github.com/gabe-maxxing/remontada-analysis/tree/v0.7.0
"""


def contents():
    sources={name:(ROOT/'examples'/name).read_bytes() for name in EXAMPLES}
    sources['statsbomb.png']=(ROOT/'assets/statsbomb.png').read_bytes()
    sources['START.txt']=GUIDE.encode()
    return sources


def build(path):
    files=contents()
    with ZipFile(path,'x') as out:
        for name,value in files.items():
            info=ZipInfo('Remontada-Lab/'+name)
            info.create_system=3
            info.external_attr=0o100644<<16
            out.writestr(info,value,compress_type=ZIP_DEFLATED,compresslevel=9)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    build(parser.parse_args().out)
