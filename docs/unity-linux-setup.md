# Unity on Linux: installation and scripted-video setup

Research date: 2026-07-23. Links below are official Unity documentation unless stated otherwise.

## Requirements and first decision

Use a current **Unity 6 LTS** editor on a supported x86_64 Ubuntu release (Unity documents Ubuntu 22.04 and 24.04), with a current Mesa/AMD/NVIDIA driver and Vulkan or OpenGL 3.2+ support. This machine's `/mnt/rest5` is ext4 but is presently mounted read-only; it must be writable before the editor, project cache, assets, or renders can live there.

Unity's Linux requirements and caveats: [Unity 6 system requirements](https://docs.unity3d.com/6000.0/Documentation/Manual/system-requirements.html). On Linux, Unity video import is limited; do not make arbitrary MP4/MOV import a production dependency. Prefer images/HDRIs/audio as inputs and use FFmpeg for final video encoding.

## External-drive layout

The intended location is described in [`.env`](../.env):

```text
/mnt/rest5/videing/
  unity-editors/       Hub-managed editor versions
  unity-hub/           Hub downloads
  unity-projects/      working Unity projects
  cache/{upm,bee}/     package and build caches
  assets/{source,processed,licenses}/
  renders/{draft,final}/
```

After remounting the drive read/write, create it with `./scripts/prepare-storage.sh`. The script deliberately refuses to run if the configured storage is not writable. Keep this repository for source, settings, recipes, manifests, and documentation; do not version large downloads or renders by default.

## Install Unity Hub

Unity's Debian/Ubuntu instructions are at [Install Unity Hub on Linux](https://docs.unity.com/en-us/hub/install-hub-linux). They currently use the official APT repository:

```bash
sudo apt install curl
sudo install -d /etc/apt/keyrings
curl -fsSL https://hub.unity3d.com/linux/keys/public | \
  sudo gpg --dearmor -o /etc/apt/keyrings/unityhub.gpg
echo "deb [arch=amd64 signed-by=/etc/apt/keyrings/unityhub.gpg] https://hub.unity3d.com/linux/repos/deb stable main" | \
  sudo tee /etc/apt/sources.list.d/unityhub.list
sudo apt update
sudo apt install unityhub
```

Open Hub → **Settings** and set **Installs location** to `$UNITY_EDITOR_ROOT` and **Downloads location** to `$UNITY_HUB_HOME`; Hub does not move existing installs when this changes. In **Installs**, choose a current LTS editor and only the modules actually needed. Record its exact version in `ProjectSettings/ProjectVersion.txt` once a project is created. See [Hub settings](https://docs.unity.com/en-us/hub/settings) and [adding an editor](https://docs.unity.com/en-us/hub/add-editor).

For this workspace, call the included `./scripts/unity-hub-cli.sh` wrapper. It uses `UNITY_HUB_BIN` from `.env`, avoiding Linux package variations where Hub is installed outside `PATH`. Current Hub state and recovery instructions are kept in [the handoff runbook](handoff.md).

For automation, Unity has deprecated the old Hub CLI in favour of the [Unity CLI](https://docs.unity.com/hub/unity-cli). Do not copy a hard-coded editor changeset or use legacy headless commands until the locally installed Hub/CLI confirms them.

## Put caches on external storage

Set the Package Manager cache in `~/.upmconfig.toml`:

```toml
cacheRoot = "/mnt/rest5/videing/cache/upm"
maxCacheSize = 20000000000
```

For batch launches, also set `UPM_CACHE_ROOT` and `BEE_CACHE_DIRECTORY=/mnt/rest5/videing/cache/bee`. Close Hub and Unity before changing these. Unity documents [UPM cache configuration](https://docs.unity3d.com/6000.0/Manual/upm-cache.html) and the [build cache](https://docs.unity3d.com/Manual/build-cache-location-reference.html).

## Recommended video workflow

1. Pin the Unity LTS version. Create a URP project and add version-compatible Timeline, Cinemachine, and [Unity Recorder](https://docs.unity3d.com/Manual/com.unity.recorder.html) packages.
2. Keep shot inputs in `VideoSceneRecipe` assets and generate objects/scenes via `Assets/Editor` scripts. Use Timeline for timing and Cinemachine for shots/cuts.
3. Capture a numbered PNG/EXR image sequence and WAV. Image sequences can resume after a failed render and are safer masters than a single codec file.
4. Encode only a complete sequence with FFmpeg, retaining a job manifest, log, frame range, resolution, FPS, color space, and package/editor versions.
5. First prove a five-second smoke render, then a multi-shot test, before acquiring a large library.

An unattended generation command resembles:

```bash
"$UNITY_EDITOR_ROOT/<version>/Editor/Unity" \
  -batchmode -quit -projectPath "$UNITY_PROJECT_PATH" \
  -executeMethod Videing.Editor.VideoPipeline.Generate \
  -jobFile /absolute/path/job.json -logFile /absolute/path/generate.log
```

`-nographics` is useful for non-rendering automation, but should not be assumed to render GPU output correctly. See Unity's [command-line arguments](https://docs.unity3d.com/Manual/EditorCommandLineArguments.html) and [saving generated scenes](https://docs.unity3d.com/ScriptReference/SceneManagement.EditorSceneManager.SaveScene.html).

## Unity source-control rules

Commit `Assets/`, `Packages/`, `ProjectSettings/`, and every `.meta` file. Ignore `Library/`, `Temp/`, `Logs/`, `obj/`, player builds, and render outputs. Never edit `Library` manually or open the same project in two editors. Unity's [asset workflow](https://docs.unity3d.com/Manual/AssetWorkflow.html) explains the relationship between source assets and generated import data.
