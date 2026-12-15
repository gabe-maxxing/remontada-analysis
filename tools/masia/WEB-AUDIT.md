# La Masia XI · site audit

Baseline [4d67d53](https://github.com/gabe-maxxing/remontada-analysis/commit/4d67d53b729602526959f64205cc086f11402f05) · [Site source](../../web/) · [Kaoly checker](../masia_web.kao) · [Browser tests](smoke.cjs)

## Scope and evidence

The crawl followed the site's four documents, local navigation and published asset inventory. The original host returned the home document with HTTP 200 for robots.txt, sitemap.xml and an unknown path. Public media requests with a 64-byte range returned the entire file over the tested network path. The delivery proxy could affect this behaviour. A controlled local HTTP server repeated that full-file behaviour to test the player. A production rollout is independently verifiable with the command below.

All before and after performance numbers below use local files. The browser test used Chromium 156 on Linux, Playwright 1.62.1, a 390 × 844 viewport at pixel ratio 2, reduced motion and fourfold CPU slowdown. Each route was loaded six times per revision over loopback with HTTP caching disabled. All six baseline loads preceded the new loads. Timing is exploratory and sensitive to host load and warm-up. No field percentile or global performance rank is implied.

## Transfer budget

Sizes are bytes for level-9 gzip HTML plus the matching initial image files. HTTP headers, audio, video, later interactions, social images and third-party navigation are excluded. Both original sleeve images were requested on first visit. The new page requests one. Media downloads are separately deferred. Server compression and browser image selection can change actual transfer.

| Route and selection | Baseline B | Updated B | Change |
| --- | ---: | ---: | ---: |
| Home, 680 px orbit | 54,614 | 37,577 | −31.2% |
| Home, 1200 px orbit | 104,212 | 64,362 | −38.2% |
| Para Leo, full cover | 848,994 | 178,427 | −79.0% |
| Compound, poster | 129,139 | 68,308 | −47.1% |
| ID inspection | 46,200 | 46,327 | +0.3% |

The responsive AVIF source keeps the WebP fallback at 55,375 / 104,973 bytes including HTML. This fallback costs 761 extra bytes because of metadata and interaction fixes. Compare uses the same fixed eight measurements. No tracker inputs or published benchmark thresholds changed.

For the orbit image, seven AVIF encoder settings were tested at both sizes. We chose the @napi-rs/canvas 0.1.100 setting 30. At 680 and 1200 px the selected images weighed 22,594 and 49,379 bytes. Whole-image SSIM against the lossless projection was 0.9592 and 0.9695, compared with 0.9507 and 0.9629 for WebP. This comparison flattens transparency on #050507 with ImageMagick, then uses FFmpeg SSIM at yuv444p. Thin edges and text still need visual review. New JPG and WebP files are generated offline from the original projection and artwork. Exact encoder outputs may vary by platform.

## Behaviour and rendering

| Check | Baseline | Updated |
| --- | --- | --- |
| Tap on an animated projection | Paused indefinitely | Keeps playback state |
| Release after dragging | Lost prior motion state | Resumes only if playing before the drag |
| Ranking selection | Focus dropped to body | Focus moves to the setting picker |
| Small signed interval | Negative or positive zero after rounding | Two significant digits when normal rounding would hide the sign |
| Missing animation APIs | Could interrupt setup | Static figure and working controls |
| Timeline for ID 1.1 over 60 input events | 60 SVG coverage rebuilds | 0 rebuilds |
| Same 60 input events, median synchronous work | 478.7 ms | 342.3 ms |
| Audio and video on entry | Metadata requests | No initial media requests |
| Audio at end | 0:40 of 0:41 | 0:41 of 0:41 |
| axe-core 4.14.1 at 390 px | Four affected elements | No findings in the tested rules |

The ID measurement changes the slider from frames 0 to 59 consecutively. It times synchronous event handling and DOM updates, excluding paint. CSS layout checks across 320, 360, 390, 768, 851, 1024 and 1440 px found no page-wide horizontal overflow. Tables retain their own keyboard-focusable scrolling regions. The automated accessibility scan covered WCAG 2.0/2.1 A and AA rules in the default states. It cannot certify accessibility.

## Reproduce

From the repository root, run the offline checker, the regression suite and the public byte comparison. The public check compares expected local files against their canonical HTTPS routes. It deliberately omits the host configuration and the error document. Check 404 handling separately.

    python tools/masia_web.py
    python -m unittest discover -s tests -p test_masia_web.py -v
    python tools/masia_web.py --live

To repeat the browser scenarios with a local Chromium executable, install Playwright outside the deploy directory. The test serves web on an ephemeral loopback port and closes it on completion.

    npm install --prefix tools/masia --no-save --package-lock=false playwright@1.62.1 @napi-rs/canvas@0.1.100
    CHROMIUM=/usr/bin/chromium node tools/masia/smoke.cjs

## Remaining checks

1. Confirm that the host serves a real 404, plain robots file, XML sitemap and current preview image after each release. An HTTP 200 alone missed the old HTML fallback.
2. Check seeking and media range responses from a second network and iOS Safari. The MP3 fallback can cost a second download on hosts without working ranges. No playback telemetry is sent.
3. Sample first paint, interaction latency and layout shifts on physical phones. The loopback run did not measure radio conditions or battery use. Revisit the player plot redraw if it dominates those traces.
4. Keep model work separate. The stored benchmark suite still reports three misses against the precision gate, one validation clip and two synthetic scenarios. The site audit makes no new model claim.
