# AI Video Creation and Alteration, 2026

Research snapshot: **29 July 2026**

This dossier surveys methods for creating and altering video outside this repository's existing implementation. It focuses on:

- Subscription products and pay-as-you-go APIs using large proprietary models.
- Hosted open models, GPU rental, ComfyUI, Diffusers, and the role of Ollama/Ollama Cloud.
- Realistic local workflows on an NVIDIA GPU with exactly 8 GB VRAM, plus CPU feasibility.
- Face replacement, whole-body/actor replacement, motion transfer, lip sync, dubbing, and voice cloning.
- Consistent characters, fine-tuning, long videos, and current frontier research.
- ElevenLabs' disclosed products versus what is actually known about its models.
- Cost, evaluation, privacy, licensing, consent, and provenance.

The research used 20 parallel specialist web-research streams, followed by direct checks of important official documentation. Primary sources, model cards, repositories, papers, pricing pages, and laws were preferred. Vendor quality descriptions remain vendor claims unless independently evaluated. Prices, model versions, regional availability, and terms are volatile and should be rechecked before purchase or deployment.

## Documents

1. [Landscape and decisions](landscape-and-decisions.md): market map, subscriptions, hosted models, economics, and recommended paths by use case.
2. [Local, hosted, and Ollama](local-hosted-and-ollama.md): open model families, 8 GB and CPU constraints, cloud deployment, optimization, and fine-tuning.
3. [People, faces, bodies, and audio](people-face-body-audio.md): face swap, actor replacement, lip sync, dubbing, ElevenLabs, and local speech substitutes.
4. [Consistency, long video, and frontier research](consistency-long-video-frontier.md): character identity, long-horizon techniques, editing research, world models, evaluation, and production architecture.
5. [ElevenLabs model routing and alternative sources](elevenlabs-model-routing.md): complete visual catalog, direct providers, alternate gateways, feature parity, pricing, and procurement risks.
6. [Sources and research notes](sources.md): compact primary-source index, confidence rules, and volatile facts to recheck.
7. [Runnable examples](runnable-examples/README.md): source-only planners and safe adapters for user-supplied external checkouts, models, and workflows. No models, weights, media, custom nodes, or hosted capacity are bundled.

## Bottom Line

There is no universal best model. The right method depends mainly on whether the job requires new pixels, exact preservation, recurring identity, long duration, or editable production control.

| Goal | Best current starting point | Why |
|---|---|---|
| Explore a new 5-10 second shot | Runway, Google Flow/Veo, Luma, Kling, Seedance, or a multi-model API | Lowest setup cost and access to leading closed models |
| Generate privately with exact model control | ComfyUI or Diffusers on a rented 24-48 GB GPU | Pinned weights, seeds, LoRAs, workflows, and retention control |
| Generate locally on 8 GB | LTX-Video 2B distilled/Q8, Wan 2.1 1.3B FP8, FramePack, AnimateDiff, SVD | These are usable with different speed/quality compromises |
| Face swap existing footage | FaceFusion/Rope-class tracked swap plus masks and compositing | Preserves body, camera, timing, and most plate pixels |
| Full actor replacement | Wan2.2-Animate candidate foreground or a mocap/3D pipeline, then composite | Whole-body synthesis alone is not reliable final-pixel VFX |
| Change objects/background/style | Runway Aleph/Luma Modify, or VACE/SAM2 plus video inpainting | Broad edit versus precise masked edit |
| Dub existing video | MuseTalk/LatentSync or hosted Sync/HeyGen/Captions, plus ASR/MT/TTS | Mouth retargeting preserves source performance better than regeneration |
| Generate a speaking body/avatar | LongCat/EchoMimic/Wan S2V or hosted avatar/performance tools | Generates gestures and body motion, but is less deterministic |
| Same character across 5-10 minutes | Character bible + approved keyframes + short I2V shots + LoRA/reference conditioning + repair | Current models do not carry reliable identity memory across a film |
| Exact recurring character and set | Persistent 3D asset in Blender/Unreal plus selective generative enhancement | Geometry, camera, wardrobe, and revisionability remain explicit |

## Important Corrections

- **Ollama does not generate video.** Its documented visual input is an `images` array. Ollama/Ollama Cloud can plan shots, caption sampled frames, call tools, and critique outputs, but ComfyUI, Diffusers, or a media API must render them. See [Ollama Vision](https://docs.ollama.com/capabilities/vision) and [Ollama Cloud](https://docs.ollama.com/cloud).
- **ElevenLabs does not publish its audio model weights or architecture.** Its TTS, cloning, speech-to-speech, dubbing, SFX, isolation, and music systems are proprietary. Its Image & Video beta lists third-party models from Runway, Google, ByteDance, Kling, LTX, Wan, Sync, HeyGen, and others. See [ElevenLabs models](https://elevenlabs.io/docs/overview/models) and [Image & Video](https://elevenlabs.io/docs/overview/capabilities/image-video).
- **Most ElevenLabs visual models can be sourced elsewhere.** Direct vendors and gateways such as fal, Replicate, Runware, Krea, Together, Runway, LTX, Alibaba Model Studio, and Google Cloud often expose clearer pricing, APIs, and more controls. The same display name does not prove the same checkpoint, wrapper, settings, or contractual product.
- **A model that loads is not necessarily usable.** Sequential CPU/disk offload can put a 14B model into 8 GB while making each attempt take tens of minutes or longer.
- **Long generation is not long coherence.** Constant-memory systems can emit thousands of frames while identity, geometry, object state, and story logic drift.
- **Open code is not enough for commercial use.** Check application code, model weights, training/reference data, and output/likeness rights separately.
- **Character consistency is an asset-management problem.** The strongest workflow repeatedly reanchors each short shot to canonical references or a persistent 3D asset instead of chaining generated outputs indefinitely.

## Recommended First Experiments

Use a fixed 10-20 second consented test clip containing frontal face, profile, speech, hand occlusion, body turn, and a cut.

1. Compare FaceFusion with two cleared swap checkpoints and conservative masking.
2. Compare MuseTalk 1.5 with one hosted lip-sync service on replacement dialogue.
3. Generate the same five-second I2V shot through one premium cloud model, one low-cost API model, LTX 2B on 8 GB, and a 24/48 GB rented Wan workflow.
4. Test Wan2.2-Animate or a commercial motion-control model for one whole-body replacement shot, then composite the result over the preserved plate.
5. Build a six-shot character test using the same identity pack, approved keyframes, and fixed evaluation matrix before attempting minutes of footage.

Record attempts per accepted shot, wall time, hands-on labor, peak VRAM/RAM, cost, source/model hashes, terms, and worst-frame failures. That evidence is more useful than leaderboard rank or advertised generation speed.
