# People, Faces, Bodies, and Audio

## 1. Face Swapping Existing Video

### Practical choices

| Tool/method | Type | Strength | Weakness/license concern |
|---|---|---|---|
| [FaceFusion](https://github.com/facefusion/facefusion) | Maintained one-shot platform | Batch jobs, face selection/tracking, masks, many execution providers | Application license does not clear every downloaded model |
| Rope | Interactive one-shot GUI | Timeline correction, embeddings, masking, color matching | Repository/model licensing must be audited |
| ComfyUI ReActor | Graph workflow | Automation, face indexes, masking/restoration | Check InsightFace-derived weights separately |
| Deep-Live-Cam | Simple one-shot/live | Easy and active | Less shot-level control; AGPL application and model terms |
| [Faceswap](https://github.com/deepfakes/faceswap) | Identity-trained | Best recurring hero identity when data is good | Hours/days of preparation, training, cleanup |
| DeepFaceLab | Identity-trained legacy | Capable with expert workflow | Archived and increasingly difficult to maintain |
| SimSwap | Generic research model | Expression/pose preservation | Dormant stack and non-commercial checkpoint terms |
| VividFace/VFace/REFace | Diffusion research | Better temporal/occlusion direction | Slower, heavier, research readiness and license constraints |

Most popular one-shot systems are frame-independent. Their apparent temporal stability comes from deterministic inference, stable detection/alignment, tracking, and masks rather than a temporal generator.

### Quality hierarchy

1. Stable identity assignment and face tracking.
2. Diverse, sharp, consented reference images, including profiles.
3. Conservative semantic/occlusion masks for hair, glasses, mouth, hands, and microphones.
4. Stable crop/alignment and mask feathering.
5. Color, exposure, blur, grain, and compression matching.
6. Restrained restoration.
7. A better swap model.

Restorers such as GFPGAN and CodeFormer invent plausible details. They can alter identity, eyes, teeth, age, and skin and can increase frame-to-frame flicker. Restore only the face region and blend lightly.

### One-shot versus trained

Use one-shot when identities change often, turnaround matters, and footage is moderate resolution. Train a person-specific model when one identity recurs, hero close-ups justify manual data cleanup, and source pose/expression coverage can be collected. A trained model with poor profiles or alignments can still underperform a generic model.

### Face-swap production pipeline

```text
split at cuts -> detect and track all faces -> assign identity by reference
-> aligned swap -> semantic and occlusion matte -> stabilize matte
-> restore only if necessary -> color/blur/grain match -> full-frame composite
-> review profiles, speech, cuts, occlusion, and re-entry
```

Use multiple face references. Track foreground hands/glasses separately. Keep the target hair, ears, and neck unless performing an intentional head replacement.

## 2. Whole-Body and Actor Replacement

Pose-guided animation and literal actor replacement are different. Most human-animation systems regenerate the scene from a character image plus pose; they do not preserve the original plate.

### Current options

| Method | Best use | Availability/compute | Main limitation |
|---|---|---|---|
| [Wan2.2-Animate](https://github.com/Wan-Video/Wan2.2) | Open character animation and replacement | Official 14B code/weights; pose, face, background, mask conditions | High-memory model and substantial preprocessing; shot-level review required |
| [VACE](https://github.com/ali-vilab/VACE) | Masked swap/edit with pose/depth/reference | Open 1.3B/14B Wan-based paths | General editor, not strict persistent person identity |
| MimicMotion | Long pose-guided image animation | 16 GB-class documented paths; overlapping chunks | Regenerates scene and can drift |
| UniAnimate/UniAnimate-DiT | Long human animation | Research/non-commercial variants; DiT versions heavy | Identity/background drift and licensing |
| One-to-All Animation | Modern lightweight/large animation | 1.3B path documented on 16 GB T4 | Slow and still scene-generative |
| Champ/MagicAnimate/MusePose | Established pose/SMPL research | 16-28 GB typical | Older architectures, face/hands/background limitations |
| LivePortrait | Portrait motion/expression transfer | Fast, mature, near-real-time GPU path | Head/shoulder task, not full-body replacement |
| Autodesk Flow Studio | Video-to-CG scene and character workflow | Hosted production product | Requires CG asset, cleanup, render, composite |
| Mocap + Blender/Unreal/Maya | Exact recurring actor/creature | Highest setup, strongest control | Asset, rigging, cloth/hair, animation and comp labor |

Wan2.2-Animate is notable because replacement mode explicitly accepts a reference character, pose video, face video, background video, and mask video, and processes segments with previous-segment conditioning. It is the strongest open candidate generator for this task, not proof of unattended feature-film replacement.

### Best production strategy

1. Track performer, foreground occluders, camera, and ground/contact points.
2. Recover or supply motion through driving video, 2D/3D pose, or mocap.
3. Preserve or reconstruct a clean plate.
4. Generate/render only the replacement foreground when possible.
5. Restore original foreground holdouts.
6. Add contact shadows, reflections, interactive light, depth of field, motion blur, grain, and lens effects.
7. Check feet, hands, props, furniture contact, silhouette, body scale, eye line, cloth, hair, and re-entry.

Use SAM2/Cutie for object masks and MatAnyone/Robust Video Matting for alpha mattes, but expect manual correction around hair, transparency, motion blur, and crossings.

### Virtual try-on

Video try-on systems such as ViViD or CatV2TON change clothing more locally than generic body replacement. They remain vulnerable to hands, backs, loose garments, layers, logos, and exact fabric structure. Many prominent checkpoints are non-commercial. Exact wardrobe continuity still favors 3D cloth or conventional compositing.

## 3. Lip Sync and Talking People

### Three different tasks

- **Source-video dubbing:** preserve source body/head/camera and alter mouth/lower face.
- **Talking-head animation:** animate a still portrait or transfer a driving face/head performance.
- **Audio-driven body generation:** generate face, torso, hands, gestures, and sometimes scene motion.

| Model/product | Task | Hardware/speed evidence | Position |
|---|---|---|---|
| Wav2Lip | Source-video mouth retargeting | Lightweight, CPU/GPU feasible; 96x96 face crop | Robust historical baseline; pretrained use is non-commercial |
| [MuseTalk 1.5](https://github.com/TMElyralab/MuseTalk) | Source-video mouth retargeting | 30+ fps on V100 after prep; 4 GB laptop test took ~5 min for 8s; 256x256 face region | Best low-memory open starting point; code/model allow commercial use, dependencies still require audit |
| [LatentSync](https://github.com/bytedance/LatentSync) | Diffusion face/lip retargeting | v1.6 around 18 GB minimum; older 256px path around 8 GB | Better high-resolution face quality, much slower |
| [LivePortrait](https://github.com/KlingAIResearch/LivePortrait) | Driving-video portrait animation | Core path can be real-time on high-end GPUs | Excellent motion transfer; not audio-native or full body |
| Ditto | Audio-driven talking head | TensorRT real-time design | Lightweight streaming portrait path |
| SadTalker | Still image + audio | Consumer GPU, older stack | Accessible but not true articulated full-body generation |
| EchoMimic V2/V3 | Audio-driven head/semi/full body | V3 Flash cites 12 GB for 1.3B/768px | Expressive open avatar direction |
| InfiniteTalk/Wan S2V | Long/heavy audio-driven video | Wan 14B-class, offload/FP8 ecosystem | Full-frame expressive generation, not source preservation |
| LongCat Video Avatar | Long/multi-person audio-driven body | Large model and multi-GPU-oriented examples | Strong permissive modern research candidate |
| Sync Labs | Hosted source-video lip sync | 4K-oriented commercial service/model variants | Best escalation path for difficult profiles/occlusion |
| HeyGen/Captions | Hosted localization | Turnkey ASR/translation/voice/lip workflows | Lowest engineering, less control/privacy |
| Runway Act-Two | Driving performance transfer | Cloud, short-shot product | Body/hand/expression transfer from a filmed actor |

For localization, start with MuseTalk on easy shots and escalate profiles, obstructions, large close-ups, and hero shots to LatentSync or a hosted specialist. Full-body generators should not replace a mouth-retargeter where exact source performance must remain.

## 4. ElevenLabs: What Is Known

ElevenLabs publicly documents product behavior and API model IDs, not reproducible model architectures.

### Proprietary ElevenLabs capabilities

- `eleven_v3`: expressive TTS, multi-speaker dialogue, 70+ languages, 5,000-character requests.
- `eleven_multilingual_v2`: stable long-form TTS, 29 languages.
- `eleven_flash_v2_5`: low-latency TTS, 32 languages, vendor-stated ~75 ms excluding network/application latency.
- Instant and Professional Voice Cloning.
- Multilingual speech-to-speech voice changer.
- Dubbing, ASR/diarization/alignment orchestration, SFX, voice isolation, and music.
- ElevenCreative Studio and Ads Engine workflows.

No public weights, parameter counts, training recipe, cloning encoder, codec, vocoder, fine-tuning method, or local inference package were found for these ElevenLabs-owned models. Therefore they cannot be run locally unless ElevenLabs releases them.

### Visual offering

The [Image & Video beta](https://elevenlabs.io/docs/overview/capabilities/image-video) lists third-party models including Seedance, Kling, Veo, Sora, Runway, LTX, Wan, Sync, HeyGen, OmniHuman, and Topaz. It is useful orchestration and Studio integration, but those are not ElevenLabs-owned visual weights.

## 5. Local Alternatives to ElevenLabs

| Need | Local candidates | 8 GB/CPU position | License caution |
|---|---|---|---|
| Multilingual zero-shot TTS clone | Qwen3-TTS 0.6B, CosyVoice 3 0.5B, VoxCPM, XTTS | Small Qwen/Cosy models are credible 8 GB candidates; CPU speed often undocumented | Verify each checkpoint; Qwen/Cosy are comparatively permissive |
| Expressive English clone | Chatterbox Turbo/Nano | Small; Nano claims ~3x real-time on eight CPU cores without CPU detail | MIT; generated watermark behavior |
| Highest open research quality | Fish Speech S2, Higgs TTS | Large, H100/H200 benchmark territory, not 8 GB | Research/non-commercial terms common |
| Flow-matching cloning | F5-TTS | L20 RTF evidence is strong; likely 8 GB inference | Official weights are CC BY-NC |
| Tone-color/voice conversion | OpenVoice V2, RVC | Consumer GPU; RVC can be real-time after per-voice training | Model/data rights vary |
| Fixed CPU narration | Piper, Kokoro | Best CPU choices | No arbitrary cloning; Piper voices have individual terms |
| ASR | faster-whisper/WhisperX | Practical on CPU/8 GB GPU | Diarization/alignment dependencies |
| Separation | Demucs/MDX/UVR models | CPU offline or 3-7 GB GPU depending settings | Check model terms |
| Lip sync | MuseTalk | 4-8 GB practical | Audit DWPose/parser/detector dependencies |
| Music/SFX | AudioCraft/Stable Audio tooling | GPU preferred | Released weights often non-commercial or custom licensed |

### Local dubbing pipeline

```text
Demucs/MDX separation
-> faster-whisper ASR + word timestamps
-> diarization and speaker mapping
-> translation
-> duration-aware script adaptation
-> TTS/voice cloning per speaker
-> conservative time fitting
-> MuseTalk/LatentSync lip retargeting
-> room/reverb/loudness remix
-> subtitle and full-video QC
```

No single open package matches a managed dubbing service. Overlapping speakers, translation quality, timing, speaker mapping, room acoustics, and review remain separate engineering problems.

### Speech speed evidence caveat

Real-time factor is wall time divided by generated audio duration. Many vendor/project latency statements omit hardware, prompt length, warm-up, concurrency, codec, or network time. Portable evidence includes F5-TTS measurements on L20, VoxCPM measurements on RTX 4090, and faster-whisper's named CPU/GPU benchmarks. Treat bare "75 ms," "150 ms," or "real-time" claims as configuration-specific.

## 6. Consent and Security

- Verify and bind consent to every reusable face/voice model ID.
- Use liveness/nonce enrollment for high-value voices or avatars.
- Restrict model export, API key changes, bulk generation, and suspicious scripts.
- Keep raw media, embeddings, models, outputs, and consent records separated and encrypted.
- Offer emergency revocation and rapid takedown.
- Never infer that consent overrides a vendor's categorical restrictions on politicians, fraud, intimate content, or public figures.
- Do not use face/voice detector scores alone to establish authenticity or consent.
