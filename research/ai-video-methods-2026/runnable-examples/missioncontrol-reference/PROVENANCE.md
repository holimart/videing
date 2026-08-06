# MissionControl Reference Provenance

Snapshot date: **30 July 2026**

No license file was discovered in `/mnt/work4t/Projects/missioncontrol`. These prototype sources therefore have no established upstream redistribution license. They are included only as a local historical reference within this sibling workspace; do not redistribute them without resolving rights.

| Destination | Exact source path | Status |
|---|---|---|
| `snv_scene_plan.py` | `/mnt/work4t/Projects/missioncontrol/scripts/snv_scene_plan.py` | Modified/sanitized excerpt; paths, media inventory, song structure, prompts, and political/song content removed |
| `snv_generate_videos.py` | `/mnt/work4t/Projects/missioncontrol/scripts/snv_generate_videos.py` | Modified/sanitized excerpt; credentials, HTTP implementation, paths, and writes removed; generation explicitly disabled |
| `snv_assemble.py` | `/mnt/work4t/Projects/missioncontrol/scripts/snv_assemble.py` | Modified/sanitized excerpt; paths, generated report, media names, and `shell=True` execution removed |
| `example-videos-README.md` | `/mnt/work4t/Projects/missioncontrol/example videos/README.md` | Rewritten summary; source-specific assets and absolute command path removed |
| `suno-elevenlabs-video.md` | `/mnt/work4t/Projects/missioncontrol/.claude/commands/suno-elevenlabs-video.md` | Rewritten summary; hosted-source details and volatile claims removed |

The alleged endpoint in the original `snv_generate_videos.py` conflicts with current official documentation: no verified public ElevenLabs visual-generation API endpoint is asserted here. It must not be called. The runnable tools contain no ElevenLabs visual API adapter.

No media, title subtitle, generated JSON, plans, reports, credentials, databases, caches, archives, environments, dependencies, or model weights were copied. `example videos/intro-title.ass` was not copied because it was not present at the inspected source path and an optional title asset was unnecessary.
