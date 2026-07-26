# Review-packet provenance

Every human or AI visual review must be reproducible from a bounded packet.
References, semantic masks, and reports without identity/version information are
useful inspiration but cannot justify a deterministic repair.

## Packet manifest

Store a small JSON or Markdown manifest beside the review output containing:

- scene and shot identifier;
- scene revision or generator source revision;
- selected semantic-profile path and its content hash;
- render command, frame range, resolution, and output directory;
- exact RGB, semantic, depth/structural, and report filenames reviewed;
- optional `artifact_sha256` mappings for files whose exact reviewed revision
  must be protected from later replacement;
- reference source URL/license or an explicit `no_external_reference` marker;
- reviewer identity/type, timestamp, observations, inferences, and approval;
- the follow-up render/report that verified each accepted repair.

Never allow a critic to carry observations from an unlabelled image into another
shot. If a reference is only mood inspiration, mark it as such and do not use it
for geometry, identity, color-match, or licensing claims.

## Delivery rule

Promotion requires a manifest that resolves to existing artifacts. If any input
is missing, stale, or from another shot, the result returns to probe review. A
human may approve an intentional exception, but the manifest must preserve the
rationale and the local profile used.

Run `python3 scripts/validate-review-packet.py PACKET.json --root REVIEW_ROOT`
before handing a packet to a critic or promoting its result. The validator emits
deterministic `REVIEW_PACKET_*` failures for missing fields, unsafe artifact
paths, absent files, and SHA-256 mismatches when hashes are supplied.

Create a pinned packet after a probe with
`python3 scripts/create-review-packet.py PACKET.json --root REVIEW_ROOT --shot-id ID --scene-revision REV --profile-path PROFILE --render-command COMMAND --reviewer REVIEWER ARTIFACT...`.

This follows normal VFX handoff practice: locked shots are delivered with
reference media, metadata, notes, and delivery expectations so subsequent work
can be traced and reviewed. [VFX turnover guidance](https://fsufilmhandbook.com/turnover-to-vfx/).
