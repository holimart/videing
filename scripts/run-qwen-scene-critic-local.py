#!/usr/bin/env python3
"""Run Qwen2.5-VL locally on a bounded visual-review packet."""
import argparse
import json
import pathlib
import sys


SYSTEM = """You are an adversarial visual-quality reviewer for a Unity cinematic render.
Inspect only the supplied labeled frames. The scene brief is intent, not visual evidence.
Never invent frame IDs, offscreen objects, hidden collisions, 3D axes, or camera motion.
If uncertain, call the condition suspected or unobservable. Findings are advisory only: do not propose code.
Every observed finding must cite allowed frame IDs, visible pixel evidence, normalized xyxy regions, and confidence.
Motion, continuity, and collision claims require both supplied frames unless a single-frame penetration is unmistakable.
Return JSON only matching the requested schema."""

MODULE_DIMENSIONS = {
    "subject_motion_and_posture": ["subject_motion", "continuity", "composition"],
    "geometry_and_spatial_plausibility": ["geometry", "composition", "camera"],
    "cinematic_finish": ["composition", "camera", "lighting", "materials", "continuity"],
}


def prompt(packet):
    dimensions = MODULE_DIMENSIONS[packet["module"]]
    return f"""Review module: {packet['module']}
Scene brief: {packet['scene_brief']}
Allowed frame IDs: {packet['allowed_frame_ids']}. The image order is exactly that list.
Focus only on this module. Do not report other dimensions.
For each finding, dimension must be exactly one of {dimensions}; never use a pipe-delimited type label.
Replace all illustrative placeholder strings (such as stable_slug or string) with an actual value. If no issue is visibly supported, return findings as an empty array.
Return exactly this JSON object (no Markdown):
{{"packet_id":"actual_packet_label","allowed_frame_ids":{packet['allowed_frame_ids']},"coverage":{{"reviewed_dimensions":["one_real_dimension"],"unobservable_dimensions":[]}},"findings":[{{"id":"actual_issue_slug","dimension":"one_real_dimension","status":"observed","severity":"minor","frame_ids":{packet['allowed_frame_ids']},"evidence":"visible pixels only","evidence_regions_norm_xyxy":[[0.1,0.1,0.4,0.4]],"confidence":0.6,"impact":"why it matters","testable_hypothesis":"a controlled next test","next_evidence":"two_frame_pair"}}],"no_finding_checks":[],"overall_assessment":"short"}}"""


def main():
    parser = argparse.ArgumentParser(description="Run a local Qwen2.5-VL cinematic critic.")
    parser.add_argument("packet", type=pathlib.Path)
    parser.add_argument("output", type=pathlib.Path)
    parser.add_argument("--model-directory", type=pathlib.Path, required=True)
    parser.add_argument("--max-pixels", type=int, default=256 * 256)
    parser.add_argument("--max-new-tokens", type=int, default=420)
    arguments = parser.parse_args()
    try:
        packet = json.loads(arguments.packet.read_text(encoding="utf-8"))
        if not isinstance(packet.get("frames"), list) or not 1 <= len(packet["frames"]) <= 2:
            raise ValueError("packet must contain one or two frames")
        if not arguments.model_directory.is_dir():
            raise ValueError(f"model directory does not exist: {arguments.model_directory}")
    except (OSError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    try:
        import torch
        from transformers import AutoProcessor, Qwen2_5_VLForConditionalGeneration
        from qwen_vl_utils import process_vision_info
    except ImportError as error:
        print(f"Qwen runtime is unavailable: {error}", file=sys.stderr)
        return 69
    content = [{"type": "text", "text": prompt(packet)}]
    for frame in packet["frames"]:
        content.append({"type": "image", "image": f"file://{frame['path']}", "max_pixels": arguments.max_pixels})
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}]
    model = Qwen2_5_VLForConditionalGeneration.from_pretrained(arguments.model_directory, torch_dtype=torch.float16, device_map="auto")
    processor = AutoProcessor.from_pretrained(arguments.model_directory)
    text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    images, videos = process_vision_info(messages)
    inputs = processor(text=[text], images=images, videos=videos, padding=True, return_tensors="pt").to("cuda")
    generated = model.generate(**inputs, max_new_tokens=arguments.max_new_tokens, do_sample=False)
    trimmed = [output[len(source):] for source, output in zip(inputs.input_ids, generated)]
    response = processor.batch_decode(trimmed, skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
    result = {"version": 1, "packet": packet, "model_directory": str(arguments.model_directory.resolve()), "raw_response": response}
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {arguments.output}")


if __name__ == "__main__":
    raise SystemExit(main())
