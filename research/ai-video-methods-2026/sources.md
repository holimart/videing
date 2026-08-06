# Sources and Research Notes

## Method

Twenty focused research streams covered commercial subscriptions, hosted open models, Ollama, open video families, exact-8-GB workflows, CPU inference, face swap, body replacement, character consistency, long video, video editing, lip sync, ElevenLabs, local speech, frontier research, fine-tuning, production workflow, law/provenance, evaluation, and economics.

Source preference:

1. Official documentation, model cards, repositories, laws, and regulator guidance.
2. Peer-reviewed papers or primary preprints with released code.
3. Reproducible project benchmarks and named hardware/configuration.
4. Detailed upstream issues/community reports, explicitly labeled as such.
5. Vendor marketing only for product capability claims, not objective quality.

Confidence rules:

- "Official minimum" means the project or vendor states it; it may use aggressive offload.
- "Loads" does not mean interactive or economical.
- Speed without model revision, resolution, frames, steps, precision, hardware, and included pipeline stages is not portable.
- Prices and terms are a 29 July 2026 snapshot and should be rechecked.
- "Open weights" does not mean OSI-open or commercially unrestricted.

## Primary Product Sources

- Runway pricing: https://runwayml.com/pricing
- Runway API pricing: https://docs.dev.runwayml.com/guides/pricing/
- Runway models: https://docs.dev.runwayml.com/guides/models/
- Runway terms: https://runwayml.com/terms-of-use
- Runway security: https://runwayml.com/data-security
- Google Veo: https://deepmind.google/models/veo/
- Google Flow model matrix: https://support.google.com/flow/answer/16352836?hl=en
- Google Vertex generative pricing: https://cloud.google.com/vertex-ai/generative-ai/pricing
- Luma API capabilities/pricing: https://lumalabs.ai/api
- Luma video documentation: https://docs.lumalabs.ai/docs/video-generation
- Pika pricing: https://pika.art/pricing
- Adobe Firefly Video: https://www.adobe.com/products/firefly/features/ai-video-generator.html
- MiniMax video generation: https://platform.minimax.io/docs/guides/video-generation
- MiniMax pay-as-you-go pricing: https://platform.minimax.io/docs/guides/pricing-paygo
- ElevenLabs Image & Video: https://elevenlabs.io/docs/overview/capabilities/image-video
- ElevenLabs model catalog: https://elevenlabs.io/docs/overview/models
- ElevenLabs dubbing: https://elevenlabs.io/docs/overview/capabilities/dubbing

## Hosting and Infrastructure

- fal pricing: https://fal.ai/pricing
- Replicate pricing: https://replicate.com/pricing
- Replicate retention: https://replicate.com/docs/topics/predictions/data-retention
- RunPod pricing: https://www.runpod.io/pricing
- RunPod serverless pricing: https://docs.runpod.io/serverless/pricing
- Modal pricing: https://modal.com/pricing
- Modal cold starts: https://modal.com/docs/guide/cold-start
- Hugging Face endpoint pricing: https://huggingface.co/docs/inference-endpoints/support/pricing
- Hugging Face endpoint security: https://huggingface.co/docs/inference-endpoints/guides/security
- Comfy Cloud pricing: https://www.comfy.org/cloud/pricing
- Together pricing: https://www.together.ai/pricing
- Runware model catalog: https://runware.ai/models
- Krea developer documentation: https://www.krea.ai/docs/
- ElevenLabs visual cost explanation: https://help.elevenlabs.io/hc/en-us/articles/41121058357137-How-much-does-Image-Video-cost
- ElevenLabs Model Approvals: https://elevenlabs.io/docs/overview/administration/workspaces/model-approvals

## Ollama

- API: https://docs.ollama.com/api/introduction
- Vision: https://docs.ollama.com/capabilities/vision
- Tool calling: https://docs.ollama.com/capabilities/tool-calling
- Cloud: https://docs.ollama.com/cloud
- OpenAI compatibility: https://docs.ollama.com/api/openai-compatibility
- Source: https://github.com/ollama/ollama

## Open Video Models and Tools

- Wan2.2: https://github.com/Wan-Video/Wan2.2
- Wan2.1: https://github.com/Wan-Video/Wan2.1
- HunyuanVideo 1.5: https://github.com/Tencent-Hunyuan/HunyuanVideo-1.5
- LTX-Video: https://github.com/Lightricks/LTX-Video
- LTX-2: https://github.com/Lightricks/LTX-2
- LTX current API models: https://docs.ltx.video/models
- LTX API pricing: https://ltx.io/model/api/pricing
- CogVideoX: https://github.com/zai-org/CogVideo
- FramePack: https://github.com/lllyasviel/FramePack
- VACE: https://github.com/ali-vilab/VACE
- Mochi: https://github.com/genmoai/mochi
- AnimateDiff: https://github.com/guoyww/AnimateDiff
- Stable Video Diffusion: https://huggingface.co/stabilityai/stable-video-diffusion-img2vid-xt
- ComfyUI: https://github.com/Comfy-Org/ComfyUI
- Diffusers video guide: https://huggingface.co/docs/diffusers/main/en/using-diffusers/text-img2vid
- LightX2V low-resource guide: https://lightx2v-en.readthedocs.io/en/latest/deploy_guides/for_low_resource.html
- TeaCache: https://github.com/ali-vilab/TeaCache
- SageAttention: https://github.com/thu-ml/SageAttention
- FlashAttention: https://github.com/Dao-AILab/flash-attention

## Face, Body, Lip, and Audio

- FaceFusion: https://github.com/facefusion/facefusion
- Faceswap: https://github.com/deepfakes/faceswap
- InsightFace model licensing notice: https://github.com/deepinsight/insightface/tree/master/model_zoo
- SimSwap: https://github.com/neuralchen/SimSwap
- VividFace: https://github.com/deepcs233/VividFace
- LivePortrait: https://github.com/KlingAIResearch/LivePortrait
- MuseTalk: https://github.com/TMElyralab/MuseTalk
- LatentSync: https://github.com/bytedance/LatentSync
- Wav2Lip: https://github.com/Rudrabha/Wav2Lip
- SAM2: https://github.com/facebookresearch/sam2
- ProPainter: https://github.com/sczhou/ProPainter
- Robust Video Matting: https://github.com/PeterL1n/RobustVideoMatting
- Qwen3-TTS: https://github.com/QwenLM/Qwen3-TTS
- CosyVoice: https://github.com/FunAudioLLM/CosyVoice
- Chatterbox: https://github.com/resemble-ai/chatterbox
- F5-TTS: https://github.com/SWivid/F5-TTS
- Fish Speech: https://github.com/fishaudio/fish-speech
- OpenVoice: https://github.com/myshell-ai/OpenVoice
- Piper: https://github.com/OHF-Voice/piper1-gpl
- faster-whisper: https://github.com/SYSTRAN/faster-whisper
- Demucs: https://github.com/facebookresearch/demucs

## Editing and Long-Video Research

- TokenFlow: https://arxiv.org/abs/2307.10373
- Rerender A Video: https://arxiv.org/abs/2306.07954
- AnyV2V: https://arxiv.org/abs/2403.14468
- Gen-L-Video: https://arxiv.org/abs/2305.18264
- FreeNoise: https://arxiv.org/abs/2310.15169
- StreamingT2V: https://arxiv.org/abs/2403.14773
- FIFO-Diffusion: https://arxiv.org/abs/2405.11473
- Video-Infinity: https://arxiv.org/abs/2406.16260
- Progressive Autoregressive VDM: https://arxiv.org/abs/2410.08151
- CausVid: https://arxiv.org/abs/2412.07772
- Self Forcing: https://arxiv.org/abs/2506.08009
- Rolling Forcing: https://arxiv.org/abs/2509.25161
- Self-Forcing++: https://arxiv.org/abs/2510.02283
- Helios: https://github.com/PKU-YuanGroup/Helios

## Training

- Musubi Tuner: https://github.com/kohya-ss/musubi-tuner
- diffusion-pipe: https://github.com/tdrussell/diffusion-pipe
- AI Toolkit: https://github.com/ostris/ai-toolkit
- Hugging Face finetrainers: https://github.com/huggingface/finetrainers
- DiffSynth-Studio: https://github.com/modelscope/DiffSynth-Studio
- LTX trainer: https://github.com/Lightricks/LTX-Video-Trainer

## Evaluation, Provenance, and Law

- FVD: https://arxiv.org/abs/1812.01717
- VBench: https://github.com/Vchitect/VBench
- Movie Gen Bench: https://github.com/facebookresearch/MovieGenBench
- ArcFace: https://arxiv.org/abs/1801.07698
- LPIPS: https://github.com/richzhang/PerceptualSimilarity
- RAFT: https://github.com/princeton-vl/RAFT
- TAPIR/TAP-Vid: https://github.com/google-deepmind/tapnet
- SyncNet: https://github.com/joonson/syncnet_python
- C2PA 2.4: https://spec.c2pa.org/specifications/specifications/2.4/index.html
- EU AI Act Article 50 FAQ: https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act
- GDPR: https://eur-lex.europa.eu/eli/reg/2016/679/oj
- US Copyright Office AI work: https://www.copyright.gov/ai/
- TAKE IT DOWN Act: https://www.govinfo.gov/content/pkg/PLAW-119publ12/html/PLAW-119publ12.htm
- NIST synthetic-content risk report: https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-4.pdf

## Volatile Facts to Recheck Before Action

- Subscription and API prices, credit expiry, duration, resolution, and audio surcharges.
- Regional availability, especially US restrictions on some models.
- Whether a named endpoint is the original provider model or an aggregator-specific implementation.
- Consumer versus enterprise training/retention terms.
- Model/checkpoint license, including geographic and revenue thresholds.
- Public API lifecycle and deprecation notices.
- Open repository maintenance and whether promised code/weights actually shipped.
- Exact VRAM and runtime on the target GPU, driver, CUDA, precision, attention backend, frame count, and resolution.
