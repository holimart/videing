# Moving reference-video sources

Use these sources to obtain independently shot moving-reference footage for the
detector → SAM2 → semantic/appearance/depth critic loop. Record the exact
download URL, creator, license terms shown at download time, date, and checksum
in the external asset manifest before treating a clip as a test fixture.

- [Pexels: pedestal shot of various items on a work desk](https://www.pexels.com/video/pedestal-shot-of-various-items-on-a-work-desk-4463410/) is a useful real product/prop motion candidate: it has several distinct, promptable desk objects and camera movement.
- [Pexels pedestal-video search](https://www.pexels.com/search/videos/pedestal/) is useful for product, prop insert, and camera-lift references.
- [Pixabay product-video search](https://pixabay.com/videos/search/product/) offers a wider product-motion pool; verify each displayed license and creator record.
- [Mixkit free stock video](https://mixkit.co/free-stock-video/) provides free clips, but distinguish its Free and Restricted licenses before use; only the former is suitable for commercial/redistributable tests.

For a first real-target calibration, choose a short landscape clip with one or
two prominent stable objects, extract 4–12 evenly spaced frames, review
Grounding DINO boxes, then propagate reviewed prompts with SAM2. Compare its
canonical masks to the generated video with the matching profile; do not reuse
the source clip in the repository unless its license allows redistribution.

Use `scripts/extract-video-reference-frames.sh` to create an empty, numbered
PNG directory plus `reference-video-sampling.json` with the source checksum,
dimensions, sampling rate, time range, and frame count. It refuses to overwrite
an output directory, so a detector/SAM2 review can always be tied back to the
exact decoded source:

```bash
scripts/extract-video-reference-frames.sh source.mp4 sampled-frames/ \
  --frame-count 6 --width 540 --start-seconds 1 --duration-seconds 8
```

`--frame-count` is mutually exclusive with `--fps` and selects an evenly spaced
count across the requested interval (or the remaining source duration when the
interval is omitted), making review sample sizes repeatable.
