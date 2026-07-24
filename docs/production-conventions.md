# Production conventions

## Make scenes reproducible

- Put editable parameters in `VideoSceneRecipe` assets, not hard-coded scene state.
- Generate predictable objects from editor scripts; save generated scenes under `Assets/Scenes/`.
- Use one scene per shot and a stable scene/shot ID in filenames.
- Record Unity editor version, render resolution, FPS, color space, package versions, asset source URL, and license with each release.

## Model-first art direction (required)

- **Default:** select, license, import, and instance existing models, animations, PBR texture sets, HDRIs, and prefabs.
- **Do not build final-shot architecture, characters, furniture, props, or set dressing from Unity primitives.** A primitive is acceptable only as an explicitly named `BLOCKOUT`/`FALLBACK` placeholder while an approved model is pending.
- Before creating any fallback, search the approved CC0 sources in [free assets and licenses](free-assets-and-licenses.md), starting with Kenney, Quaternius, Poly Haven, and OpenGameArt (CC0-filtered).
- Preserve vendor meshes unchanged under the external Unity project’s `Assets/External/<vendor>/`; build project-owned materials, prefabs, animation controllers, and placement scenes separately.
- Every shot handoff must state whether it contains any fallback geometry. A release candidate contains none unless the creative lead explicitly approves an exception.

## Storage boundaries

Commit C# scripts, recipes, small scene files, and licensing manifests. Keep the following at the external root from `.env`: source downloads, converted textures/video, Unity editor/cache data, and render outputs. This keeps clones fast and avoids silently redistributing third-party content.

## Render discipline

Render image sequences for long or expensive shots when possible; encode a delivery video only after frames are complete. Preserve a draft render before overwriting it, and use FFmpeg to create final H.264/H.265/ProRes deliverables as required. Do not treat a Unity Recorder output as the only master copy.
