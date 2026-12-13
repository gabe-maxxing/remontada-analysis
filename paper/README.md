# Beyond track length
## Ranking football IDs and linking fragments

Gabriel Van Langenhove · 13 December 2026 · Independent preprint · v0.2.0

[Read the paper](identity.pdf) · [Inspect the 37 IDs](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/) · [Methods and measured results](../benchmark/) · [Kaoly source](identity.kao)

A three-second clip illustrates how two nine-observation tracks can have very different weights. We separately test the model in a controlled ByteTrack replay of 30 football clips from [SportsMOT](https://github.com/MCG-NJU/SportsMOT). The paper reports both the benefit at fixed observation coverage and the cost of retaining fewer observations at a fixed ID count.

This working paper has not undergone peer review. The analysis and manuscript were prepared with AI assistance. Results are specific to the replay protocol. SportsMOT by Cui et al. is used for non-commercial research under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The repository excludes source footage and SportsMOT annotations.

### Rebuild the PDF

Use Python 3.12 and Open Sans. Set `FONT_DIR` to the directory containing the Open Sans TrueType files when they are outside `/usr/share/fonts/truetype/open-sans`. On Debian or Ubuntu the font package is `fonts-open-sans`. Run from the repository root. This replaces `paper/identity.pdf` using the committed results. When updating the experiment, review the numerical claims in the manuscript before rebuilding.

```sh
python -m pip install reportlab==4.4.9
python paper/identity.py
```

[Kaoly](../KAOLY.md) is the source language for both the ranker and the four-page paper. The PDF uses vector text and plots. [Download the versioned paper](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/v0.2.0/paper/identity.pdf) or use the repository’s citation metadata.

Editing workflow inspired by [Compound](https://compound.mov/).
