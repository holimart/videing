# Fairytale market reference adaptation

## Intent

`ModelFirstFairytaleMarket` is a second CC0 model-first scene: a sunlit castle-market courtyard with asymmetric food stalls, pennants, trees, benches, a gate, and towers. It deliberately exercises a different visual grammar from the interior Spider King walkthrough: open sky/background control, outdoor architectural closure, foreground/middle/background layering, and color-led festival set dressing.

## Internet reference findings

The researched reference images consistently use:

- A stone plaza leading the eye toward a gate/castle silhouette.
- Warm sunlight against violet/red/blue festival cloth.
- Repeated overhead pennants to create depth and event identity.
- Food stalls in foreground and middle ground, with towers as a distant landmark.

The scene adapts those compositional ideas using existing CC0 assets only. No reference image is downloaded, copied, texture-projected, or redistributed.

## Asset provenance

Architecture comes from the installed [Kenney Castle Kit](https://www.kenney.nl/assets/castle-kit), licensed CC0. Furniture and food come from the already installed CC0 Kenney libraries; PBR color/detail overrides use the project’s recorded CC0 Poly Haven materials. The visual reference search included a [fantasy festival market example](https://www.deviantart.com/kumasankuma/art/Festival-In-Fantasy-City-1050198453) solely for high-level composition analysis.

## Verification plan

1. Run standard Unity preflight: texture/color-data, model-first, scale, contact, material, and camera rules.
2. Use a one-frame outdoor composition probe before multi-frame rendering.
3. Review background coverage, architectural closure, scene-richness priorities, and camera path clearance.
4. Add a dedicated semantic profile only after the intended focus class is declared; a subjectless market establishing shot must retain its `VideoShotContract`.

## Verified probe and repair history

Run `./docker/render-fairytale-market-probe.sh` for the bounded 640×360 framing probe. The accepted 2026-07-25 output is `$RENDER_DRAFT_ROOT/fairytale-market-probe-v5-material-repair/fairytale_market_0000.png` with its adjacent reports. It has 37.60% intentional indigo-sky pixels (below its declared 60% environment limit), 40.48% locally detailed tiles, and no rendered-frame findings.

The first composition probe exposed an undersized plaza: it produced disconnected walls, towers, stalls, and decorations. The repaired scene expands the actual imported ground model, groups each physical stall assembly, attaches banners to its rear-wall assembly, and positions all architecture over the plaza. The final Unity preflight has **0 errors and 0 warnings**. A later visual review found stripy, overpowered material/light treatment; the final repair separates high-repeat cobblestone from marble, reduces the violet fill, and raises the visible CC0 food props.

The 60% background allowance is not a global relaxation. `ModelFirstFairytaleMarket` declares a `VideoShotContract` with `Environment` intent and a rationale; `RenderedFrameQuality` writes the exception in its report. Enclosed and hero shots keep the 30% default.
