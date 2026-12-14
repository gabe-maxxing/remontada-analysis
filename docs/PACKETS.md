# A smaller handoff in Kaoly

[Download the packet](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/para-leo.kaog) · [Audio only](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/audio.kaog) · [Lab](LAB.md) · [Measurements](../examples/compression.json) · [Implementation](../src/remontada/graph.kao)

A **.kaog** packet contains files and a directed acyclic graph of their dependencies. An editor can request the complete project. A sound engineer can request just the mix, which brings the score and credit along. After a wording change, both can keep the video they already have. The sender decides which files may travel together. The library produces bytes locally and leaves transport to you.

## Play the audio and inspect the graph

From a repository checkout, with Python 3.10+ and a fresh destination, run these commands.

```sh
python -m pip install .
mkdir delivery
remontada graph examples/para-leo.kaog --out delivery/graph.html
remontada route examples/para-leo.kaog --target audio.json --out delivery/small.kaog
remontada unpack delivery/small.kaog --out delivery/music --mix
remontada unpack examples/para-leo.kaog --out delivery/editor --mix
```

Open `delivery/graph.html` to see which files travel together. Play `delivery/music/studio.wav` for the 20.5-second mix. Open `delivery/editor/index.html` for the vertical cut and copyable edit instructions. The WAV is optional. The MP4 already carries its own audio. The project still awaits its final edit in Compound.

## Connect tracking, analysis and review

```sh
remontada pack examples/tracks.json --out delivery/input.kaog
remontada select delivery/input.kaog --hybrid --fast --out delivery/selection.kaog
remontada review delivery/input.kaog --out delivery/inspect.html
```

Commands reading a report expect a single JSON file in a complete packet. A multi-file packet can be unpacked first. The tracker can [write a packet directly](LIVE.md). The [prepared selector](PREPARED.md) reuses the computed features for each clip.

## Send only what changed

Use a fresh folder. Build the first graph, then keep the same dependencies as you update one file. This example uses a sample status note and leaves the original instructions untouched.

```sh
cd delivery
printf '%s\n' '{"note.txt":["tracks.json"]}' > edges.json
printf 'Version one\n' > note.txt
remontada pack ../examples/tracks.json note.txt --needs edges.json --out first.kaog
printf 'Version two\n' > note.txt
remontada pack ../examples/tracks.json note.txt --needs edges.json --out next.kaog
remontada route next.kaog --target note.txt --base first.kaog --out delta.kaog
remontada unpack delta.kaog --base first.kaog --out received
cmp note.txt received/note.txt
cmp ../examples/tracks.json received/tracks.json
cd ..
```

The receiver needs the referenced blocks from the agreed base. A missing or corrupt block stops extraction. You can also use `pack --base` to create the delta directly. A sender should inspect the route before sharing it because a requested file brings **all its upstream inputs**. Keep restricted video, event data and individual labels local.

## What shrank

| Example | Input bytes | Sent bytes | Saved | What comes back |
| --- | ---: | ---: | ---: | --- |
| Tracking report | 114,335 | 16,612 | 85.47% | Identical JSON bytes |
| Hybrid selection | 128,842 | 22,788 | 82.31% | Identical JSON bytes |
| Model | 114,971 | 37,695 | 67.21% | Identical JSON bytes |
| Evaluation | 36,099 | 4,131 | 88.56% | Identical JSON bytes |
| Vertical MP4 | 3,218,885 | 2,368,382 | 26.42% | Re-encoded picture, identical audio packets |
| Album MP4 | 2,916,554 | 2,478,228 | 15.03% | Re-encoded picture, identical audio packets |
| Music route | 5,904,044 | 1,656 | 99.97% | Score, credit and mix settings for synthesis |
| Editing kit | 9,330,539 | 2,891,957 | 69.01% | Smaller video, synthesizable music and original editing materials |
| Changed prompt | 2,891,982 | 1,666 | 99.94% | Complete revised content with the previous kit on hand |

The kit comparison measures **two delivery choices**. The [original ZIP](../downloads/Para-Leo-Compound.zip) includes a backup WAV derived from MP3. The packet replaces that backup with a recipe for a direct studio render and uses the smaller MP4. Both keep the instructions, cue sheet, brief, preview and local player unchanged. The prompt benchmark appends one line. The saving depends on the receiver already holding the previous package. Even a small insertion at the start of a large file can move every chunk boundary. For a single evaluation file plain zlib took just 3,958 bytes, less than the graph packet.

### Picture and sound

`remontada compact input.mp4 --out preview.mp4` uses FFmpeg and ffprobe. It tests a local H.264 YUV420p encode at CRF 22 with the slow still-image preset. It checks the stream properties, video presentation times and audio packet hashes. Mean luma SSIM must reach 0.99 and every frame must reach 0.96. For our vertical export the values were 0.99508 and 0.99351. SSIM measures similarity and cannot guarantee a particular percentage of perceived quality. On a failed check or no size saving, the command copies the original. Keep your original master.

[**.kns**](../src/remontada/scorepack.kao) encodes note events for this synthesizer. It stores a dictionary of recipients and voices, delta times in microseconds, pitch, velocity and pan in one bounded zlib stream. The 97 notes take 1,159 bytes. Rendering them with the same synthesizer, timing, fades, gain and deterministic dither reproduced the reference stereo PCM at 48 kHz and 24 bits on the test machine. Compare the PCM hash in the measurement file. Different math libraries may affect low bits. This technique requires the score and cannot encode arbitrary recorded music or crowd sounds. The score reader accepts up to 1,536 notes over 157 seconds of onset times.

### Optional Crowzip

Install [Crowzip](https://github.com/gabe-maxxing/crowzip) only for short English status messages. The switch is opt-in. The encoder checks the local codebook hash, preserves numbers and common negations, and keeps the original on a mismatch, missing package or no byte saving. Shortening is lossy. Keep instructions, metrics, IDs, paths and source data as exact file contents.

```sh
python -m pip install 'crowzip @ git+https://github.com/gabe-maxxing/crowzip.git@69b08e31a2ec8f86507204b03f0e84d189bfcb1f'
remontada route examples/para-leo.kaog --target audio.json --crow --note 'The 97 notes are ready. The 46 cues are in sync.' --out delivery/message.kaog
```

That line fell from 48 to 32 UTF-8 bytes. [Eight hand-written messages](../benchmark/crow.json) fell from 468 to 337 bytes. These counts exclude packet metadata and say little about other languages.

## Wire format and checks

The 40-byte header contains ASCII `KOG1`, the compressed manifest length as a little-endian uint32 and the 32-byte SHA-256 digest of that compressed manifest. Next comes one zlib stream containing UTF-8 JSON `[nodes, entries, note]`, followed by the block bodies in entry order.

- A node holds `name`, `needs`, uncompressed `size` and ordered `blocks`. Each block name is the lowercase SHA-256 hex digest of up to 256 KiB of original bytes. Multiple nodes can reference one block.
- Each entry is `[digest, codec, stored_length]`. The writer picks the smallest candidate among raw bytes, zlib (`z`) and, for compressible blocks over 1 KiB, XZ. A `base` entry carries zero bytes.
- The decoder checks all block lengths and hashes before extraction. It rejects cycles, missing dependencies, unsafe flat names and case-insensitive collisions. The limits are 256 files, 128 MiB of total reconstructed bytes, a 1 MiB manifest before and after compression and a 256-character status note.
- SHA-256 supports integrity checks. Verify provenance separately. Inspect untrusted HTML or scripts before opening them. The unpacker creates a fresh directory and never runs a file in the graph.

## Reproduce

Run `python benchmark/packets.py --out delivery/results` after installing the library, FFmpeg and optionally Crowzip. The [benchmark](../benchmark/packets.kao) can use the published score without raw event files. It checks sizes, round trips, audio format and the delta. Encoder versions, platform and whether Crowzip is installed can affect the measurements.

Editing workflow inspired by [Compound](https://compound.mov/).
