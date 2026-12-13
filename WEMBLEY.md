# When did Pedro start his run?

FC Barcelona beat Manchester United 3–1 at Wembley in the [2011 Champions League final](https://www.uefa.com/uefachampionsleague/match/2003352--barcelona-vs-man-utd/). Xavi carried the ball for **3.79 seconds** before the assist. Pedro scored **1.96 seconds** after the pass started. How much of Pedro’s off-ball movement can we establish from that record?

Editing workflow inspired by [Compound](https://compound.mov/).

[Read the five-page case study](Wembley.pdf) · [See the tracking test](Short-tracks.pdf)

## Reproduce the result

Run the following from the root of [Remontada Analysis](https://github.com/gabe-maxxing/remontada-analysis) with Python 3.12. The Python in `generated/` is compiler output from Kaoly 1.2.0. With Kaoly installed you can run `kaoly run wembley.kao` instead of `python generated/wembley.py`.

```sh
python generated/wembley.py
```

This first run reads only the included Bundesliga tracking report if the event data is absent. After reviewing the [StatsBomb terms](https://github.com/hudl/open-data/blob/master/LICENSE.pdf), download the match files for local use and repeat the audit.

```sh
python generated/data.py
python generated/wembley.py
```

To regenerate the documents, install Open Sans including the Condensed Bold variant (Debian package `fonts-open-sans`). Set `FONT_DIR` if your Open Sans TrueType files live outside `/usr/share/fonts/truetype/open-sans`. Output PDFs in the current directory are replaced.

```sh
python -m pip install reportlab==4.4.9
python generated/carousel.py
python generated/short_tracks.py
```

## Two different kinds of evidence

**Wembley.** The script locates the first goal, follows the key pass ID to Xavi and finds his linked carry. The timestamps measure recorded events. Counting distinct players in each shot snapshot and adding the shooter yields 6, 10, 13 and 13 positions for the four goals. The missing locations are unknown. To study Pedro’s run, two analysts could independently label the start of his acceleration on rights-cleared footage. If he is already moving when first visible, mark the onset as unobserved. Report disagreement in frames before choosing a rule.

**Bundesliga.** This is a separate three-second [Roboflow Sports sample](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh), using YOLO11n and ByteTrack with the project’s visibility and pitch filters. The sample contains 37 distinct emitted person IDs. At most 22 appear simultaneously. Nine IDs occur in at most ten frames each, counting all appearances even across gaps. Excluding them would remove 50 of 1,339 observations. This measures the cost of a filter. Evaluating identity switches requires ground truth. A useful next test would compare association accuracy and false merges on the same annotated detections, using the [SoccerNet tracking benchmark](https://openaccess.thecvf.com/content/CVPR2022W/CVSports/html/Cioppa_SoccerNet-Tracking_Multiple_Object_Tracking_Dataset_and_Benchmark_in_Soccer_Videos_CVPRW_2022_paper.html) as a reference.

Independent research project. No affiliation with the clubs or UEFA. The Wembley analysis uses [StatsBomb Open Data](https://github.com/hudl/open-data), match 18236. Respect the non-commercial terms and keep the downloaded data local.

<img src="assets/statsbomb.png" alt="StatsBomb" width="190">
