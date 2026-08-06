# Landscape and Decisions

## 1. Method Taxonomy

AI video work now spans several different tasks. Treating all of them as text-to-video creates poor technical and purchasing decisions.

| Family | Typical input | Output behavior | Best use | Main weakness |
|---|---|---|---|---|
| Text-to-video | Prompt | Invents every frame | Concepts, inserts, new shots | Weak exact identity and source control |
| Image-to-video | Prompt + first/reference image | Animates a visual anchor | Character/product shots | Drift after pose changes or occlusion |
| Keyframe/interpolation | Start/end or multiple frames | Fills temporal intervals | Planned transitions and blocking | Can morph between incompatible anchors |
| Video-to-video | Source video + prompt/reference | Resynthesizes a shot | Style, wardrobe, environment, broad edits | Changes unrequested details |
| Masked video editing | Source + tracked mask + prompt/reference | Alters a selected region | Object removal/replacement | Mask and disocclusion quality dominate |
| Face swap | Source identity + target footage | Replaces aligned face region | Preserve performance and plate | Profiles, occlusion, seams, checkpoint rights |
| Motion/performance transfer | Character + driving video | Transfers pose/expression/timing | Actor/character animation | Body mismatch, contact, background drift |
| Audio-driven avatar | Image/video + speech | Generates mouth, face, sometimes body | Presenters and dialogue | Less source preservation and determinism |
| 3D/avatar rendering | Rigged asset + animation/camera | Deterministic render | Recurring character and long-form | Higher setup and art cost |
| Editorial long-form | Script + assets + many short shots | Assembles reviewed clips | Multi-minute stories | Production management, not one-click generation |

## 2. Subscription and API Products

The table emphasizes stable distinctions rather than claiming a permanent quality ranking. Current prices were checked where official public pages exposed them; account-gated plans should be verified at checkout.

| Product | Strengths | Useful controls | Current verified anchors | Cautions |
|---|---|---|---|---|
| [Runway](https://runwayml.com/pricing) | Broad creative suite, Gen-4.5 generation, Aleph editing, Act-Two performance transfer, third-party models | References, I2V, V2V, natural-language editing, performance video | Annual-equivalent Standard $12/mo, Pro $28, Max $76; Gen-4.5 uses 12 credits/s | Consumer terms/data handling and model-specific rights need review; credits expire/roll over by plan |
| [Google Veo/Flow](https://deepmind.google/models/veo/) | Strong cinematic generation, native audio, ingredients/references, Flow scene workflow | First/last frame, asset/style references, extension, camera controls | Vertex pricing is public; consumer plan pricing varies by region | Closed model; consumer Gemini/Flow data controls differ from Vertex/Workspace contracts |
| [Luma Ray3.2](https://lumalabs.ai/api) | Dense production control, V2V, up to 16 keyframes, motion/performance tracking, HDR/EXR | Keyframes, pose/depth/normals/trajectory/face signals, reframe, extension | 5s T2V/I2V: $0.15/$0.30/$1.20 at 540p/720p/1080p; V2V costs more | Regular app/API and provisioned no-train terms differ; native source limits apply |
| Kling | Strong reference, motion-control, audio, consumer workflow | Multi-reference subjects, start/end frames, video/reference editing | Current public price table was not reliably readable | Region and model restrictions; verify commercial rights and privacy at purchase |
| Seedance | Strong multimodal reference and audio-video generation | Text/image/video/audio references | Commonly available through aggregators and creative suites | Direct availability, model identity, and region differ by route |
| [Pika](https://pika.art/pricing) | Fast social effects, swaps, additions, frames, talking subjects | Effects, first/end frames, short V2V | Annual-equivalent Standard $8/mo, Pro $28, Fancy $76 on checked page | Less suited to inspectable production masks and persistent characters |
| [Adobe Firefly](https://www.adobe.com/products/firefly/features/ai-video-generator.html) | Premiere/After Effects integration and Content Credentials | First/last frames, style/structure reference, Generative Extend | Pricing is region/plan dependent; recheck current checkout | Adobe's own model terms differ from partner models available inside Firefly |
| [MiniMax/Hailuo API](https://platform.minimax.io/docs/guides/pricing-paygo) | Low-cost short generation and subject reference | T2V/I2V, first/last frame, camera commands | Public pay-as-you-go table available | Less general editing; consumer plan/retention terms require separate review |
| [ElevenLabs Image & Video](https://elevenlabs.io/docs/overview/capabilities/image-video) | One interface feeding ElevenCreative Studio and audio stack | Many third-party generation, edit, lip-sync, and upscale models | Paid plan required for video | It is largely a model marketplace/orchestration layer, not an ElevenLabs visual foundation model |

Commercial model limits change rapidly. As a representative checked snapshot, Runway Gen-4.5 is short-clip oriented, Luma Ray3.2 supports 5/10-second T2V/I2V and up to 20-second V2V, and ElevenLabs' catalog lists several models reaching roughly 10-20 seconds. These are not claims of semantic consistency for the full duration.

### Selection by commercial need

- Choose **Runway** for a broad integrated creative tool and general editing/performance transfer.
- Choose **Google Flow/Veo** for high-end cinematic ideation, native audio, and ingredient/reference workflows.
- Choose **Luma** for explicit keyframe, signal conditioning, V2V, HDR, and EXR-oriented production workflows.
- Choose **Kling/Seedance** when reference-driven characters, motion, or native audio performs best in a bake-off.
- Choose **Adobe** when the handoff to Premiere/After Effects and provenance is more valuable than the absolute newest model.
- Use **Pika/PixVerse-style products** for effects-heavy social output, not high-control final VFX.
- Use **HeyGen, Tavus, D-ID, Captions, or Sync** for presenters, localization, or avatars rather than open-scene cinematic generation.

## 3. Hosted Open Models

Hosted open weights bridge consumer subscriptions and self-managed GPUs.

| Route | Best for | Control | Operational tradeoff |
|---|---|---|---|
| [fal](https://fal.ai/pricing) | Fast access to open and closed endpoints; LoRA-capable Wan routes | Medium-high by endpoint | Endpoint defaults and catalog change quickly |
| [Replicate](https://replicate.com/pricing) | Reproducible public models and custom Cog containers | Medium-high | Shared queue/cold boot; inspect model-specific hardware and schema |
| [Together](https://www.together.ai/pricing) | One API spanning several video providers | Medium | Less bring-your-own video-LoRA control on turnkey endpoints |
| [RunPod public endpoints](https://www.runpod.io/pricing) | Low-cost fixed model endpoints | Medium | Public endpoint implementation is provider-controlled |
| [Comfy Cloud](https://www.comfy.org/cloud/pricing) | Managed ComfyUI graphs, imported models/LoRAs on higher tiers | High within supported nodes | Curated custom-node environment; subscription economics require utilization |
| [Modal](https://modal.com/pricing) | Autoscaled custom Diffusers/Comfy workers | Very high | Engineering and cold-start/model-cache work |
| [RunPod Pods/Serverless](https://docs.runpod.io/serverless/pricing) | Cheapest raw control for sustained jobs | Very high | You secure, cache, update, and monitor the stack |
| [Hugging Face Endpoints](https://huggingface.co/docs/inference-endpoints/support/pricing) | Dedicated private endpoint/custom containers | Very high | Scale-up takes time and dedicated rates exceed marketplace Pods |

Hosted open weights usually win when exact checkpoints, custom LoRAs, deterministic seeds, private/VPC processing, batch automation, or model portability matter. Subscriptions win when usage is intermittent and the interface, asset manager, prompting tools, and support save more labor than raw compute.

## 4. Economics

The correct unit is **cost per accepted deliverable**, not advertised cost per generated second.

Define:

```text
D = delivered seconds
L = average accepted shot length
N = ceil(D / L)
A = attempts per accepted shot
G = N * A
t = GPU hours per attempt
p = API price per attempt
r = rental price per GPU-hour
u = billed utilization
```

```text
API compute = G * p
Rental compute = r * (G * t + startup/download/encode time) / u
```

Then add setup labor, recurring operator/QC labor, storage, egress, subscriptions, retries, failed jobs, and opportunity cost. For an already-owned GPU, its purchase price is sunk; count electricity, wear, storage, maintenance, and blocked workstation time.

For a five-second shot at three attempts per accepted result:

| Attempt price | Raw compute per accepted shot |
|---:|---:|
| $0.25 | $0.75 |
| $0.60 | $1.80 |
| $1.25 | $3.75 |
| $2.00 | $6.00 |

For a three-minute film cut into 36 five-second accepted shots, three attempts each means 108 billable generations before keyframes, continuity repairs, face/hands, lip sync, audio, upscale, grade, and QC. Human work often dominates.

### Buy versus API versus rent

- Fewer than a few dozen irregular generations per month: use an API or subscription trial.
- Predictable high usage in one creative suite: compare subscription credits with equivalent API attempts and credit expiry.
- Hundreds of homogeneous open-model attempts: benchmark a 24-48 GB rental.
- Custom character LoRA, private source footage, or exact reproducibility: rent or self-host.
- Existing 8 GB GPU: use it for preprocessing, face/lip work, previews, small models, and finishing; do not force every frontier generation through it.

## 5. Recommended Workflows by Use Case

### Face swap

```text
shot split -> face track -> identity assignment -> one-shot/trained swap
-> occlusion and semantic masks -> restrained restoration -> color/grain composite -> QC
```

Use a generic swapper first. Train a person-specific Faceswap/DeepFaceLab-style model only for a recurring hero identity where setup and data cleanup are justified.

### Whole-body replacement

```text
camera/plate analysis -> body/face/occluder tracks -> clean plate
-> motion recovery or driving video -> generated/CG replacement foreground
-> contact/shadow/reflection passes -> composite -> shot-specific repair
```

Use Wan2.2-Animate or a commercial reference/motion-control system for candidate pixels. Use 3D/mocap for exact contacts, camera changes, long duration, and many revisions.

### Short generated clip

```text
one-shot brief -> approved first/end/reference frames -> cheap candidates
-> final generation -> trim unstable handles -> conventional audio/color/QC
```

Do not ask a five-second model to solve several shots, a character arc, typography, dialogue, and a complex action at once.

### Same character over 5-10 minutes

```text
character bible -> audio/animatic lock -> persistent identity asset or LoRA
-> approved keyframes per shot -> short I2V/reference generations
-> identity/body repair -> sequence continuity review -> edit/color/audio
```

For an exact protagonist, use a persistent 3D actor or recorded performance as the structural source of truth and let diffusion change appearance selectively.

### Efficient long-form video

Classify shots before generating:

- Reusable deterministic shots: live action, avatar, or 3D.
- Low-risk generative shots: landscapes, transitions, abstract inserts.
- Hero VFX: previs + 3D/compositing + selective generation.
- Stock/archive/graphics: conventional editorial.

Lock audio and animatic timing first. Generate only unique expensive seconds. Defer upscale, interpolation, denoise, and final mix until picture is stable.

## 6. Rights, Privacy, and Provenance

This is operational guidance, not legal advice.

- Obtain specific consent for face, body, voice, persistent embeddings/models, intended scripts, channels, territories, duration, and third-party access.
- Clear copyright and performer rights for every source image, video, recording, music track, logo, and reference.
- Review four separate licenses: application code, checkpoint/model, source/training/reference assets, and output/likeness rights.
- Treat face embeddings and voiceprints as sensitive impersonation credentials, even when a jurisdiction does not classify every image as biometric data.
- Prefer local/private deployment or a contractual no-training/ZDR route for confidential footage.
- Keep source hashes, consent IDs, model/checkpoint versions, prompts, seeds, generation IDs, edit history, and final output hashes.
- Use visible/audible disclosure where viewers could be misled and preserve [C2PA Content Credentials](https://spec.c2pa.org/specifications/specifications/2.4/index.html) where possible.

The EU AI Act Article 50 transparency duties apply from **2 August 2026**, with only a narrow provider-side extension for certain previously marketed systems. The Commission states that provider machine-readable marking and deployer human-perceivable deepfake disclosure are separate duties. See the [official Article 50 FAQ](https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act).
