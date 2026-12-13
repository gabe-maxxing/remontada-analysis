# Para Leo · Ready for Compound

[Watch the input and copy the prompt](https://para-leo-remontada.lithenoodle8.chatgpt.site/compound/) · [Download the vertical MP4](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/compound/para-leo-vertical.mp4) · [Copy the finishing prompt](prompt.txt) · [Listen to all 97 notes](https://para-leo-remontada.lithenoodle8.chatgpt.site/)

<img src="preview.jpg" width="300" alt="Para Leo record sleeve with the active receiver, pass count and Kaoly credit.">

I wanted to hear Messi’s passes at Wembley. I turned his 97 completed passes into a piece for 11 voices, one per teammate. This excerpt plays the final 46 notes, from Busquets at pass 52 to Afellay at pass 97. Use headphones to hear where each pass landed across the pitch. The cue times follow the composition.

## Editor handoff

[Download the complete kit](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Para-Leo-Compound.zip) · [Read the handoff](HANDOFF.md) · [One-page brief](Compound-brief.pdf) · [46 musical cues](cues.csv)

Unzip the kit and open `index.html`. The folder includes the vertical input, the prompt, a visual guide and a 24-bit stereo backup for audio repair. The MP4 already contains the music.

## Finish the sleeve

I prepared the input master in [Kaoly](../../tools/compound.kao), using Pillow for the sleeve and FFmpeg for the stereo mix and video. The file here is the result of that preprocessing. The finishing pass in Compound is still pending.

1. Import [para-leo-vertical.mp4](para-leo-vertical.mp4) into [Compound](https://compound.mov/) on a supported Mac.
2. Paste the [prompt](prompt.txt) and review the edit. Preserve the pass colours and onsets, the credits and the uncut stereo track.
3. Save the finished export separately. At 17.60 seconds, look for **Messi → Afellay**. At 18.10 seconds, **Gràcies, Leo.** begins the closing card.

## Rebuild locally

From the repository root, use Python 3.10+, FFmpeg with libx264 and AAC, ffprobe and DejaVu Sans, Sans Condensed Bold, Sans Mono and Serif Italic. The script refreshes the MP4 and preview in this directory.

```sh
python -m pip install .
python tools/compound.py
```

All inputs are already public in this repository. The build reads the [original sleeve](../para-leo/para-leo.svg), [centre label](../para-leo/para-leo.png), [stereo recording](../para-leo/para-leo.mp3), musical cues in the [offline album](../../downloads/Para-Leo.zip) and the [data provider’s logo](../../assets/statsbomb.png). It uses the interval from 20.36 to 40.86 seconds, lowers gain by 4.5 dB and fades the edges. No match footage or raw event data is required.

| Input master | Verified export |
| --- | --- |
| Picture | 1080 × 1920, H.264, 30 fps, 615 frames |
| Sound | Stereo AAC at 48 kHz, about 192 kb/s |
| Picture and sound duration | 20.500 seconds each |
| Integrated loudness | −14.4 LUFS |

Independent, non-commercial tribute based on [StatsBomb Open Data](https://github.com/hudl/open-data), [Wembley 2011](../../WEMBLEY.md). No affiliation with the player, clubs or UEFA.

Editing workflow inspired by [Compound](https://compound.mov/).
