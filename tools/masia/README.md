# La Masia XI

[Technical report and live checks](WEB-AUDIT.md) · [Kaoly site checker](../masia_web.kao)

[barca.corvus.gent](https://barca.corvus.gent/) · [Published files](../../web/) · [Results behind the page](scores.json)

Serve the repository's **web** directory at the root of the host. The site is static. A Git-connected host can deploy main with the publish directory set to web and the build command empty. Use a separate project for this subdomain. No API credentials, server functions, package installation, telemetry or third-party scripts are needed to serve it.

| Route | Contents |
| --- | --- |
| / | Interactive La Masia XI projection |
| /para-leo/ | Para Leo, 97 passes at Wembley |
| /ids/ | Inspection of 37 temporary IDs |
| /compound/ | Compound input clip, cues and prompt |

## Three views

- **11D Orbit** draws one edge for each single-bit change of a binary corner. Eleven axes give 2,048 vertices and 11,264 edges. A fixed star projection uses eleven equal-length generators spread over half a turn. A third coordinate controls line intensity. Depth stays fixed during a slow, rigid 52-second orbit. This is a rotating projection. Distances and apparent overlap do not measure performance.
- **Layers** groups the same vertices by how many objectives are at their target. It shows the ten intermediate convex hulls between baseline and target. The two single-corner groups are white and gold.
- **Compare** displays progress from baseline to goal, keeping negative progress. Only measured axes appear. Switch counts and track bytes use log ratios. All other measured axes use linear progress.

The cyan polygon is the projected convex hull of all eight endpoints of three unknown coordinates in the displayed unit window. No midpoint was assigned. The pink contour holds IDF1 fixed at its optimistic matching bound. HOTA is a separate check. See the table for each setting's intervals and the gap between the goals and these bounds.

## Evidence and limits

The Kaoly analysis produced the aggregate snapshot in scores.json. It covers 11 settings on 15 SportsMOT validation clips from five source videos. These 3,000 frames contain 38,584 labelled player observations. The compressed transfer size of this website is unrelated to the track payload metric. For the offline coverage choice, ID switches changed from 552 to 542. The paired source-bootstrap interval for that difference spans zero. The same run scores 59.68 HOTA and 65.61 IDF1. Comparisons with online trackers are local and give the offline method access to future frames.

The eight-objective sensitivity run uses 60 seeds starting at 20170308 and 512 Dirichlet(1,…,1) weight draws per seed. The conditional share of first places for Sideline + bridge is 65.20%. The separate wildcard is fixed at 11% of the proposed outer weights. Its 60 internal draws are included for inspection. Ten of its thirteen component measures are missing. No full XI ranking is claimed. The snapshot contains no clips, raw labels or player trajectories. Regenerating the page from it does not rerun tracking.

## Rebuild only after editing the sources

Run from the repository root with Node 24. The optional generator uses @napi-rs/canvas 0.1.100 (MIT). It writes two sizes for each projection and embeds the measured summary and SVG geometry into index.html. The browser requests one AVIF or WebP size, then animates a transform. The second view loads on demand. Playback respects reduced motion and stops off screen. Local tests enforce AVIF budgets of 40 and 68 kB for gzip HTML plus the respective first image. The WebP fallback retains limits of 60 and 110 kB. These budgets exclude HTTP headers. Device performance and network speed vary.

    npm install --prefix tools/masia --no-save --package-lock=false @napi-rs/canvas@0.1.100
    node tools/masia/build.cjs
    python -m unittest discover -s tests -p test_masia_web.py

The other pages are independent static exports. The build also generates responsive artwork, a poster and the social card. Their media are copies of the files in examples. Keep credits with the artwork and video.

## Credits

[SportsMOT](https://github.com/MCG-NJU/SportsMOT), [TrackEval](https://github.com/JonathonLuiten/TrackEval), [Ultralytics](https://github.com/ultralytics/ultralytics) and the authors of ByteTrack, BoT-SORT and OC-SORT. [Star coordinates](https://doi.org/10.1145/502512.502530) informed the projection. [SMAA-2](https://doi.org/10.1287/opre.49.3.444.11220) informed the conditional rank study. Visual inspiration from [4rchive.md](https://www.instagram.com/reel/Df7Wm1CRrdA/). Gabriel thanks his former Algorithms and Data Structures professor Gunnar Brinkmann for inspiring his interest in graphs. The illustrated hypercube and the Brinkmann graph are distinct graphs.

Editing workflow inspired by [Compound](https://compound.mov/). Match events from [StatsBomb Open Data](https://github.com/hudl/open-data). Independent research, with no club affiliation.
