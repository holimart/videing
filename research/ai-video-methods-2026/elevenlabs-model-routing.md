# ElevenLabs Model Routing and Alternative Sources

Research snapshot: **30 July 2026**

## 1. Answer

Yes. Most image, video, lip-sync, avatar, and upscale models visible in ElevenLabs can be obtained from their original provider or another authorized gateway. ElevenLabs is primarily a creative interface and orchestration layer for these visual models, not their foundation-model developer.

This creates useful purchasing choices, but three different claims must not be confused:

1. **Same family:** both routes say "Kling" or "Wan." This is weak evidence.
2. **Same service version:** both routes identify the same product, such as Kling 3.0 Pro or LTX-2.3 Fast. This is better, but wrappers and controls may differ.
3. **Same artifact and pipeline:** checkpoint/revision, precision, sampler, prompt transformation, safety layer, upscale, audio path, and effective parameters are pinned. This is the strongest parity and is uncommon for closed models.

The practical default is:

- Use **ElevenLabs** when its voices, audio generation, lip sync, Studio timeline, Flows, shared assets, and one credit pool save creative labor.
- Use the **first-party model provider** for production APIs, full controls, lifecycle notices, enterprise terms, and direct support.
- Use **fal, Replicate, Runware, Krea, or Together** when one API, rapid model comparison, custom LoRAs, or a better retention feature is more valuable than a direct contract.
- Use **local/open weights** when privacy, exact versioning, LoRA training, or reproducibility matters most.

## 2. What ElevenLabs Actually Offers

The checked [ElevenLabs Image & Video catalog](https://elevenlabs.io/docs/overview/capabilities/image-video) documents approximately **50 visual model entries**:

- 27 video generation, editing, retake, or motion models.
- 15 image generation/editing models.
- 7 lip-sync/avatar models.
- 1 upscaler.

No entry is documented as an ElevenLabs-developed visual foundation model. ElevenLabs' own value is the Image & Video playground, Avatars, ElevenCreative Studio, Flows, templates, asset history, and integration with its proprietary audio models.

Important platform limits:

- Image & Video is beta; Flows is alpha.
- Video generation requires a paid plan.
- The exact visual-model credit cost is shown before generation but is not published as a stable per-model table. See the [official cost explanation](https://help.elevenlabs.io/hc/en-us/articles/41121058357137-How-much-does-Image-Video-cost).
- No public ElevenLabs image/video generation API was found. Avatars and programmatic Flow execution are described as planned rather than currently available.
- Enterprise Model Approvals are an administrative allowlist, not a legal, privacy, license, or security review. Region/provider restrictions still apply.
- Some Seedance, Kling, Seedream, Wan, and OmniHuman routes are unavailable in the United States through ElevenLabs.

## 3. Complete Video Routing Matrix

"Direct" means the original provider's application or API where verified. "Alternate" means another credible hosted route. It does not guarantee identical settings or output.

| ElevenLabs entry | Original provider | Direct route | Credible alternate routes | Recommendation |
|---|---|---|---|---|
| Seedance 2.0 | ByteDance Seed | BytePlus/Volcengine ModelArk | Runway, fal, Replicate verified ByteDance namespace, Runware, Krea, Together | Use first-party or fal/Runway API; ElevenLabs is US-restricted and UI-only |
| Seedance 1.5 Pro | ByteDance Seed | BytePlus/Volcengine | Replicate; provider availability varies | Verify exact model and region; do not use unaffiliated Seedance domains |
| Seedance 1 Pro | ByteDance Seed | BytePlus/Volcengine | fal, Replicate, Together | Compare 5s 1080p pricing and reference controls |
| Kling 3.0 | Kuaishou/Kling AI | Kling app/developer platform | fal, Replicate `kwaivgi`, Runware, Krea | Direct/fal for API; ElevenLabs is US-restricted |
| Kling O3 | Kuaishou/Kling AI | Kling platform | Runware and provider-dependent routes | Confirm whether endpoint is O3/Omni generation, not base 3.0 |
| Kling O3 Edit | Kuaishou/Kling AI | Kling platform | fal, selected gateways | Requires source video and references; not equivalent to generation |
| Kling O1 | Kuaishou/Kling AI | Kling platform | fal/Replicate/Runware/Krea depending mode | Check whether video references are exposed |
| Kling O1 Edit | Kuaishou/Kling AI | Kling platform | fal and selected gateways | Check source-audio preservation and reference count |
| Kling 2.6 | Kuaishou/Kling AI | Kling platform | fal, Replicate, Runware, Magnific | Audio and silent prices differ |
| Kling 2.5 | Kuaishou/Kling AI | Kling platform | fal, Replicate, Runware, Magnific | Older silent route; often cheapest Kling option |
| Kling 2.6/3.0 Motion Control | Kuaishou/Kling AI | Kling platform | fal, Replicate, selected gateways | Character image + driving video; up to 30s only in certain modes |
| Google Veo 3.1 | Google | Google Flow/Gemini; Google Cloud API | Runway, fal, Replicate, ElevenLabs | Use Google Cloud for confidential production and direct enterprise terms |
| Veo 3.1 Fast | Google | Google consumer/cloud | Runway, fal, Replicate | Direct Google usually has best feature/price clarity |
| Veo 3.1 Lite | Google | Google consumer/cloud preview route | ElevenLabs; limited gateway coverage | Preview/security limitations need review |
| Sora 2 / Pro | OpenAI | OpenAI Videos API until 24 Sep 2026 | ElevenLabs temporary UI route | Do not start a new dependency; no confirmed route survives sunset |
| Runway Gen-4.5 | Runway | Runway Creative and Dev API | Replicate official `runwayml`; ElevenLabs | Direct Runway API offers exact public price and current lifecycle |
| Runway Gen-4 Turbo | Runway | Runway Creative/API | Replicate official route; ElevenLabs | Runway says image input is required; ElevenLabs documents T2V, a parity conflict |
| Runway Gen-4 Aleph | Runway | Deprecated direct API | Replicate and ElevenLabs may still list legacy route | Stop new use; direct sunset is 30 Jul 2026 |
| Runway Aleph 2.0 | Runway | Runway Creative/API | Replicate official route | Prefer this current editor; ElevenLabs did not document it |
| Runway Act-Two | Runway | Runway Creative/API | ElevenLabs UI | Direct route exposes clearer performance controls and limits |
| LTX Audio-to-Video | Lightricks | LTX API | fal partner route; open LTX-2.3 pipelines | Direct/fal for API; local for exact pipeline and keyframes |
| LTX 2 Pro/Fast | Lightricks | Deprecated LTX-2 API | ElevenLabs/fal legacy routes | Migrate to LTX-2.3 by 15 Aug 2026 |
| LTX 2 Retake | Lightricks | LTX API pipeline | fal; open LTX Retake pipeline | It is a service pipeline, not a standalone checkpoint |
| Wan 2.5 | Alibaba | Alibaba Model Studio | fal, Replicate, RunPod, ElevenLabs | Closed commercial model; not downloadable Wan2.2 |
| Wan 2.6 | Alibaba | Alibaba Model Studio | fal, Replicate, RunPod, ElevenLabs | Direct/fal/Replicate for API; ElevenLabs is US-restricted |

### Current versions missing or lagging in ElevenLabs

- Alibaba already documents **Wan2.7**, while ElevenLabs lists Wan2.5 and 2.6.
- LTX direct has moved to **LTX-2.3**; ElevenLabs' named Pro/Fast entries still describe LTX-2-era services.
- Runway direct has **Aleph 2.0**; ElevenLabs documents legacy Gen-4 Aleph.
- OpenAI Sora 2/Pro is scheduled for API removal on **24 September 2026** with no announced replacement.

This illustrates why first-party lifecycle documentation should be the source of truth.

## 4. Closed Commercial Versions Versus Open Weights

### Wan

Do not equate commercial Wan2.5/2.6/2.7 with downloadable Wan2.2.

- Official open weights currently cover Wan2.1, Wan2.2, S2V, Animate, and specialized releases.
- Wan2.5 introduced native/generated audio in the commercial service.
- Wan2.6 added stronger references, audiovisual behavior, and multi-shot controls.
- Wan2.7 adds broader current commercial controls.
- No official downloadable 2.5/2.6/2.7 checkpoints were found.

Open Wan2.1/2.2 can be sourced from [Wan-AI](https://huggingface.co/Wan-AI), ModelScope, ComfyUI, Diffusers, fal, Together, RunPod, Replicate, or self-hosting. Their Apache 2.0 terms do not license the later proprietary commercial weights.

### LTX

The labels "Pro" and "Fast" are service tiers, not disclosed checkpoint filenames.

- Legacy LTXV 0.9.x has open 2B/13B checkpoints.
- LTX-2 has open 19B artifacts but its managed API is being retired.
- Current LTX-2.3 has open 22B artifacts, FP8/NVFP4 variants, upscalers, and IC-LoRAs.
- ElevenLabs does not disclose checkpoint, revision, precision, sampler, or quantization.

Current LTX self-hosted weights use the LTX-2 Community License. The official license, not marketing shorthand, controls; organizations near the stated revenue threshold or competitive-use restrictions need direct legal review.

## 5. First-Party Price Anchors

Prices are volatile list-price examples, not a claim of equal quality or settings.

| Model/route | Checked public anchor |
|---|---:|
| Runway Gen-4.5 API | $0.12/output second |
| Runway Gen-4 Turbo API | $0.05/output second |
| Runway Aleph 2.0 API | $0.28/input second, minimum applies |
| Runway Act-Two API | $0.05/output second, minimum applies |
| Veo 3.1 direct 720p/1080p | $0.20/s silent, $0.40/s with audio |
| Veo 3.1 Fast 720p | $0.08/s silent, $0.10/s with audio |
| Veo 3.1 Lite 720p | $0.03/s silent, $0.05/s with audio |
| LTX-2.3 Fast 1080p | $0.06/output second |
| LTX-2.3 Pro 1080p | $0.08/output second |
| LTX-2.3 A2V/Retake 1080p | $0.10/input second |
| Alibaba Wan2.6/2.7 Singapore 720p | $0.10/output second |
| Alibaba Wan2.6/2.7 Singapore 1080p | $0.15/output second |
| fal Kling 3.0 Pro | About $0.112/s silent, $0.168/s audio |
| fal Kling Edit/Motion Control | About $0.168/s |
| OpenAI Sora 2 720p until sunset | $0.10/output second |
| OpenAI Sora 2 Pro | $0.30-$0.70/s depending resolution |

ElevenLabs does not publish visual-model credits per second. Subscription credits are shared with audio and the live UI quote depends on model, duration, resolution, and variation count. A proper comparison must record that quote for a fixed test matrix.

## 6. Lip-Sync and Avatar Routing

| ElevenLabs entry | Direct/provider route | Other route | Scope |
|---|---|---|---|
| Creatify Aurora | Creatify UI/API | ElevenLabs | Still image + audio; expressive visible body/gestures |
| VEED Fabric | VEED product; public API points to fal | fal | Still-image avatar with face/head/hands/body motion |
| HeyGen Avatar 4 | HeyGen UI/API | ElevenLabs | Still/photo avatar; direct API exposes more motion controls |
| Sync 3 | Sync direct API | ElevenLabs | Existing video or supported still workflow; difficult profiles/occlusion |
| Sync Lipsync 2 Pro | Sync direct API | ElevenLabs | Source-video face/mouth retargeting with upscale path |
| OmniHuman 1.5 | ByteDance research/commercial integrations | ElevenLabs and selected providers | Full-body/multi-character research capability; ElevenLabs exposes a subset |
| VEED Lipsync | VEED/fal | ElevenLabs | Existing video + replacement audio; mouth/face edit |

Direct providers usually expose clearer speaker targeting, motion prompts, expressiveness, duration, webhook, and consent-registration controls. ElevenLabs is convenient when the source audio or voice already exists there.

Open/local substitutes are not identical models:

- MuseTalk 1.5: low-memory source-video lip retargeting.
- LatentSync: slower diffusion-based high-resolution face/lip editing.
- LivePortrait/Ditto: talking-head motion.
- Wan2.2-S2V, EchoMimic, LongCat: audio-driven body/scene generation.

## 7. Image and Keyframe Routing

| ElevenLabs family | Direct source | Other credible routes | Video-production role |
|---|---|---|---|
| GPT Image 2/1.5 | OpenAI Images/Responses API | Runway and selected gateways | Precise edits, text, compositing, keyframes |
| Nano Banana family | Google Gemini/Cloud after exact model-ID confirmation | Runway, Krea, other Google-authorized routes | Fast reference assets, characters, typography |
| Seedream 4/4.5/5 Lite | BytePlus ModelArk | Runway, fal/Replicate/provider-dependent routes | High-resolution references and action keyframes |
| FLUX.2 Pro | Black Forest Labs API | fal, Replicate, Runware, Krea | Character/product reference expansion |
| FLUX.1 Kontext Pro | Black Forest Labs API | fal, Replicate, Krea | Controlled edits to approved frames |
| Runway Gen-4 Image/Turbo | Runway API | Replicate official route | Cinematic storyboards and Runway-video anchors |
| Kling O1 Image | Kling platform | Krea/selected gateways | Reference-driven cinematic keyframes |
| Krea 2 Medium/Large | Krea API and open artifacts where available | ElevenLabs | Art direction and hero frames; direct route exposes more controls |

Persist approved character sheets and keyframes outside every provider. Store the actual provider model ID, effective version, references, prompt, seed where exposed, and output hash.

## 8. Topaz Is Not Product-Equivalent

ElevenLabs' "Topaz Upscale" is a simplified cloud operation with 1x-4x scaling and selected video frame-rate conversion. It is not feature-equivalent to Topaz Video, Photo, Gigapixel, or the Topaz API.

Topaz direct products expose named models, denoise, deblur, stabilization, interpolation, face recovery, HDR, detailed output controls, and local rendering. ElevenLabs does not identify which Topaz model/version it invokes or whether it applies additional preprocessing.

- Use local Topaz for confidential masters; Topaz states local files stay on the workstation.
- Use direct Topaz API when exact model and retention details matter.
- Use ElevenLabs Topaz only when workflow convenience outweighs model transparency.

## 9. Gateway Comparison

| Gateway | Main advantage | Main risk | Best use |
|---|---|---|---|
| [fal](https://fal.ai/pricing) | Broad current video catalog, explicit schemas, LoRAs, custom deployments | 30-day JSON storage by default; CDN media needs expiry/ACL configuration; aliases/fallback | Fast API integration and latest models |
| [Replicate](https://replicate.com/pricing) | Official publisher namespaces, immutable version hashes, custom Cog models | Community-model provenance and model-specific terms | Reproducibility and custom deployments |
| [Runware](https://runware.ai/pricing) | Broad catalog, strong `creator:family@version` identifiers, exact request costs | Upstream/provider and URL controls still require review | Unified low-cost media routing |
| [Krea](https://www.krea.ai/docs/) | Excellent creative UI plus API, custom styles | Web/API credits differ; ZDR is model-specific | Shared artist/developer workflow |
| [Together](https://www.together.ai/pricing) | Open models, batch, dedicated endpoints, optional ZDR | Video schemas/LoRA coverage vary | Open-model and multi-modal infrastructure |
| Runway API/router | Curated catalog, transparent credit conversion | Router deliberately substitutes models; direct model IDs can sunset | Consolidated premium generation |
| Comfy Cloud | Full workflow graphs and imported LoRAs | Cloud API is experimental; Partner Nodes have third parties | Managed ComfyUI experimentation |
| Hugging Face Providers | Consolidated provider routing without markup | Router-over-router ambiguity in automatic mode | Open-model discovery and portability |
| Segmind/WaveSpeed | Large catalogs and workflows | More due diligence on exact upstream and retention | Cost-sensitive experimentation |
| PiAPI | Broad catalog and account-pool options | High chain-of-custody/model-identity risk | Non-sensitive prototypes only after verification |

### Retention examples

- fal stores JSON request input/output for 30 days by default. `X-Fal-Store-IO: 0` disables JSON storage, while media needs a separate lifecycle and ACL header. Its docs state CDN files otherwise use configurable retention and URLs can be public.
- Replicate removes API prediction inputs, outputs, files, and logs after one hour by default. Web predictions remain indefinitely until deleted.
- Runway output URLs expire after roughly 24-48 hours and must be copied to durable storage.
- Provider-level ZDR must cover the selected third-party model, not merely the gateway's own models.

## 10. Why the Same Name Can Produce Different Results

Gateways can alter:

- Model snapshot or unannounced upstream alias.
- Standard, Pro, Fast, Mini, Flash, or distilled tier.
- Prompt enhancement/translation and negative prompts.
- Seed exposure and default randomization.
- Sampler, steps, guidance, safety tolerance, and retries.
- Input crop, resize, compression, frame rate, and audio preprocessing.
- Post-upscale, interpolation, denoise, watermark, and transcoding.
- Moderation and regional provider selection.
- Reference count, duration, resolution, or source-video limits.

Require each production record to store:

```text
gateway and contracting entity
upstream publisher
gateway endpoint/model ID
upstream model/version or artifact hash
request schema version
effective parameters and any prompt enhancement
observed price
input/output hashes
retention and terms snapshot
```

Disable automatic model fallback or routers when regression-sensitive output matters. Pin Replicate version hashes, fal fallback behavior, Hugging Face provider, Runware version ID, and direct model rather than a quality/cost router.

## 11. Contract and Privacy Differences

A model name identifies technology, not the legal product being purchased. The route changes:

- Contracting party and available remedy.
- Whether the original model vendor is a subprocessor, licensor, API provider, or independent controller.
- Applicable acceptable-use and model terms.
- Commercial rights, attribution, and output assignment.
- IP indemnity.
- Training, moderation, logging, and retention.
- Region, residency, deletion, and incident commitments.
- C2PA/SynthID/watermark preservation.

For example, eligible direct Google Cloud use can have enterprise protections and qualified generative-AI indemnity that do not automatically pass through an aggregator. A gateway's deletion of its copy is insufficient if downstream caches, moderation queues, or model-provider storage are excluded.

Treat every combination as a separate legal SKU:

```text
channel + entity + plan + interface + model/version
+ region + data class + allowed use + terms date
```

## 12. Recommended Procurement Plan

1. Keep ElevenLabs as the audio/voice system of record if its TTS, cloning, dubbing, SFX, music, and Studio tools are valuable.
2. Use first-party Runway, Google Cloud, LTX, Alibaba, Kling, BFL, OpenAI, Sync, HeyGen, or Creatify APIs for any model that dominates production volume.
3. Bake off fal, Replicate, and Runware as general gateways; add Krea for artist-facing workflows.
4. Keep local ComfyUI/Diffusers for open Wan/LTX, LoRA, privacy, and reproducibility.
5. Do not begin dependencies on Sora 2, legacy Runway Aleph, LTX-2 API, or other announced sunsets.
6. Run fixed test packets through ElevenLabs and candidate routes using identical source assets and target settings.
7. Measure price per accepted output, controls exposed, p50/p95 latency, technical failure rate, moderation variance, identity/prompt quality, and hands-on correction time.
8. Archive terms and model IDs with each accepted asset.

### Fixed parity test

For each route, request:

- One 5-8 second T2V shot.
- One I2V shot from the same character frame.
- One first/last-frame transition where supported.
- One source-video edit.
- One motion/performance transfer.
- One source-video lip-sync clip.
- One 1080p-to-4K upscale.

Record the UI/API's actual model identifier and preflight quote. A visually similar result is not enough; inspect frame count, native versus upscaled resolution, audio, metadata/provenance, source preservation, and worst-frame identity.

## 13. Primary Sources

- ElevenLabs Image & Video catalog: https://elevenlabs.io/docs/overview/capabilities/image-video
- ElevenLabs visual cost explanation: https://help.elevenlabs.io/hc/en-us/articles/41121058357137-How-much-does-Image-Video-cost
- ElevenLabs Model Approvals: https://elevenlabs.io/docs/overview/administration/workspaces/model-approvals
- ElevenLabs terms: https://elevenlabs.io/terms-of-use
- ElevenLabs privacy: https://elevenlabs.io/privacy-policy
- Runway model catalog: https://docs.dev.runwayml.com/guides/models/
- Runway pricing: https://docs.dev.runwayml.com/guides/pricing/
- Runway API attribution: https://docs.dev.runwayml.com/usage/attribution/
- Google Veo: https://deepmind.google/models/veo/
- Google Cloud generative pricing: https://cloud.google.com/vertex-ai/generative-ai/pricing
- LTX current models: https://docs.ltx.video/models
- LTX API pricing: https://ltx.io/model/api/pricing
- LTX open model: https://huggingface.co/Lightricks/LTX-2.3
- Alibaba Model Studio pricing: https://www.alibabacloud.com/help/en/model-studio/model-pricing
- Wan open catalog: https://huggingface.co/Wan-AI
- Kling developer platform: https://klingai.com/global/dev
- fal retention and media controls: https://fal.ai/docs/documentation/model-apis/media-expiration
- Replicate retention: https://replicate.com/docs/topics/predictions/data-retention
- Replicate versions: https://replicate.com/docs/topics/models/versions
- Runware catalog: https://runware.ai/models
- Krea developer docs: https://www.krea.ai/docs/
- Together pricing: https://www.together.ai/pricing
