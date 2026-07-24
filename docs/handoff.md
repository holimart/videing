# Handoff runbook

Last updated: 2026-07-24

## Objective

This repository is the source-controlled home for Unity video-scene scripting and render orchestration. Its bulk data belongs at `/mnt/rest5/videing`, configured in [`.env`](../.env). `.env.example` contains the non-secret portable template.

## Completed setup

- `/mnt/rest5` was remounted read/write and the external tree was created with `scripts/prepare-storage.sh`.
- Unity Hub 3.19.5 is installed system-wide.
- Unity 6 LTS `6000.3.20f1` is installed at `/mnt/rest5/videing/unity-editors/6000.3.20f1`.
- FFmpeg is available at `/usr/bin/ffmpeg`.
- NVIDIA Docker GPU passthrough and the pinned `unityci/editor:ubuntu-6000.3.20f1-base-3.2.2` image are verified.
- Unity Personal was activated through the official CLI browser flow in a private external cache. Do not copy, commit, or share that cache.
- The persistent Unity project was initialized at `$UNITY_PROJECT_PATH` and the first procedural scene render completed.
- A curated Poly Haven CC0 luxury library (24 files / approximately 46 MB) was downloaded to `$ASSET_SOURCE_ROOT/polyhaven-luxury-cc0`; its URL/checksum provenance is at `$ASSET_LICENSE_ROOT/polyhaven-luxury-cc0-manifest.tsv`.
- The PBR-upgraded render is `$RENDER_DRAFT_ROOT/spider-king/spider-king-throne-room-pbr-v2.mp4` (3 seconds, 1280×720, 30 fps). Marble/mosaic, dark wood, and satin maps are installed under the external Unity project’s `Assets/External/CC0Luxury/` folder.
- The latest accepted model-first walkthrough is `$RENDER_DRAFT_ROOT/spider-castle-walkthrough/spider-king-castle-walkthrough-v5-structural-audit.mp4` (4 seconds, 1280×720, 30 fps). It uses imported CC0 Kenney Castle/Furniture/Food meshes, project-owned CC0 PBR material overrides, pivot-aware rug/seating and architecture layout, and the textured CC0 OpenGameArt spider model—no generated visual mesh geometry. The spider is grounded from actual renderer bounds, stays inside the floor footprint, faces its +Z travel direction, is scaled to 3.1m for its chair/wall composition contract, and has a clear width-derived central aisle. Its original embedded preflight is clean (0 errors / 0 warnings); multi-view audit evidence is under `frames/visual-audit/`.
- The current source also has a deterministic rendered-frame quality pass: background coverage, luminance moments/histogram entropy, edge and local-detail proxies, foreground clipping, and temporal change. Its policy is [rendered-frame quality metrics](rendered-frame-quality-lints.md). It compiled successfully in Unity on 2026-07-24.
- The first quality capture correctly measured 90.69% camera-background coverage on the old outside-the-room camera. A close tracking-camera correction is source-complete but its validation render was intentionally stopped after it stalled around frame 14; **do not encode the mixed `frames/` directory as a delivery**. Rerun the render from a clean output directory before accepting a v6 video.
- Bounds-based model-first placement now physically anchors banners, libraries, wall lanterns, and banquet food through their renderer bounds. The model-first scene is contact-graph clean. The legacy primitive `SpiderKingThroneRoom` also uses floor-to-ceiling connected walls and a crown anchored to its throne back, so full-project contact validation can remain strict.
- Full Docker Unity preflight after regenerating both scenes is clean: **0 errors / 0 warnings** (2026-07-24). The semantic structural-audit helper is also compiled in this validation run.
- `./docker/test-unity-project.sh` is the generic regression command for shared scene geometry and Standard-shader material configuration. Its eight deterministic tests cover contact, support placement, normal-map activation, and PBR scalar ranges; run it before and after changes to cross-scene placement/contact or material rules.

## Compatibility and render route

The Editor installed successfully, but it cannot run on this host: Ubuntu 20.04 provides glibc 2.31, while Unity `6000.3.20f1` requires glibc 2.35 or newer. **Do not install or replace glibc by itself.** It is a core OS library and mixing release packages can break the system. Upgrade the complete host from Ubuntu 20.04 to 22.04 (then optionally 24.04), or run the project on another compatible Linux machine, before attempting project creation, scene generation, or rendering. Back up first; third-party APT repositories may be disabled during the release upgrade. Unity officially supports Ubuntu 22.04 and 24.04 for Unity 6: https://docs.unity3d.com/6000.0/Documentation/Manual/system-requirements.html

The verified route is documented in [Docker GPU rendering](docker-gpu-rendering.md): Unity batch mode runs in a pinned Ubuntu-based GameCI image with NVIDIA GPU passthrough. It does not require an OS upgrade or reboot. The renderer uses `$UNITY_CACHE_ROOT/unity-cli-root-home`, which contains the Personal-license state and is deliberately outside version control.

For the exact repeatable Personal activation procedure—including the host AppArmor/desktop-keyring requirement—use [Unity Personal Docker license](unity-personal-docker-license.md). Do not infer that activating Personal in the host Hub alone activates the Docker editor.

## Next actions

1. Review the model-first walkthrough: `$RENDER_DRAFT_ROOT/spider-castle-walkthrough/spider-king-castle-walkthrough-v5-structural-audit.mp4` (4 seconds, 1280×720, 30 fps).
2. Repair the contact-graph findings, then rerender with `docker/render-spider-castle-walkthrough.sh`; it refreshes only repository scripts and retains imported external CC0 assets. Review `frames/render-frame-quality.md` as well as the visual probes before encoding. The current output frames directory is mixed/partial from a stopped validation attempt, so clear or version its output directory only after preserving any wanted evidence.
3. The legacy spider blend is converted with headless Blender to `Assets/External/OGASpider/spider-animated.fbx`. Its old embedded action cannot be read by current Blender, so the render uses the real articulated CC0 mesh with a deterministic scripted traversal/bob. Replace it with a modern CC0 animated spider FBX/glTF before claiming character-level leg animation.
4. Add/pin Timeline, Cinemachine, and Recorder package versions compatible with the selected editor.
5. Store all acquired third-party assets with an entry based on [the asset manifest template](asset-manifest.template.md).

## Model-first scene commands

```bash
./scripts/download-model-library.sh
./scripts/download-luxury-cc0-assets.sh
./docker/generate-model-first-castle-feast.sh
./docker/generate-spider-throne-room.sh
./docker/render-spider-castle-walkthrough.sh
./docker/lint-unity-project.sh
```

`ModelFirstCastleFeastGenerator` uses imported CC0 Kenney Castle/Furniture/Food FBX models only for visual geometry. Its scene is `Assets/Scenes/ModelFirstCastleFeast.unity` inside `$UNITY_PROJECT_PATH`.

Run `docker/lint-unity-project.sh` before delivery; it writes sorted JSON/Markdown reports to `$LINT_REPORT_ROOT` and fails only on factual scene/model breakage. Its full policy and repair protocol are in [Unity preflight linter](unity-preflight-linter.md).

## Operator commands

```bash
./scripts/check-environment.sh
./scripts/prepare-storage.sh
./scripts/unity-hub-cli.sh install-path --get
./scripts/unity-hub-cli.sh editors --releases
./scripts/unity-hub-cli.sh editors --installed
```

Use `scripts/unity-batch.sh` only after the Editor is present. Never commit Unity `Library/`, downloaded source assets, cache directories, or render outputs.
