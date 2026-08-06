# Local, Hosted, and Ollama

## 1. Open Video Model Map

| Family | Main role | Official/reference hardware | Practical position |
|---|---|---|---|
| [Wan2.2](https://github.com/Wan-Video/Wan2.2) | T2V, I2V, unified TI2V, speech-to-video, character animation/replacement | A14B scripts cite 80 GB; TI2V-5B cites 24 GB and under 9 min for 5s 720p on a 4090 | Broadest current open ecosystem; Apache 2.0; large models need rental/offload |
| [Wan2.1](https://github.com/Wan-Video/Wan2.1) | Mature T2V/I2V/VACE ecosystem | 1.3B reference peak is about 8.19 GB | Important exact-8-GB target only after FP8/offload |
| [HunyuanVideo 1.5](https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5) | Modern 8.3B T2V/I2V and super-resolution | Official minimum around 14 GB with offload | Good quality-to-size; inspect geographic/commercial license restrictions |
| [LTX-Video](https://github.com/Lightricks/LTX-Video) | Fast T2V/I2V, keyframes, extension, V2V controls | 2B distilled/Q8 has credible 8 GB workflows | Best iteration speed on constrained hardware; checkpoint licenses vary |
| [LTX-2](https://github.com/Lightricks/LTX-2) | Joint audio-video, retake, keyframes, V2V, LoRA | Large current models; FP8/offload supported | Production-rich controls; commercial threshold/license terms matter |
| [CogVideoX](https://github.com/zai-org/CogVideo) | Mature T2V/I2V and training stack | 2B can fit around 5 GB optimized; 5B INT8 can load near 7 GB with severe offload | Reproducible but usually behind newer models in quality/speed |
| [FramePack](https://github.com/lllyasviel/FramePack) | Progressive long I2V with bounded context | Official minimum 6 GB; 13B; >30 GB download | Genuinely low-VRAM, but slow and host-RAM sensitive |
| [VACE](https://github.com/ali-vilab/VACE) | Unified reference, V2V, masked edit, pose/depth control | 1.3B 480p is constrained-local route; 14B needs more | Best broad open editing vocabulary |
| [Mochi](https://github.com/genmoai/mochi) | Older 10B T2V baseline | Official stack about 60 GB; community lower | Mature research baseline, not default constrained choice |
| [AnimateDiff](https://github.com/guoyww/AnimateDiff) | SD motion modules and controllable stylized animation | SD1.5 variants fit comfortably in 8 GB | Strong low-cost control ecosystem; lower native fidelity/consistency |
| [Stable Video Diffusion](https://huggingface.co/stabilityai/stable-video-diffusion-img2vid-xt) | Short I2V | Fits under 8 GB with chunking/offload | Dependable older short animation tool, limited text control |
| Helios/MAGI/SkyReels/Self-Forcing | Causal or long-form generation | Often 24 GB to H100-class reference paths | Important frontier; distinguish bounded execution from durable coherence |
| NVIDIA Cosmos/world models | Action/physics-conditioned simulation | Model-dependent workstation to datacenter | Not interchangeable with cinematic T2V |

## 2. Exactly 8 GB NVIDIA VRAM

### Recommended order

1. **LTX-Video 2B distilled or Q8** for fastest useful T2V/I2V iteration.
2. **FramePack/FramePack-F1** for longer progressive I2V where waiting is acceptable.
3. **Wan2.1 1.3B FP8** for a more modern conventional T2V path.
4. **AnimateDiff/AnimateLCM** for controllable stylized output.
5. **SVD-XT** for short deterministic I2V.
6. Use CogVideoX 2B or 5B INT8 only for compatibility/reproducibility needs.
7. Treat 13B/14B GGUF/FP8 block-offloaded models as overnight experiments, not the default.

### Evidence-based expectations

| Workflow | 8 GB status | Representative evidence | Host requirements |
|---|---|---|---|
| FramePack | Designed for 6 GB | Official RTX 4090: 2.5 s/frame, 1.5 with TeaCache; 3060/3070 laptops estimated 4-8x slower | 32 GB RAM workable, 64 GB preferred; fast NVMe; 30+ GB model download |
| LTX 2B Q8/distilled | Usable | Official repo cites community 720x480x121 under 1 minute on RTX 4060 8 GB | 32 GB RAM recommended; Ada benefits from Q8/FP8 kernels |
| Wan2.1 1.3B | Usable after quantization | BF16 reference is 8.19 GB and therefore does not safely fit exact 8 GB | CPU T5/offload, FP8-scaled weights, tiled VAE, 32 GB RAM |
| AnimateDiff SD1.5 | Comfortable | 512-class, 16-frame context and sliding windows are established | 16-32 GB RAM |
| SVD-XT | Comfortable with offload | 25 frames, VAE decode chunks and UNet chunking | 16 GB RAM usually enough |
| CogVideoX 5B INT8 | Technically loads | Upstream optimized footprints near 7 GB, but sequential offload can take tens of minutes | 32+ GB RAM, tiled VAE |
| Wan/Hunyuan 13-14B | Loads only through aggressive ecosystem optimizations | GGUF/FP8/block/disk offload claims exist; no strong general 8 GB speed baseline | 64 GB RAM and NVMe strongly preferred |

FramePack is the clearest example of why VRAM alone is misleading. The official project supports a one-minute 13B video in 6 GB, but generation remains seconds per frame and community results vary sharply with RAM and paging. TeaCache, SageAttention, BnB, and GGUF can also change outputs; the maintainer recommends fast settings for drafts and full diffusion for finals.

### Sensible 8 GB stack

```text
current ComfyUI
LTX 2B distilled FP8/Q8
Wan2.1 1.3B FP8-scaled
Wan/VACE 1.3B for constrained edits
AnimateDiff Evolved + AnimateLCM
SVD-XT
PyTorch SDPA or tested FlashAttention
TeaCache only for drafts
FFmpeg for deterministic media operations
```

Recommended machine:

- 32 GB system RAM for LTX/Wan; 64 GB for FramePack or large offload.
- Fast NVMe with 100-150 GB free if exploring several model families.
- Disable unnecessary GPU-accelerated desktop/browser workloads during inference.
- Preserve model/checkpoint hashes and exact workflow JSON.

## 3. Optimization Techniques

| Technique | Saves | Cost/risk |
|---|---|---|
| FP8 scaled weights | Roughly halves BF16 weight storage | Best kernels on Ada/newer; raw FP8 can lose quality |
| INT8/Q8 | Weight memory | Kernel/model dependent; often good for LTX |
| GGUF Q4-Q8 | Large DiT weight memory | Activations/VAE still need memory; backend is evolving |
| NF4/BitsAndBytes | Parameter memory | Does not quarter activations; may be slower |
| CPU/model offload | VRAM | PCIe transfer overhead |
| Sequential/block offload | Large VRAM reduction | Can become extremely slow |
| Disk offload | RAM as well as VRAM | Last resort; NVMe-bound |
| Tiled/chunked VAE | Decode peak memory | Seams/flicker or slower decode if poorly configured |
| FlashAttention/SDPA | Exact attention memory/speed | Integration must actually use the kernel |
| SageAttention | Attention speed/memory | Quantized attention can alter output |
| TeaCache/MagCache | Denoiser compute | Threshold-dependent quality and motion changes |
| Distillation/fewer steps | Large speed gain | Lower diversity/detail or model-specific artifacts |

Optimize in this order: offload text/vision encoders, keep the denoiser resident if possible, use model-level CPU offload, tile the VAE, then use block offload. Disk offload is a compatibility path, not a good interactive workflow.

## 4. CPU-Only Feasibility

| Task | CPU verdict | Notes |
|---|---|---|
| FFmpeg resize/composite/keying/encoding | Practical, often real-time | Conventional operations are the CPU baseline |
| ONNX face swap | Practical offline; possibly real-time on strong CPUs | Cache detections/embeddings and process face ROIs |
| Wav2Lip-class lip sync | Practical offline | ONNX deployments report near-real-time ranges, but hardware-dependent |
| Piper/Kokoro TTS | Practical, often real-time | Fixed voices and less expressivity |
| Small ASR/faster-whisper | Practical | Quantized CPU benchmarks are much stronger than video generation |
| Neural interpolation/upscale | Offline | OpenVINO/ORT paths exist; HD throughput varies greatly |
| Modern video diffusion | Technically possible, operationally poor | No strong official x86 timing; expect long jobs, not interaction |

Do not confuse CPU offload with CPU-only inference. DirectML, Vulkan/NCNN, MPS, and Core ML can use a GPU or neural accelerator.

## 5. Ollama and Ollama Cloud

Ollama's documented chat schema accepts text plus `images`. It has no documented MP4 input field and no text-to-video, image-to-video, video-to-video, inpainting, or interpolation endpoint.

Use Ollama for:

- Storyboards, shot lists, prompt expansion, edit decisions, and renderer selection.
- Captioning sampled frames, OCR, camera/action analysis, and rough continuity review.
- Tool calls to allowlisted ComfyUI, Diffusers, FFmpeg, storage, and job APIs.
- Structured local planning and searchable transcripts/shot metadata.

Do not use Ollama as:

- A diffusion/video runtime.
- A general cloud GPU rental.
- A host for arbitrary Wan/Hunyuan/LTX checkpoints or ComfyUI custom nodes.

Recommended architecture:

```text
source media -> FFprobe/FFmpeg shot and frame extraction -> Ollama VLM analysis
-> Ollama planner/tool call -> validated renderer profile
-> ComfyUI/Diffusers/vendor API -> generated clips
-> FFmpeg assembly -> sampled-frame critic -> accept or bounded retry
```

Ollama Cloud remotely runs selected language/vision models through Ollama's API. It does not turn the service into a media renderer. Cloud model retirement is also documented, so orchestration must support model substitution.

## 6. Fine-Tuning Characters and Styles

### Choose the least expensive adaptation that solves the problem

| Method | Use | Data | Problem |
|---|---|---|---|
| Reference/identity adapter | One-off person or subject | 1-12 images | Face-centric or weak whole-body memory |
| Textual inversion | Lightweight concept token | 3-5 images | Too little capacity for demanding identity |
| Character LoRA | Recurring character/style | Often 10-50 diverse images plus optional clips | Can bind identity to outfit/background/pose |
| Native video LoRA | Appearance plus temporal behavior | Diverse short clips | Expensive and easy to learn camera/action bias |
| Motion LoRA/module | Reusable motion in supported architecture | Many diverse actors/scenes | Not generic across all DiTs |
| Full/partial tuning | New domain/capability | Hundreds-thousands of clips | Cost, forgetting, memorization |

Current training tools include [Musubi Tuner](https://github.com/kohya-ss/musubi-tuner), [diffusion-pipe](https://github.com/tdrussell/diffusion-pipe), [AI Toolkit](https://github.com/ostris/ai-toolkit), [Hugging Face finetrainers](https://github.com/huggingface/finetrainers), [DiffSynth-Studio](https://github.com/modelscope/DiffSynth-Studio), and official LTX/CogVideoX trainers.

### Hardware reality

- 8 GB: narrow LTX 2B or Wan 1.3B experiments at tiny buckets; not serious modern video training.
- 16-24 GB: small-model LoRA and compromised 5B/14B experiments.
- 48 GB: practical 14B LoRA tier at moderate frame/resolution buckets.
- 80 GB: recommended general rental for Wan/Hunyuan/LTX-2 training and validation.

Resolution and frame count dominate memory more than LoRA rank. Start at 384-512p and 17-33 frames, validate the concept, then increase duration/resolution.

### Character dataset guidance

- Include face close-up, half-body, and full-body views.
- Include frontal, three-quarter, profile, up/down, expressions, hands, and moderate occlusion.
- Vary clothing, scene, camera distance, and lighting if they should remain prompt-controllable.
- Do not train on hundreds of adjacent near-duplicate frames.
- Caption visible mutable attributes, action direction, camera motion, framing, environment, and lighting.
- Hold out a different recording session for evaluation.
- Save frequent checkpoints and test several LoRA strengths with fixed prompts/seeds.

For motion, vary actor, wardrobe, background, and camera while keeping the target action stable. Otherwise the adapter learns a person-in-a-room rather than transferable motion.
