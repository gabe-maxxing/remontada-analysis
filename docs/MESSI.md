# Messi 10 · football video and tracking in one file

[Offline demo](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Messi-10.zip) · [Full clip](../examples/drill.messi) · [Tactics only](../examples/tactics.messi) · [Benchmark data](../benchmark/football_video.json) · [Kaoly source](../src/remontada/messi.kao)

**Messi 10** is an independent tribute to Lionel Messi. The ten-second example is an invented drill with anonymous players. The public clip contains no match footage. The format combines a playable video stream with compact positions and possible ball carriers on the same timeline. The video layer uses standard codecs so an editor can extract it without a custom video decoder.

## Watch in two steps

1. Unzip the download. Open `follow.html` in an AV1-capable browser or `tactics.html` for the positions alone. The H.264 file `contrast.mp4` is a playback alternative.
2. Select a marker or use **Follow**. Choose **1.7×** or **2.6×** to follow a player, or **Carrier** to switch to the current control hypothesis. **Trails** shows the last 2.5 seconds of continuous observations. The tactical field uses calibrated metres. Camera coordinates alone do not place a player on the pitch.

Circles and squares distinguish the kit groups, diamonds mean unknown and a white pointer indicates possible control. **Kit colours** offers four display palettes. The video export can also [recolour supported shirt regions](KITVIEW.md). The options have no clinical validation. A shirt group can include multiple people. A local ID may change or follow the wrong player.

## Decode and send a tactical view

From the repository root, install the package with Python 3.10+ and use fresh output names.

```sh
python -m pip install .
remontada follow examples/drill.messi --player 1.10 --out follow.html
remontada unmessi examples/drill.messi --out match-review
remontada unmessi examples/drill.messi --out positions.messi
remontada follow positions.messi --out positions.html
```

The first extraction creates `match.mp4` and `review.json`. The second sends only the existing track stream. A tactics-only file cannot reproduce the original video. A video-only file can be extracted without track data. An embedded viewer accepts up to 24 MiB of MP4. For a larger clip, extract it, generate a viewer from its review JSON and choose **Open local video**. Review data includes sensitive locations even without pixels. Only share material you can distribute.

## Prepare a match

Use a trusted local clip and model. Keep source footage, detector outputs and annotations in a private working folder. The [tracker instructions](../README.md#track-your-own-clip) cover PyTorch and video dependencies. FFmpeg and ffprobe are required for video work. The encoding options require libsvtav1 or libaom-av1. Use a constant-frame-rate, upright, square-pixel, even-sized 8-bit SDR YUV420p MP4, with one H.264, HEVC or AV1 video track and at most one AAC track. Supply the entire clip, with a matching report from frame zero. The following example assumes a clip of 75 frames. Replace the count and paths with your own.

```sh
CLIP=input.mp4 MODEL=/path/to/yolo11n.pt FRAMES=75 python generated/trace.py --enrich
remontada follow tracks.json --out first-look.html
```

For the tactical pitch, supply [pitch anchors](CALIBRATION.md) with `PITCH` during tracing. The optional steps below use original footage and leave the initial report in place.

- Inspect your known outfield shirts in a single camera shot. Prepare [teams.json](SHIRTREF.md) with verified example IDs for each shirt. A different shot can have different references.
- Open `first-look.html`, load `input.mp4` and use **Mark ball** on several clear frames. **Save seeds.json** exports the [ball anchors](SEEDBALL.md). Give the saved JSON to the next command in the working folder.
- Skip either calibration if you have no trustworthy examples. In subsequent commands substitute the latest available raw report, such as `tracks.json`.

```sh
remontada teams tracks.json --seeds teams.json --out teams.kaog
remontada ball input.mp4 teams.kaog --seeds seeds.json --out traced.json
remontada follow traced.json --player 1.4 --out player.html
remontada contrast input.mp4 traced.json --mode deutan --player 1.4 --out contrast.mp4
remontada messi input.mp4 --tracks traced.json --profile pitch-slow --out play.messi
remontada follow play.messi --out watch.html
```

Replace `1.4` with an ID from your report. The optional [control estimate](TOUCH.md) asks whether the ball repeatedly stays near one player's feet. It withholds a suggestion for missing or interpolated positions, a fast ball, a contested situation or implausible geometry. **The displayed carrier is a hypothesis.** Inspect the original frames before making a claim about a touch.

## Compression profiles

| Profile | Picture | Typical use |
| --- | --- | --- |
| `pitch` | SVT-AV1 preset 7, CRF 34, turf preprocessing | Default with tracks |
| `pitch-slow` | libaom-av1 CPU 6, CRF 33, turf preprocessing | Smaller review copy in the measured real clip |
| `av1` | SVT-AV1 preset 7, CRF 34 | Default without tracks, comparison with ordinary AV1 |
| `graphics` | libaom-av1 CPU 6, CRF 30 | Printed artwork such as Para Leo |
| `copy` | Original MP4 bytes | Preserve exact pixels and source audio |

Set `--crf` between 1 and 55 for an encoding profile. A smaller value generally gives a larger file. CRF scales differ across encoders. Keep the original material for measurement and editing. The viewing copies are lossy.

**What changes between frames?** Comparing fixed 8-bit luma positions in the camera shot, 58.96% of pixel pairs changed, including tiny fluctuations. Only 12.21% changed by more than ten levels. In the mostly static Para Leo graphic, 0.28% changed at all. Even small camera motion shifts grass, seats and lines across the pixel grid. Modern H.264 and AV1 already exploit neighbouring frames and encode prediction errors.

The [Kaoly pitch pass](../src/remontada/pitchcodec.kao) uses the immediately preceding and following frames within a shot, translating them by estimated camera displacement where available. It selects likely turf, excludes a margin around tracked players and the ball, and skips large changes and cut boundaries. The remaining low-variation luma is averaged and rounded in steps of four. Colour channels go directly to the video encoder. The filter cannot protect an undetected player or ball. Its translation model does not undo zoom, rotation or perspective.

The writer compares presentation timestamps, dimensions, frame count, audio timings and audio packet hashes. For a new picture it checks mean luma SSIM ≥ 0.975 and worst frame ≥ 0.95. Available player boxes and ball neighbourhoods are compared separately, requiring pooled luma PSNR ≥ 32 dB per populated class. These checks do not prove equal tracking accuracy. A larger video candidate or a missed image quality floor retains the source MP4. Incompatible timing or an encoder error stops the operation. Extra track bytes may still make the file larger than the original.

## Measurements

[Full numbers](../benchmark/football_video.json) · [Comparison script](../benchmark/football_video.kao) · FFmpeg 7.1.5

| Input and profile | Original H.264 | Ordinary AV1 + tracks | Pitch AV1 + tracks | Extra saving over ordinary | Pitch mean SSIM Y |
| --- | ---: | ---: | ---: | ---: | ---: |
| Real, 75 frames, 1080p, SVT 34 | 2,278,333 B | 1,180,406 B | 1,177,000 B | 0.29% | 0.98188 |
| Same footage, libaom 33 | 2,278,333 B | 820,769 B | 816,734 B | 0.49% | 0.97734 |
| Synthetic, 250 frames, 540p, SVT 24 | 2,496,445 B | 1,467,443 B | 1,368,199 B | 6.76% | 0.97690 |

Each pair uses the same encoder, CRF, KRT1 stream and 60-byte header. The ordinary and pitch candidates differ in decoded quality. For the slow real clip, ordinary AV1 had mean luma SSIM 0.97927 versus 0.97734, and ball PSNR 36.41 versus 36.37 dB. The 64.15% reduction from H.264 includes the codec and quality change. This comparison does not establish a general advantage at matched quality.

The [real sample](../README.md#track-your-own-clip) is a short Bundesliga shot. It uses the first 75 packets of the Roboflow example with the same references and five manually chosen anchors. After extraction, tracing those same anchors again with the original tracking report produced 70 positions on the source, 69 on the fast copy and 67 on the slow copy. Storing measurements separately keeps all 70 on playback, with [bounded coordinate rounding](ROUTES.md). On the original, 15 frames supported possible control. We have no independent possession labels. Marking two shirt references per group reduced labelled observations from 1,136 to 1,033 of 1,339 as ambiguous samples became unknown. This measures coverage only.

Reproduce with your own full report or the [original synthetic drill](../benchmark/drill.kao). Use a new folder for the generated files.

```sh
python benchmark/football_video.py input.mp4 --tracks traced.json --crf 34
python benchmark/football_video.py input.mp4 --tracks traced.json --slow --crf 33
python benchmark/football_video.py examples/compound/para-leo-vertical.mp4 --changes-only
PYTHONPATH=src:benchmark python -c "import drill,json; from pathlib import Path; drill.render('drill.mp4'); Path('drill.json').write_text(json.dumps(drill.drill()))"
python benchmark/football_video.py drill.mp4 --tracks drill.json --crf 24
remontada messi drill.mp4 --tracks drill.json --crf 24 --out drill.messi
```

## Where did the PDF go?

The original [2,891,957-byte packet](../examples/para-leo.kaog) was an editing kit. It stored one print-ready brief (445,094 bytes), a poster (124,236), the video (2,314,463) and other instructions, music, credits and graph metadata (8,164). The brief helped a human editor. Playback does not need it.

The [1,052,692-byte viewing packet](../examples/para-leo-lite.kaog) omits the brief, duplicate handoff and poster, uses a 1,067,937-byte AV1 preview and keeps the prompt, cues, credit, score and mix settings. That is a 63.60% smaller packet. The 615 video frames retain their timing and the AAC packet hashes match. The [original H.264 cut](../examples/compound/para-leo-vertical.mp4) remains available for the Compound edit. The preview has mean luma SSIM 0.99317.

```sh
remontada unpack examples/para-leo-lite.kaog --mix --out editor
```

## MESSI10 v1 on disk

The little-endian header holds eight bytes (`MESSI10` followed by version byte 1), then five uint32 values for MP4 length, KRT1 length, frame count, frame rate numerator and denominator. Next comes the 32-byte SHA-256 digest of the header and both payloads in sequence, then MP4 and KRT1 bytes. Either layer may be empty. At least one must be present. SHA-256 detects corruption. Validate origin separately.

The container limits are 512 MiB of MP4, at most 50,000 frames, at most 250,000 player observations and [KRT1 bounds](ROUTES.md). Use short segments for long matches. An MP4 inside a packet can include audio or source metadata. Never publish private footage or analysis automatically.

Editing workflow inspired by [Compound](https://compound.mov/).
