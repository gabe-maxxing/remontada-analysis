# A match you can query and hear

[Kaoly source](../src/remontada/football.kao) · [Score codec](../src/remontada/scorepack.kao) · [Query tests](../tests/test_football.kao)

## Messi’s passes under pressure

The following example works with the Python build of the Kaoly library. Use a fresh output directory and your local copy of the match events. From the repository root, review the [StatsBomb Open Data terms](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) before fetching the verified event files.

```sh
python -m pip install .
python generated/data.py
```

```python
from pathlib import Path
from remontada import football, write_midi

match = football.load("data/events/18236.json")
passes = match.player("Messi").passes()
query = passes.under_pressure().rank_by("expected_threat")
rows = query.results()
print(len(rows), rows[0]["index"], rows[0]["xt_proxy"])
Path("pressure.svg").write_text(query.visualize(), encoding="utf-8")
query.export_compound("pressure.csv")
write_midi("pressure.mid", query.compose())
```

The 2011 Champions League final at Wembley has 97 completed Messi passes. StatsBomb marks 16 of them as under pressure. The pass to David Villa at 19:57, event 1067, leads these 16 on the distance proxy. Use `player(5503)` to select Messi by ID. A name fragment must identify one player. The loader also accepts a list of event dictionaries in match order.

- **Pressure** selects only explicit `under_pressure: true` events. A completed pass has no outcome field.
- **Ranking** accepts `expected_threat` as an alias for `xt_proxy`. This [geometric proxy](../src/remontada/tactics.kao) measures progress toward the centre of the opponent’s goal, divided by the distance from the far corner. Negative values indicate movement away from goal. It does not estimate scoring probability. A pitch-boundary overshoot of at most one unit is clamped for display and music.
- **Breaking lines** requires your own measured integer `pass.line_breaks` or event-level `line_breaks` on every selected pass. With those annotations, call `passes.under_pressure().breaking_lines(2).rank_by("xt_proxy")`. The unmodified Wembley events lack these counts, so the query raises a clear error. A pass path alone cannot reveal where defenders stood.
- **Outputs** include the SVG pass map, an editorial CSV and a melody. Filled dots mark receiving positions. The CSV keeps match clock fields and is a reference for a human editor. It is not a native Compound timeline. Composition keeps match order even when the displayed table is ranked. Each receiver gets a timbre. The melody has its own tempo.

## Camp Nou Orchestra

This first performance uses both teams at **Wembley**. The project name refers to Barça. All 1,033 completed passes and 26 shots across both halves form 1,059 notes for 27 performers. Every passer or shooter gets a distinct synthesized timbre. Pitches follow forward position, stereo placement follows pitch width and shot locations use the point of contact. The four goals rise an octave and ring out. An under-pressure pass gives the next note a shorter wait. This is a musical interpretation of the action sequence.

```python
from pathlib import Path
from remontada import football
from remontada.scorepack import encode_notes, decode_notes, render_mix

match = football.load("data/events/18236.json")
notes = match.orchestra()
packet = encode_notes(notes)
assert decode_notes(packet) == notes
Path("orchestra.kns").write_bytes(packet)
football.orchestra_midi(notes, "orchestra.mid")
Path("orchestra.wav").write_bytes(render_mix(packet, gain_db=-4.5))
```

To make a compact, lossy listening copy with FFmpeg and libopus, run the following in the same folder.

```sh
ffmpeg -i orchestra.wav -c:a libopus -b:a 64k -metadata title="Camp Nou Orchestra · Wembley 2011" -metadata artist="Gabriel Van Langenhove" -metadata comment="Kaoly .kao | StatsBomb Open Data | Editing workflow inspired by Compound" orchestra.opus
```

| Wembley export | Bytes measured | What it contains |
| --- | ---: | --- |
| KNS1 score | 4,343 | All 1,059 note events, with exact pitch, pan, onset, velocity, voice and player name |
| MIDI | 12,873 | Portable sketch with voices folded into 15 pitched channels |
| Opus | 1,626,375 | A stereo listening copy, encoded at a 64 kb/s variable bitrate target |
| WAV | 39,979,052 | 138.816 seconds of 24-bit PCM stereo at 48 kHz |

The KNS1 score needs the [Remontada synthesizer](../src/remontada/score.kao) to play. Its byte count excludes the player and software dependencies. It preserves note data and cannot recover commentary, crowd noise or an arbitrary audio file. Compression sizes may vary by encoder and platform. The stereo WAV preserves all 27 synthesized voices. MIDI players may interpret their reduced set of instruments differently.

KNS1 supports 1–1,536 ordered notes, onsets up to 157 seconds, at most 32 attacks per 2.85 seconds and at most 255 distinct voice and recipient pairs. Its little-endian records use microsecond deltas and a name dictionary followed by DEFLATE compression in a zlib stream. The renderer includes a three-second tail, applies fades after cutting and uses reproducible triangular dither for 24-bit export. No FFmpeg is needed for either the score or the WAV.

## Credits

Independent, non-commercial musical interpretation by Gabriel Van Langenhove using [StatsBomb Open Data](https://github.com/hudl/open-data). Keep downloaded event files and raw event exports local. Follow the data provider’s attribution and logo requirements for any permitted sharing.

Editing workflow inspired by [Compound](https://compound.mov/).
