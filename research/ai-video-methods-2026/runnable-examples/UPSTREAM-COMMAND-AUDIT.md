# Upstream Command Audit

Audit date: **30 July 2026**. The adapters target these exact upstream revisions. A different checkout may have a different interface; compare its `--help` or source before using `--execute`.

| Profile | Repository and audited revision | Verified interface/output evidence |
|---|---|---|
| `facefusion` | <https://github.com/facefusion/facefusion/tree/3f81a8a78454089d720b8f318a12ae1702c4633b> | `facefusion/program.py` defines `headless-run`, plural `--source-paths` with one or more values, `--target-path`, and `--output-path` |
| `musetalk` | <https://github.com/TMElyralab/MuseTalk/tree/0a89dec45a0192b824e3cf4daf96c239440c5ed8> | `scripts/inference.py` defines underscore options `--inference_config`, `--result_dir`, and `--version`; v1.5 writes results beneath `<result_dir>/v15/`, with names derived from YAML/input unless `output_vid_name` is supplied |
| `framepack` | <https://github.com/lllyasviel/FramePack/tree/97fe5dbe06ac1f337ece08935b1076a35eefeeb9> | README starts `python demo_gradio.py`; source defines optional `--share`, `--server`, `--port`, and `--inbrowser`, and writes generated files beneath `./outputs/` |
| `wan22-t2v`, `wan22-i2v` | <https://github.com/Wan-Video/Wan2.2/tree/42bf4cfaa384bc21833865abc2f9e6c0e67233dc> | `generate.py` defines `--task`, `--ckpt_dir`, `--prompt`, `--image`, and `--save_file`; task names are `t2v-A14B` and `i2v-A14B` |
| `wan22-animate` | <https://github.com/Wan-Video/Wan2.2/tree/42bf4cfaa384bc21833865abc2f9e6c0e67233dc> | Official post-preprocessing interface uses `--task animate-14B`, `--src_root_path`, `--refert_num`, and for replacement `--replace_flag --use_relighting_lora`; `--save_file` is supported |
| `vace` | <https://github.com/ali-vilab/VACE/tree/48eb44f1c4be87cc65a98bff985a26976841e9f3> | `vace/vace_wan_inference.py` defines `--ckpt_dir`, `--src_video`, `--prompt`, and `--save_file`; masks and references are optional additional controls |
| `piper` | <https://github.com/OHF-Voice/piper1-gpl/tree/dc0003c468ea17c9601c77c89a8d86fc9b11248d> | `src/piper/__main__.py` and `docs/CLI.md` define `--model`, canonical `--input-file`, and canonical `--output-file` |
| Direct SVD-XT | <https://github.com/huggingface/diffusers/tree/8b33b473324423a9773d121c7caccb13601493a1> | `StableVideoDiffusionPipeline.from_pretrained`, `enable_model_cpu_offload`, pipeline `num_frames`/`decode_chunk_size`, and `export_to_video` are current APIs; adapter additionally forces `local_files_only=True` and offline environment variables |

The profile manifests record the audited revision, argv, working directory, and expected-output type. Exact-file profiles refuse an existing destination. MuseTalk and FramePack are represented honestly as upstream-managed directories rather than synthetic exact output flags.
