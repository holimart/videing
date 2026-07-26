# AI critic review protocol

Use an AI/LLM critic to generate hypotheses and prioritized repair candidates,
not to silently approve a render or rewrite its contract.

## Inputs

Give the critic a bounded review packet:

- named shot profile and declared exceptions;
- RGB probes, semantic masks, structural/ASCII views, and frame sequence;
- deterministic lint reports and machine repair plans;
- accepted reference only when licensing/provenance is known.

Ask it to distinguish **observed evidence** from **creative inference**. An
observation names a frame, mask, metric, or visible relationship. An inference
states a possible cause and a proposed scene-level repair. It must not claim a
fact not present in the packet.

## Output contract

Each candidate must contain: priority, evidence, affected shot/profile,
proposed source-level change, expected verification command, and whether it
would alter declared intent. The critic may recommend a new local profile but
cannot change generic thresholds, accept a warning, overwrite a render, or
promote delivery.

## Review loop

1. Run deterministic checks first; repair factual failures before taste.
2. Have the critic rank only the remaining creative/staging candidates.
3. A human accepts, rejects, or refines the next one change.
4. Re-render the smallest relevant probe and attach new evidence.
5. Promote only after the normal delivery ladder and human approval.

This keeps human editorial control at quality- and brand-affecting decisions,
while automation provides repeatable coverage and fast evidence aggregation.
[Human-in-the-loop video-production overview](https://www.lemonlight.com/blog/human-in-the-loop-ai-video-production/),
[agentic-video review research](https://www.ieeesmc.org/cai-2026/tutorial-10-a-human-ai-collaborative-framework/).
