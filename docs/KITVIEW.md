# Shirt contrast for local match review

[Kaoly source](../src/remontada/kitview.kao) · [Tests](../tests/test_kitview.kao) · [Tracker](../trace.kao)

Choose a view that makes the two kit groups easier to follow. A light circle marked **A** and a dark square marked **B** distinguish groups even in grayscale. A gold ring marks the selected track. A downward white pointer marks a possible ball controller when supplied by the [touch analysis](../src/remontada/touch.kao). Neither cue identifies the player by name.

| Mode | A · circle | B · square | Starting point |
| --- | --- | --- | --- |
| `contrast` | #FFE052 | #132554 | Yellow and navy |
| `protan` | #FCEEA1 | #183479 | Cream and deep blue |
| `deutan` | #FFD874 | #14275C | Amber and dark blue |
| `tritan` | #90F7EA | #63153D | Pale turquoise and burgundy |

These are optional palettes for visual comparison. They have no clinical validation. Choose whichever works best for you.

## Render a local copy

Install the [tracking dependencies](../README.md#track-your-own-clip), FFmpeg and ffprobe. Use a fresh working directory and a source clip you can process. For a 150-frame clip, run the tracker with enrichment enabled.

```sh
CLIP=input.mp4 FRAMES=150 python /path/to/remontada-analysis/generated/trace.py --enrich
remontada contrast input.mp4 tracks.json --mode deutan --player 1.24 --out contrast.mp4
```

Set `FRAMES` at least as high as the total number of frames. Use an ID present in your own report or omit `--player`. Groups and IDs apply within a shot. The letter assigned to a team can change after a cut.

Use the original, upright, constant-rate video with even dimensions, square pixels, one video stream starting at zero and MP4-compatible audio. The report must cover every frame in order starting at zero. Geometry scales from the tracking image to the source. The renderer checks aspect ratio, frame count and timing. It copies audio streams and checks packet hashes and timestamps before publishing a new MP4 via a hard link. The output folder must already exist and support hard links. Keep the source separate. A matching duration and aspect ratio alone cannot prove two clips are the same.

## What changes on screen

The renderer samples a tapered patch 21–54% down each bounding box and skips regions inside any other reported box. Green pixels stay protected unless grass samples on both sides agree and at least a quarter of the patch has clearly stronger green chroma and saturation. This lets a vivid green kit stand out while rejecting simple changes in pitch brightness. Similar greens, crowded scenes or an incomplete view of the pitch can leave a shirt unchanged.

A bounded shift around the local median luma preserves relative shading while moving the shirt toward the new light or dark colour. This is a geometric approximation. Handheld shots can flicker and some skin or background can fall inside the mask. Video encoding may also change pixels elsewhere.

Unknown groups and confidence scores below 0.40 receive no shirt colour. A selected or potentially controlling unknown gets a question mark. Reports without boxes can show markers at the feet. A report without confident team assignments can leave the entire image unchanged. Use the original video for analysis. No display pixels enter the tracker.

```python
from remontada.kitview import contrast_frame

people = [dict(id="1.24", team="A", team_confidence=0.85,
               box=[80, 50, 124, 180], xy=[102, 180])]
view = contrast_frame(bgr, people, mode="protan", focus="1.24")
```

Supply an 8-bit BGR image with coordinates in its own pixels. This returns a new NumPy array and leaves both inputs untouched.

Editing workflow inspired by [Compound](https://compound.mov/).
