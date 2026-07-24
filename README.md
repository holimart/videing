# Videing

Unity scene scripting and render orchestration for making videos. Source code and reproducible scene recipes live in this repository; large editor installs, downloaded assets, Unity caches, and finished renders belong on the external storage mount configured in [`.env`](.env).

For a new operator or a resumed session, start with the current-state [handoff runbook](docs/handoff.md).

## Current storage state

The configured external root is `/mnt/rest5/videing`; its storage tree, Unity project, Unity 6 Docker renderer, and GPU passthrough are already working. For a fresh/recovered mount, recreate its expected directories with:

```bash
./scripts/prepare-storage.sh
```

The working Unity project is `$UNITY_PROJECT_PATH`, not this repository. `docker/render-spider-king.sh` synchronizes repository-owned `Assets/` scripts into that project. See [the setup guide](docs/unity-linux-setup.md) and [Docker GPU rendering](docs/docker-gpu-rendering.md).

The verified Unity Personal activation procedure is [documented separately](docs/unity-personal-docker-license.md); it must be completed before the first Docker render.

## Layout

- `Assets/Scripts/` — runtime scene scripts and recipe data.
- `Assets/Editor/` — editor-only scene generation and video tools.
- `docs/` — installation, asset licensing, and production practices.
- `scripts/` — safe environment checks and storage preparation.

## Asset-first rule

Scenes must use approved, imported third-party models and texture sets before any procedural geometry. The current spider-throne prototype contains temporary primitives only to validate the renderer; it is not an art-direction template. Read and follow [the model-first policy](docs/model-first-policy.md), then use the reproducible CC0 asset downloaders:

```bash
./scripts/download-luxury-cc0-assets.sh
./scripts/download-model-library.sh
```

## First workflow

1. Install Unity Hub and a supported Unity LTS editor following the setup guide.
2. Run `./scripts/prepare-storage.sh` once `/mnt/rest5` is writable.
3. Download/import approved models and their texture dependencies into the external project; create prefabs/materials there.
4. Keep each asset's source URL and license in `$ASSET_LICENSE_ROOT`; never commit large downloaded media by default.

`scripts/unity-batch.sh` runs deterministic editor methods with its UPM/Bee caches and logs on external storage. `scripts/encode-image-sequence.sh` produces a verified H.264 delivery from completed numbered frames; it refuses to overwrite a previous delivery.

Use `scripts/unity-hub-cli.sh` rather than relying on a system `unityhub` PATH entry; it reads the configured Hub binary from `.env` and invokes Linux headless mode consistently.

## Quality gate

Before accepting a scene or delivery render, run the deterministic model/scene preflight:

```bash
./docker/lint-unity-project.sh
./docker/test-unity-project.sh
```

It produces JSON and Markdown reports at `$LINT_REPORT_ROOT`. See [the Unity preflight linter guide](docs/unity-preflight-linter.md) for exact rules, severity, and repairs. Each walkthrough capture additionally writes reproducible per-frame pixel statistics; see [rendered-frame quality metrics](docs/rendered-frame-quality-lints.md).

`docker/test-unity-project.sh` runs dependency-free Editor self-tests for generic scene geometry used by every generator. Add a deterministic test whenever extracting or changing a cross-scene invariant.

Walkthrough renders also produce deterministic multi-view PNG/ASCII/semantic-plan evidence for a human or LLM review; see [visual structural audit](docs/visual-structural-audit.md).
For a labelled target photo or accepted render, compare its reviewed semantic mask to sampled generated-video masks with the dependency-free [reference semantic critic](docs/reference-semantic-critic.md).
