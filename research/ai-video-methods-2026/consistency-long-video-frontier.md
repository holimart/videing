# Consistency, Long Video, and Frontier Research

## 1. Consistent Characters

No current method guarantees the same freely generated character over arbitrary shots and minutes. The best production strategy is hierarchical.

1. Maintain a canonical identity pack outside the generator.
2. Use multi-reference conditioning or a character LoRA.
3. Approve shot keyframes before video generation.
4. Generate short I2V/reference-conditioned shots.
5. Reinject canonical identity at every shot/chunk.
6. Use driving video/pose for performance-heavy shots.
7. Repair residual faces or bodies after motion and composition are approved.

### Identity techniques

| Technique | Best at | Weakness |
|---|---|---|
| First-frame I2V | Initial composition and appearance | Identity fades with pose, profile, occlusion, or time |
| IP-Adapter/reference embeddings | Broad appearance/style | CLIP features are not exact identity |
| FaceID/InstantID/PuLID | Human facial likeness | Does not define hair, body, outfit, or gait |
| Multi-reference/PhotoMaker-style | More facial angles and reduced single-photo bias | Contradictory references average into an unstable person |
| Character LoRA | Recurring whole character/style | Base-specific and easily entangles outfit/background |
| Native video LoRA | Temporal appearance/motion | Expensive and can memorize camera/action |
| First/last frames | Endpoint identity and composition | Does not specify a physically valid path |
| Multiple keyframes | Shot structure and periodic reanchoring | Conflicting anchors create morphs/frozen motion |
| Driving/reference video | Pose, expression, timing | Performer/body mismatch and limited scene freedom |
| Persistent 3D asset | Geometry, proportions, camera, wardrobe | Upfront modeling/rigging/lookdev cost |
| Post face swap | Final facial likeness | Cannot fix wrong skull, hair, body, costume, or gait |

### Character bible

Include front/three-quarter/profile/rear turnaround, face close-ups, expressions and mouth states, full-body proportions, hair, skin, scars, jewelry, wardrobe layers, shoes, props, canonical colors/materials, voice, posture, gait, gestures, and a "must not change" list.

Generate all keyframes for a sequence before animating them. Reject identity outliers while they are still images. Do not allow a drifted generated frame to become the only reference for the next shot.

## 2. Long Video Is Several Problems

"Long" can mean:

- No architectural frame limit.
- Seamless adjacent chunks.
- Stable subject appearance over minutes.
- Persistent geometry and object state after occlusion/revisit.
- Narrative and causal coherence across shots.
- Faster-than-playback streaming.

Modern research increasingly solves the first two. It does not reliably solve all six.

### Technique families

| Technique | Mechanism | Strength | Failure |
|---|---|---|---|
| Naive continuation | Feed last frame(s) into next I2V call | Available everywhere, bounded memory | Exposure bias, motion reset, drift |
| Sliding/overlap co-denoising | Denoise overlapping temporal windows jointly | Smooth local joins | Local agreement is not global memory |
| FreeNoise/Gen-L-Video | Correlated noise and windowed attention | Tuning-free longer outputs | Repetition, weak distant constraints |
| FIFO/rolling diffusion | Frames occupy different denoising stages in a queue | Constant active memory | Old context disappears |
| Causal DiT/KV cache | Generate chunks autoregressively | Streaming and long continuation | Cache growth or forgotten history |
| Self-rollout training | Train on model-generated histories | Reduces train/inference mismatch | Does not eliminate accumulated error |
| Recurrent memory tokens | Compress history to fixed latent state | Constant memory | Rare details are overwritten |
| Retrieval memory | Retrieve relevant old frames/KV/entity patches | Better recurrence after gaps | Wrong retrieval and growing external store |
| Sparse keyframes/hierarchy | Plan global anchors, fill intervals | Parallel and globally directed | Bad anchors contaminate all descendants |
| Shot editorial pipeline | Generate independent reviewed shots | Best production control | Requires asset/state management |
| 3D/world memory | Store camera/depth/geometry/object state | Better revisitation and control | Becomes a world-model/rendering pipeline |

### Important papers and systems

- [Gen-L-Video](https://arxiv.org/abs/2305.18264): temporal co-denoising across overlapping windows.
- [FreeNoise](https://arxiv.org/abs/2310.15169): tuning-free noise rescheduling and local attention.
- [StreamingT2V](https://arxiv.org/abs/2403.14773): short-term context plus first-chunk appearance anchoring.
- [FIFO-Diffusion](https://arxiv.org/abs/2405.11473): queue-based diagonal denoising with constant active memory.
- [Video-Infinity](https://arxiv.org/abs/2406.16260): distributed clip parallelism and sparse/global context.
- [Progressive Autoregressive VDM](https://arxiv.org/abs/2410.08151): progressive noise windows and minute-scale demonstrations.
- [CausVid](https://arxiv.org/abs/2412.07772): causal student and few-step generation.
- [Self Forcing](https://arxiv.org/abs/2506.08009): trains on autoregressive self-rollouts.
- [Rolling Forcing](https://arxiv.org/abs/2509.25161): rolling multi-noise generation for distilled causal DiTs.
- [Self-Forcing++](https://arxiv.org/abs/2510.02283): supervision on segments sampled from long student rollouts.
- [Helios](https://github.com/PKU-YuanGroup/Helios): open causal long-video direction with author-reported H100 speed.

Claims such as "infinite" usually mean constant-memory execution without a hard stop, not infinite identity or narrative consistency. Claims in frames must be converted using actual playback FPS and qualified by resolution, steps, GPU count, decode/upscale, and whether speed includes all pipeline stages.

## 3. Practical 2-10 Minute Architecture

### Planning state

Maintain explicit records for:

- Immutable character and object IDs.
- Appearance, costume, injury/dirt, possession, and relationship state.
- Locations and spatial relations.
- Timeline and completed events.
- Camera, screen direction, lens/framing, lighting, and shot grammar.
- Dialogue/audio timing.

### Visual anchors

- Canonical multi-view references.
- Location plates or persistent 3D sets.
- Start/end frame pairs.
- Sparse action keyframes.
- Pose, depth, masks, camera path, or motion reference where needed.

### Generation choices

- Continuous camera move: causal/rolling or 3D-guided generation.
- Controlled action: pose/driving video or keyframe interpolation.
- Dialogue: recorded performance/avatar plus dedicated lip sync.
- Location/time change: deliberate cut, not a forced morph.
- Difficult transition: first/last-frame interpolation with motion guidance.
- Recurring hero: persistent asset or character-specific adapter.

### Review before memory

Do not feed an unreviewed chunk into future context. Before acceptance, check identity, required entities, body/contact geometry, boundary pose/velocity, camera/depth plausibility, stagnation/repetition, and worst-frame quality.

## 4. Editing Existing Video

### Broad resynthesis versus precise masks

- Runway Aleph, Luma Modify/Ray3, Kling edit, and VACE can perform broad natural-language transformations.
- SAM2 plus ProPainter/content-aware fill is safer for object removal because pixels outside the reviewed mask remain source pixels.
- VACE masked V2V is a strong open route for replacement/insertion.
- Conventional matte + generated background + composite is safest for background replacement.
- DaVinci/After Effects tracked grading is safer than generative relighting for modest lighting changes.

Research foundations include [Tune-A-Video](https://arxiv.org/abs/2212.11565), [FateZero](https://arxiv.org/abs/2303.09535), [Video-P2P](https://arxiv.org/abs/2303.04761), [TokenFlow](https://arxiv.org/abs/2307.10373), [Rerender A Video](https://arxiv.org/abs/2306.07954), and [AnyV2V](https://arxiv.org/abs/2403.14468). Modern native video models generally improve temporal behavior, while these older methods remain useful conceptual and reproducibility baselines.

Current frontier editing increasingly represents invariants explicitly through masks, RGBA layers, depth, normals, tracks, camera rays, clean/reference latents, and before/after geometry rather than relying on prose alone.

## 5. Frontier Architecture

### Diffusion transformers and flow matching

The dominant stack compresses video with a causal/spatiotemporal VAE, patches latents into spacetime tokens, and uses a large transformer conditioned on text, images, video, audio, masks, or geometry. Flow matching/rectified flow and distillation reduce sampling steps and enable faster drafts. They do not themselves solve object permanence or physics.

Key references:

- [DiT](https://arxiv.org/abs/2212.09748)
- [Flow Matching](https://arxiv.org/abs/2210.02747)
- [Rectified Flow](https://arxiv.org/abs/2209.03003)
- [Sora technical report](https://openai.com/index/video-generation-models-as-world-simulators/)
- [CogVideoX](https://arxiv.org/abs/2408.06072)
- [HunyuanVideo](https://arxiv.org/abs/2412.03603)
- [Wan](https://arxiv.org/abs/2503.20314)
- [LTX-Video](https://arxiv.org/abs/2501.00103)

### Tokenizers

Higher video compression reduces attention cost and permits longer/higher-resolution clips, but destroys faces, fingers, text, small objects, contacts, and precise audio-event timing. Tokenizer quality and latent learnability are as important as transformer parameter count.

### Unified multimodal generation

Closed systems increasingly accept text, image, video, and audio references in one context and generate synchronized audiovisual output. This changes the interface from one-shot prompting to iterative direction. Closed vendors usually disclose too little to determine whether this is one monolithic network or orchestrated specialists.

### 3D/4D and camera control

Explicit camera rays, trajectories, depth, tracks, SMPL, meshes, NeRFs, and 3D Gaussian representations allow previs, motion transfer, reshooting, and novel views. The limitation is hallucinated unseen geometry: a visually navigable result is not necessarily metrically correct.

### World models

Action-conditioned systems such as Genie, GameNGen, Cosmos, and newer world generators can stream plausible environments. They remain unreliable simulators because causality, object state, contacts, conservation laws, multiple agents, and return-to-view geometry fail despite visual realism.

## 6. Evaluation

No single score is sufficient. Use non-compensatory gates.

| Concern | Useful evidence | Caveat |
|---|---|---|
| Face identity | ArcFace similarity, track coverage, low percentile/worst frame, confusion margin | Detection failures can hide the worst frames |
| Whole subject | DINOv2 crops, silhouette, pose, body proportions | Not an identity verifier |
| Temporal stability | Flow-warp residual, LPIPS/tLP, feature drift, flicker | Low motion can game consistency |
| Lip sync | SyncNet offset, LSE-D/LSE-C, valid speaking windows | Does not score teeth, identity, or acting |
| Motion | RAFT/TAPIR tracks, velocity/acceleration/jerk, keypoints | Flow fails on blur, cuts, reflections, deformation |
| Prompt/edit | Atomic predicates, CLIP/ViCLIP, detectors, human review | CLIP is weak on count, relation, negation, order |
| Distribution quality | FVD, VBench, MovieGenBench-like protocols | Model-level, not individual delivery acceptance |
| Long range | Log-spaced anchor comparisons, entity/state table, reappearance tests | Requires full-sequence review |

Report median, fifth percentile, minimum/worst reviewed frame, failure count/duration, track coverage, and longest stable interval. An excellent mean must not compensate for five identity-collapse frames.

### Human review

- Blind model names and normalize playback/compression/audio.
- Review full speed, half speed, and frame-by-frame around flags.
- Rate identity, consistency, motion, sync, preservation, artifacts, prompt/edit fidelity, and aesthetics separately.
- Include profiles, occlusion, hands, speech, fast motion, low light, cuts, and re-entry.
- Record retries and candidate-selection policy.
- Require absolute acceptance in addition to pairwise preference.

## 7. Production Rule

Generate uncertainty at the edges of the pipeline, but keep identity, timing, geometry, editorial state, color, audio, provenance, and approvals in deterministic systems.

For short low-revision shots, all-generative workflows are efficient. For recurring actors, exact products, interactions, long form, and high revision load, hybrid live-action/3D/compositing workflows remain more reliable and often cheaper after reusable assets are amortized.
