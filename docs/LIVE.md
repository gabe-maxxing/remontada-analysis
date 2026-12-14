# Watch a local tracking run

[Kaoly tracker](../trace.kao) · [Snapshot writer](../src/remontada/live.kao) · [Browser view](../src/remontada/live.template.html) · [Tests](../tests/test_live.kao)

The monitor shows the most recently projected frame while the tracker processes a local clip. It plots visible foot points with temporary IDs and possible ball centres in camera coordinates. It also shows the current shot, source frame rate, clip time and age of the last update.

## Two terminals, one local directory

Install the [tracking dependencies](../README.md#track-your-own-clip) first. Use a fresh working folder, an existing local clip you can process and a new output directory for each run. Substitute your own paths.

```sh
CLIP=/path/to/clip.mp4 FRAMES=1500 python /path/to/remontada-analysis/generated/trace.py --live-dir live
```

The tracker creates `live` itself and refuses an existing directory, even an empty one. Once `live/index.html` appears, start a second terminal in the same working folder.

```sh
python -m http.server 8765 --bind 127.0.0.1 --directory live
```

Open [the local monitor](http://127.0.0.1:8765/) on that computer. The page requests the latest frame about twice a second. Pause freezes the display while the tracker keeps working. Resume jumps to the latest snapshot. After four seconds without an update the monitor labels the last frame as stale. A slow detector, a paused writer and a finished clip can all look the same. Stop the local server with Ctrl+C when finished.

**Privacy.** Serve only this dedicated folder on loopback. Keep the server private. Anyone with access to it can see the snapshot. The projected JSON omits source frames, file paths, names, credentials, team estimates and shirt embeddings. The full report and `review.mp4` remain outside the monitor folder.

## Save the report in a packet

The default tracker writes `tracks.json`. Use `--packet` to store the same JSON bytes in a single [KAOG packet](../src/remontada/graph.kao) called `tracks.kaog`. Both output modes also write `review.mp4`. Start in a fresh working folder to avoid overwriting the review video. Existing packets are refused.

```sh
CLIP=/path/to/clip.mp4 FRAMES=1500 python /path/to/remontada-analysis/generated/trace.py --packet --live-dir live --enrich
```

The three switches are independent. Omit `--live-dir live` for a batch run or `--enrich` to skip extra visual evidence. KAOG accepts up to 128 MiB of uncompressed data. Use the default JSON output for larger reports. To verify and recover the original JSON with the Python package installed, choose a new destination folder.

```python
from remontada.graph import Packet

Packet.open("tracks.kaog").extract("recovered")
```

This writes `recovered/tracks.json`. The packet carries the full report and provides no encryption. Keep it out of the served directory.

## Use the writer from Python

```python
from remontada.live import write_live

frame = dict(frame=90, shot=1, people=[dict(id="1.8", xy=[260, 182])],
             ball_candidates=[[300, 180, 310, 190]])
report = dict(width=960, height=540, fps=30, frames=[frame])
write_live("my-monitor", report)
```

Call the same function from the same process with each new frame. The writer projects only the last entry in `frames` and derives clip seconds from the frame number and source frame rate. A fresh directory receives `index.html` and `status.json`. The latter is published atomically on a local filesystem supporting hard links and replacement. Any pre-existing unrelated file, changed snapshot or new process must use a fresh directory. This prevents accidental overwrites of earlier sessions. It does not provide an authenticated server or retain a frame history.

Point coordinates belong to the image. Ball candidates may be false positives. A tracker ID represents a local track within a shot. The viewer performs no identity matching and cannot establish the real-world identity of a player.

Editing workflow inspired by [Compound](https://compound.mov/).
