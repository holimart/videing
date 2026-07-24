# Experimental Docker GPU batch rendering

This path avoids upgrading the Ubuntu 20.04 host by running the Unity 6 Editor in a newer Linux container. It is for **headless batch generation/rendering**; Unity does not list containers as a supported native Editor environment, so start with a short smoke render and retain logs.

## Host facts verified on 2026-07-23

- Docker Engine `26.1.3` is installed.
- GPU: NVIDIA GeForce GTX 1080 Ti, driver `570.133.07`.
- NVIDIA Container Toolkit is installed/configured; `docker run --gpus all ... nvidia-smi` reports the GTX 1080 Ti.
- The pinned GameCI image was pulled and verified with `unity-editor -version`.

## One-time host setup

Install the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html), configure Docker, and restart Docker. This changes only Docker's runtime configuration; it does not replace the host OS or glibc. The repository packages these official steps into one script:

```bash
sudo ./scripts/install-nvidia-container-toolkit.sh
```

Equivalent individual commands, if a manual recovery is needed:

```bash
sudo apt-get update
sudo apt-get install -y nvidia-container-toolkit
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker
sudo docker run --rm --gpus all nvidia/cuda:12.6.3-base-ubuntu22.04 nvidia-smi
```

The final command must show the GTX 1080 Ti from *inside* the container before attempting Unity.

## Image and licensing

The repository pins the community-maintained GameCI image `unityci/editor:ubuntu-6000.3.20f1-base-3.2.2` in [`unity-render.env.example`](../docker/unity-render.env.example). It is a large download; expect several gigabytes. GameCI images are designed for command-line Unity use, but are not Unity's official container distribution. See [GameCI Docker images](https://game.ci/docs/docker/docker-images/).

Unity still needs a valid activated license inside the container. Do not put credentials, serials, `.ulf`, or `.alf` license files in the repository.

### Unity Personal (free account)

Do **not** use manual `.alf` activation or look for a serial number. In the installed Unity Hub, sign in, open **Licenses** → **Add license** → **Get a free personal license**, accept the terms, and then use browser-based Unity CLI authentication for the container. Unity states that a signed-in Hub automatically activates a Personal license; serial/manual request activation is a separate paid-license workflow. See [Unity Hub license management](https://docs.unity.com/en-us/hub/manage-license).

The container authentication helper is built from `docker/Dockerfile.unity-cli-auth`; it adds only DBus/gnome-keyring/libsecret so Unity CLI can securely persist the browser-login token in its external Docker home. It does not contain credentials. On this Ubuntu host, Docker AppArmor blocks direct desktop-keyring access, so invoke this helper with `--security-opt apparmor=unconfined` while bind-mounting the current user's `/run/user/$(id -u)/bus`; this is limited to the short authentication/activation helper, not the renderer. Then activate with `unity license activate --personal --accept-eula`. The resulting private home is `$UNITY_CACHE_ROOT/unity-cli-root-home` and must never be committed, copied, or shared.

### Paid serial license only

The manual request at `/mnt/rest5/videing/assets/licenses/unity/Unity_v6000.3.20f1.alf` and `docker/activate-unity-license.sh` are retained only for a future Pro/serial license. Upload it to Unity's manual activation service, download the `.ulf`, then run the helper. Do not use this route for Unity Personal.

## Important rendering rule

Use `-batchmode` for unattended work, but do **not** add `-nographics` when rendering frames: Unity documents that `-nographics` skips graphics-device initialization. GPU access is supplied by `--gpus all` and NVIDIA Container Toolkit. See [Unity command-line arguments](https://docs.unity3d.com/Manual/EditorCommandLineArguments.html).

## Verified execution

1. Create/activate the project inside the container and bind-mount it from `$UNITY_PROJECT_PATH`.
2. Run `docker/render-spider-king.sh` to sync source `Assets/`, generate the procedural scene, and render a 90-frame 1280×720 PNG sequence.
3. Encode a delivery MP4 with:

```bash
scripts/encode-image-sequence.sh \
  "$RENDER_DRAFT_ROOT/spider-king/frames/spider_king_%04d.png" 30 - \
  "$RENDER_DRAFT_ROOT/spider-king/spider-king-throne-room.mp4" 0
```

The first verified output is `renders/draft/spider-king/spider-king-throne-room.mp4`: 90 frames / 3 seconds at 30 fps, H.264, 1280×720.

The launcher deliberately fails before doing work when the NVIDIA runtime or initialized Unity project is missing.
