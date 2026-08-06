# Runnable AI Video Examples

These source-only adapters orchestrate external tools; no model, custom node, checkout, media, or Python package is bundled. "Free" means no per-generation API fee when the user qualifies under the applicable software and weight licenses; it does not promise a no-fee commercial license in every revenue or use scenario. It can still require hardware you own, electricity, storage, and substantial review time. Public Hugging Face Spaces and Colab-style GPUs are capacity-limited services, may queue or disappear, and are not guaranteed to remain available or free.

Use only cleared face, body, and voice material. Record consent scope and source/model provenance, inspect every shot, and do not treat a face/body/voice match as proof of consent. Before production, check the upstream **application license and model/checkpoint license separately**, including transitive face-analysis, pose, parsing, TTS voice, and restoration models.

Commands below run from this directory and default to network-free dry runs where an adapter could execute an external generator. Placeholder paths must already exist.

## Use-Case Matrix

| Original use case | Runnable route and exact command | Typical hardware | Contract and status here |
|---|---|---|---|
| Face swap in an existing video | `python3 tools/run-free-video-tool.py facefusion --checkout /opt/FaceFusion --input refs/source-face.png --input input.mp4 --output out.mp4` | NVIDIA GPU recommended; CPU is much slower | Inputs: consented face image + target video. Output: swapped video. Adapter dry-run tested; model inference not tested. |
| Full video creation, T2V | `python3 tools/run-free-video-tool.py wan22-t2v --checkout /opt/Wan2.2 --model /models/Wan2.2-T2V-A14B --prompt "cleared fictional scene" --output shot.mp4` | 14B path generally needs high-VRAM GPU(s) or slow offload; use ComfyUI quantized/smaller workflows for 8 GB | Input: prompt/checkpoint. Output: short video. Adapter dry-run tested; inference not tested. |
| Full video creation, I2V | `python3 tools/run-free-video-tool.py wan22-i2v --checkout /opt/Wan2.2 --model /models/Wan2.2-I2V-A14B --input keyframe.png --prompt "camera moves forward" --output shot.mp4` | High-VRAM GPU(s); quantized ComfyUI alternatives vary | Input: cleared keyframe + prompt. Output: short video. Adapter dry-run tested. |
| Direct local I2V on an 8 GB-targeted path | `python3 tools/run-diffusers-svd.py --model /models/stable-video-diffusion-img2vid-xt --image keyframe.png --output svd.mp4` | CUDA GPU; CPU offload plus decode chunks target constrained VRAM, but 8 GB success is system/version dependent and slow | Explicit local Diffusers model only; `local_files_only=True` and offline environment enforced on execution. Dry-run/preflight tested; model inference not tested. |
| Existing-video editing | `python3 tools/run-free-video-tool.py vace --checkout /opt/VACE --model /models/VACE --input edit-input.mp4 --prompt "change only the reviewed masked area" --output edit.mp4` | 1.3B routes can fit smaller GPUs; 14B is high-memory | Input: upstream-prepared VACE source/control video. Output: edited video. CLI shape is conservative and must be checked against the pinned checkout; adapter tested only. |
| Whole-body motion transfer/replacement | After the official preprocessing step: `python3 tools/run-free-video-tool.py wan22-animate --checkout /opt/Wan2.2 --model /models/Wan2.2-Animate --input /work/process_results --animate-mode replacement --output body.mp4` | High-memory 14B workflow and preprocessing | Input: upstream-preprocessed directory derived from a cleared driving video + character reference. Output: candidate animation/replacement. Adapter tested only; preprocessing, composite, and review are still required. |
| Lip sync/dubbing | `python3 tools/run-free-video-tool.py musetalk --checkout /opt/MuseTalk --input musetalk-job.yaml --output /work/musetalk-results --manifest musetalk-run.json` | About 4-8 GB VRAM practical; upstream dependencies vary | Input: upstream MuseTalk 1.5 YAML referencing cleared video/audio. MuseTalk writes named results under `/work/musetalk-results/v15/`; the manifest records that upstream-managed directory rather than claiming an exact file. Adapter dry-run tested. |
| Local CPU narration | `python3 tools/run-free-video-tool.py piper --executable piper --model /models/voice.onnx --input narration.txt --output narration.wav` | CPU; voice dependent | Input: UTF-8 text passed with Piper's `--input-file`. Exact WAV output uses `--output-file`. Adapter tested; synthesis not tested. |
| Long I2V generation UI | `python3 tools/run-free-video-tool.py framepack --checkout /opt/FramePack --manifest framepack-run.json` | Upstream documents 6 GB minimum on tested RTX 30/40/50 series; long runs remain slow and storage-heavy | Launches the upstream local Gradio UI only with `--execute`; outputs are upstream-managed under the checkout's `outputs/`. FramePack may download missing models when launched. Launcher dry-run tested. |
| Long editorial assembly | `python3 tools/plan-scenes.py whisper.json plan.json --media master.wav`; then `python3 tools/assemble-scenes.py plan.json final.mp4 --fallback-video source.mp4 --master-audio master.wav --manifest assembly.json --filter-script assembly.ffmpeg` | CPU; ffmpeg encoding speed varies | Whisper JSON to contiguous plan, then exact trimmed/normalized timeline. Planner/command construction tested; ffmpeg execution is opt-in via `--execute`. |
| Consistent characters | `python3 tools/create-character-pack.py configs/character-pack-input.example.json character-pack.json` | CPU | Inputs: consent metadata and local reference paths. Output: SHA-256 provenance pack; performs no biometric inference. Logic tested. Reinject references per shot. |
| LTX/Wan/SVD/AnimateDiff/VACE in ComfyUI | `python3 tools/submit-comfyui-workflow.py workflow-api.json --overrides configs/comfyui-overrides.example.json --manifest submission.json --dry-run` | Model/workflow dependent: roughly 8 GB to multi-GPU | Input: user-exported API workflow and explicitly allowlisted overrides. Output: request/output manifest. Dry-run/allowlist tested; no workflow is bundled. |
| Capacity-limited public Space | `python3 tools/invoke-gradio-space.py OWNER/SPACE`; invoke only after schema review: `python3 tools/invoke-gradio-space.py OWNER/SPACE --api-name /predict --args-json '["value"]' --execute` | Remote capacity chosen by Space owner | Dry-run prints request and performs no import/network. `--execute` lazily requires `gradio_client`; availability/terms are not guaranteed. |

All `run-free-video-tool.py` commands print a JSON run contract and do nothing by default. `--manifest FILE` persists the argv, audited revision, working directory, and exact or upstream-managed output contract. Add `--execute` only after confirming the checkout matches the audited revision in [the command audit](UPSTREAM-COMMAND-AUDIT.md). The adapter does not download models, although launched upstream applications such as FramePack may do so.

## Upstreams And Licenses

Recheck these at the exact revision and weight file used. A permissive application license does not grant rights to every downloaded model or input likeness.

| Route | Upstream | Application license | Model/checkpoint license |
|---|---|---|---|
| FaceFusion | <https://github.com/facefusion/facefusion> | OpenRAIL-AS at audited revision; this is not GPL-3.0 | Varies by selected swapper, detector, recognizer, and restorer; audit each model card, especially InsightFace-derived assets |
| MuseTalk | <https://github.com/TMElyralab/MuseTalk> | MIT at audited revision | Project states released MuseTalk weights may be used commercially, but DWPose, face parsing, detection, and other dependencies require separate checks |
| FramePack | <https://github.com/lllyasviel/FramePack> | Apache-2.0 at audited revision | Check FramePackI2V_HY, HunyuanVideo components, Flux Redux image encoder, and any F1/community model terms separately |
| Wan2.2 / Animate | <https://github.com/Wan-Video/Wan2.2> | Apache-2.0 at audited revision | Official repository says its released models use Apache-2.0; Animate preprocessing models and community checkpoints still require separate checks |
| VACE | <https://github.com/ali-vilab/VACE> | Apache-2.0 at audited revision | Official model table lists Apache-2.0 for Wan VACE and RAIL-M for the LTX-based checkpoint; annotators and preprocessors remain separate |
| Piper | <https://github.com/OHF-Voice/piper1-gpl> | GPL-3.0 for the maintained OHF-Voice application; older archived implementations differ | Every voice has its own model card/license; do not assume all voices permit the same uses |
| ComfyUI | <https://github.com/Comfy-Org/ComfyUI> | GPL-3.0 at audited canonical repository; custom nodes differ | LTX, Wan, SVD, AnimateDiff, and VACE weights each retain separate licenses; workflow availability is not a license grant |
| Diffusers SVD adapter | <https://github.com/huggingface/diffusers> | Diffusers is Apache-2.0 | SVD-XT uses the Stability AI Community License, including its revenue threshold, registration, attribution, AUP, and use restrictions; recheck current terms |
| LTX-Video | <https://github.com/Lightricks/LTX-Video> | Check repository license at pinned revision | Check each LTX checkpoint/model card, including community quantizations |
| Stable Video Diffusion | <https://github.com/Stability-AI/generative-models> | Check repository software license | Stability AI Community/model license applies to weights; it is not identical to the code license |
| AnimateDiff | <https://github.com/guoyww/AnimateDiff> | Check repository license | Motion modules, Stable Diffusion base model, LoRAs, and VAEs each need separate review |
| Gradio client / chosen Space | <https://www.gradio.app/docs/python-client/introduction> | Gradio client's license | Each Space, model, and dependency has independent terms; public execution is not guaranteed |

## Planner And Assembly Contracts

`plan-scenes.py` accepts standard Whisper JSON with `segments[].start`, `end`, and `text`. Supply exactly one of `--audio-duration SECONDS` or `--media FILE`; media duration uses preflighted `ffprobe`. It creates a contiguous timeline, aligns nominal grid cuts to nearby phrase gaps, retains a final partial scene, and computes `clips_needed`.

Edit each plan scene's `prompt` and `generated_clips`. Paths may list multiple clips for a long scene. `assemble-scenes.py` probes every generated clip, allocates as much as available without crossing the scene boundary, fills any remainder from the fallback at the correct master-timeline offset, and applies exact `trim`, dimensions, sample aspect ratio, and FPS normalization before concatenation. It refuses an existing output and uses an argv list, never a shell. Manifest mode still requires `ffmpeg`/`ffprobe` preflight and writes a small filter script; `--execute` performs the encode.

## Direct Offline Diffusers SVD

Use a dedicated environment because current Diffusers/Torch/CUDA packages are large and may conflict with other tools. Install packages manually in that environment; this repository does not install or pin them. Place a complete SVD-XT Diffusers directory, including `model_index.json` and the requested `fp16` variant, on local storage before running:

```bash
python3 tools/run-diffusers-svd.py \
  --model /models/stable-video-diffusion-img2vid-xt \
  --image keyframe.png \
  --output svd.mp4
```

Dry-run validates local paths and prints the contract without importing Torch, Pillow, Transformers, or Diffusers. `--execute` sets `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`, loads with `local_files_only=True`, resizes the image to SVD's 1024x576 input, enables model CPU offload, decodes two frames at a time, and exports 25 frames at 7 fps. Those settings target an 8 GB CUDA machine but do not guarantee fit or acceptable speed across GPU, driver, Torch, attention backend, and package versions. Diffusers code is Apache-2.0; the SVD-XT weights are under the separate Stability AI Community License.

## Coverage And Limitations

Runnable here means the adapter can validate inputs and construct or execute a verified local command; it does not mean model inference was run in this repository.

| Use case | Coverage |
|---|---|
| Face swap | Runnable adapter for FaceFusion; no bundled face models or automatic consent decision |
| Full T2V/I2V | Runnable Wan2.2 adapters and direct offline SVD-XT I2V; no bundled weights |
| Existing-video editing | Runnable VACE low-level inference adapter for already prepared controls; mask/control preprocessing remains upstream-specific |
| Whole-body change/motion | Runnable Wan2.2-Animate inference after official preprocessing; final compositing remains production work |
| Lip sync | Runnable MuseTalk 1.5 adapter; complete multilingual dubbing remains the staged recipe below |
| Local voice | Runnable Piper narration; cloning-capable Kokoro/Qwen3-TTS/CosyVoice paths remain recipe-only because their interfaces, checkpoint terms, and consent requirements vary |
| Long video | Runnable FramePack launcher and deterministic scene assembler; long-range identity/narrative coherence is not guaranteed |
| Consistent characters | Runnable provenance pack plus recipe-level reference reanchoring; no biometric inference or universal identity-consistency model |
| Other researched model families | Generic ComfyUI adapter only; users must supply a reviewed API workflow and licensed nodes/models |
| Public Spaces/Colab | Generic opt-in Gradio adapter only; no named unofficial Space and no promise of free capacity, uptime, queue length, privacy, or future pricing |

## Local Dubbing Recipe

There is intentionally no fake monolithic dubbing command. Use explicit reviewed artifacts:

1. Optional separation: source video/audio -> dialogue stem + music/effects stem with [Demucs](https://github.com/facebookresearch/demucs). Check application and selected model terms.
2. ASR/alignment: dialogue stem -> timestamped segments/words/speakers with [faster-whisper](https://github.com/SYSTRAN/faster-whisper) or [WhisperX](https://github.com/m-bain/whisperX). Keep the JSON as provenance.
3. Translation/adaptation: timestamped text -> approved target-language lines with speaker IDs and target durations. Human-review names, numbers, tone, and overlaps.
4. Speech: approved lines -> one WAV per segment. Fixed local narration can use the Piper profile above. [Kokoro](https://github.com/hexgrad/kokoro), [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS), and [CosyVoice](https://github.com/FunAudioLLM/CosyVoice) are alternatives; check code and every voice/checkpoint license separately. Voice cloning requires explicit scoped voice consent.
5. Timing/remix: fitted WAV segments + retained room tone/music/effects -> dubbed master WAV, with a timing manifest. Avoid destructive speed changes and review overlaps.
6. Lip retargeting: dubbed WAV + source video -> MuseTalk inference YAML -> retargeted clips. Split at cuts and review profiles, occlusion, teeth, identity, and sync.
7. Final assembly: place accepted clips in the structured scene plan and use `assemble-scenes.py` with the dubbed master audio.

## Character Continuity

Copy the character-pack input fixture to a production-specific JSON, point it at cleared images, and record immutable traits separately from mutable wardrobe. The generated pack uses absolute reference paths and SHA-256 hashes so changes are detectable. It does not calculate face embeddings, identify people, train a model, or establish consent. Store the actual consent record securely outside this source tree and reanchor every shot to reviewed canonical references rather than chaining an unreviewed generated frame.

## Historical Reference

`missioncontrol-reference/` contains sanitized, explicitly non-runnable excerpts from the sibling prototype and its provenance record. It contains no media, generated plans, credentials, machine paths, or working ElevenLabs visual API call. The runnable replacements are the tools in this directory.
